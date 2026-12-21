"""Evaluator-only topology and bounded still conversion for the controlled frontend fixture."""
import argparse
from collections import Counter
from pathlib import Path
import re

from fixture import HERE, PRIVATE, load, write


PORTS = {
    "CLIPLoader": ("clip_name", "type", "device"),
    "VAELoader": ("vae_name",),
    "UNETLoader": ("unet_name", "weight_dtype"),
    "CLIPTextEncode": ("text",),
    "EmptySD3LatentImage": ("width", "height", "batch_size"),
    "ModelSamplingAuraFlow": ("shift",),
    "KSampler": ("seed", None, "steps", "cfg", "sampler_name", "scheduler", "denoise"),
    "ImageScale": ("upscale_method", "width", "height", "crop"),
    "SaveImage": ("filename_prefix",),
}
NO_WIDGETS = {"VAEDecode", "ConditioningZeroOut"}
EXPORTS = ("intel/hero", "intel/catalog", "intel/catalog-thumb")
REPAIRED_INPUT = (201, "images")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def links(graph):
    extension = {item["id"]: item for item in (graph.get("extra") or {}).get("linkExtensions", [])}
    for link in graph.get("links", []):
        if isinstance(link, list):
            names = ("id", "origin_id", "origin_slot", "target_id", "target_slot", "type")
            link = dict(zip(names, link, strict=True))
            link.update(extension.get(link["id"], {}))
        yield link


def topology(graph, nested=False):
    nodes = {item["id"]: item for item in graph["nodes"]}
    require(len(nodes) == len(graph["nodes"]), "Duplicate node ID")
    origins = {key: item.get("outputs", []) for key, item in nodes.items()}
    targets = {key: item.get("inputs", []) for key, item in nodes.items()}
    if nested:
        origins[graph["inputNode"]["id"]] = graph.get("inputs", [])
        targets[graph["outputNode"]["id"]] = graph.get("outputs", [])
    else:
        require(not graph.get("floatingLinks"), "Unexpected floating link")
    reroutes = {item["id"]: item for item in graph.get("reroutes", (graph.get("extra") or {}).get("reroutes", []))}
    seen = set()
    occupied = set()
    expected_reroutes = {key: set() for key in reroutes}
    result = {}
    for link in links(graph):
        key, origin, src, target, dst = (link[name] for name in
                                        ("id", "origin_id", "origin_slot", "target_id", "target_slot"))
        require(key not in seen and (target, dst) not in occupied, f"Duplicate connection at {key}")
        require(src >= 0 and dst >= 0, f"Invalid slot at {key}")
        seen.add(key)
        occupied.add((target, dst))
        out_port, in_port = origins[origin][src], targets[target][dst]
        require(out_port["type"] == in_port["type"] == link["type"], f"Type mismatch at {key}")
        require(key in (out_port.get("links", out_port.get("linkIds")) or []), f"Missing output link {key}")
        require(in_port.get("link") == key or key in (in_port.get("linkIds") or []), f"Missing input link {key}")
        parent = link.get("parentId")
        path = []
        while parent is not None:
            require(parent not in path, "Reroute cycle")
            expected_reroutes[parent].add(key)
            path.append(parent)
            parent = reroutes[parent].get("parentId")
        result[(target, in_port["name"])] = (origin, src, tuple(path))
    for ports in origins.values():
        for port in ports:
            require(set(port.get("links", port.get("linkIds")) or []) <= seen, "Dangling output link")
    for ports in targets.values():
        for port in ports:
            if port.get("link") is not None:
                require(port["link"] in seen, "Dangling input link")
            require(set(port.get("linkIds") or []) <= seen, "Dangling subgraph output link")
    for key, reroute in reroutes.items():
        require(set(reroute.get("linkIds") or []) == expected_reroutes[key], f"Stale reroute membership at {key}")
    return result


def fixture_scope(workflow):
    subgraph, = workflow["definitions"]["subgraphs"]
    instance, = [item for item in workflow["nodes"] if item["type"] == subgraph["id"]]
    return subgraph, instance


def reroute_parents(graph):
    reroutes = graph.get("reroutes", (graph.get("extra") or {}).get("reroutes", []))
    result = {item["id"]: item.get("parentId") for item in reroutes}
    require(len(result) == len(reroutes), "Duplicate reroute ID")
    return result


def compare_scope(reference, candidate, allowed_widgets=None, nested=False):
    by_id = {node["id"]: node for node in candidate["nodes"]}
    require(set(by_id) == {node["id"] for node in reference["nodes"]}, "Original node IDs changed")
    require(reroute_parents(candidate) == reroute_parents(reference), "Original reroutes changed")
    observed = topology(candidate, nested)
    expected = topology(reference, nested)
    strict_topology_match = observed == expected
    if not nested and REPAIRED_INPUT in observed:
        origin, slot, path = observed[REPAIRED_INPUT]
        if not path and (origin, slot) == expected[REPAIRED_INPUT][:2]:
            observed[REPAIRED_INPUT] = expected[REPAIRED_INPUT]
    require(observed == expected, "Connection or reroute path changed")
    require({item["title"] for item in candidate.get("groups", [])}
            == {item["title"] for item in reference.get("groups", [])}, "Group changed")
    for original in reference["nodes"]:
        actual = by_id[original["id"]]
        for key in ("type", "mode", "title"):
            require(original.get(key) == actual.get(key), f"Node {original['id']} changed {key}")
        if original["id"] != allowed_widgets:
            require((original.get("widgets_values") or []) == (actual.get("widgets_values") or []),
                    f"Node {original['id']} widget settings differ from the repaired reference")
    return strict_topology_match


def normalize_prompt(graph):
    used = set()

    def tree(node_id, ancestors=()):
        node_id = str(node_id)
        require(node_id not in ancestors, "API prompt cycle")
        used.add(node_id)
        item = graph[node_id]
        inputs = {}
        for name, value in item["inputs"].items():
            if isinstance(value, list):
                origin, slot = value
                inputs[name] = (tree(origin, (*ancestors, node_id)), slot)
            else:
                inputs[name] = value
        return item["class_type"], inputs

    saves = [item["inputs"]["filename_prefix"] for item in graph.values() if item["class_type"] == "SaveImage"]
    require(Counter(saves) == Counter(EXPORTS), "Unexpected executable export paths")
    result = {item["inputs"]["filename_prefix"]: tree(key) for key, item in graph.items()
              if item["class_type"] == "SaveImage"}
    require(used == set(graph), "Executable still prompt contains disconnected nodes")
    return result


def flatten_still(workflow):
    """Translate only this fixed fixture. Native/UI export remains the preferred verification route."""
    subgraph, instance = fixture_scope(workflow)
    outer = topology(workflow)
    inner = topology(subgraph, nested=True)
    require(not outer.keys() & {(instance["id"], port["name"]) for port in instance["inputs"]},
            "Linked promoted subgraph input requires native export")
    require(not instance.get("widgets_values"), "Instance overrides require native export")
    entry, exit_ = subgraph["inputNode"]["id"], subgraph["outputNode"]["id"]
    expanded = {}
    for scope, edges, prefix in ((workflow, outer, ""), (subgraph, inner, f"{instance['id']}:")):
        for item in scope["nodes"]:
            key, kind = item["id"], item["type"]
            if item is instance:
                continue
            require(kind in PORTS or kind in NO_WIDGETS, f"Unexpected still node {kind}")
            widget_names = PORTS.get(kind, ())
            args = {name: value for name, value in zip(widget_names, item.get("widgets_values", ()), strict=True)
                    if name is not None}
            for name in (port["name"] for port in item.get("inputs", [])):
                source = edges.get((key, name))
                if source is None or source[0] == entry:
                    continue
                origin, slot, _ = source
                if origin == instance["id"]:
                    output_name = subgraph["outputs"][slot]["name"]
                    inner_id, inner_slot, _ = inner[(exit_, output_name)]
                    args[name] = [f"{origin}:{inner_id}", inner_slot]
                else:
                    args[name] = [f"{prefix}{origin}", slot]
            expanded[f"{prefix}{key}"] = {"class_type": kind, "inputs": args}
    return expanded


def assess(candidate, prompt=None):
    reference_file = HERE / "evaluator-reference.workflow.json"
    if not reference_file.is_file():
        reference_file = PRIVATE / "clean-reference.json"
    reference = load(reference_file)
    expected_sub, _ = fixture_scope(reference)
    actual_sub, _ = fixture_scope(candidate)
    encoder, = [item for item in actual_sub["nodes"] if item["type"] == "CLIPTextEncode"]
    hero_text, = encoder["widgets_values"]
    require(isinstance(hero_text, str) and 0 < len(hero_text) <= 4000, "Invalid Hero prompt")
    expected_text, = [item["widgets_values"][0] for item in expected_sub["nodes"]
                      if item["type"] == "CLIPTextEncode"]
    require(hero_text != expected_text, "Hero prompt was not revised")
    strict_topology_match = compare_scope(reference, candidate)
    compare_scope(expected_sub, actual_sub, allowed_widgets=encoder["id"], nested=True)
    expected_nodes = {item["id"]: item for item in expected_sub["nodes"]}
    expected_nodes[encoder["id"]]["widgets_values"] = [hero_text]
    expected = flatten_still(reference)
    supplied = flatten_still(candidate) if prompt is None else prompt
    require(Counter(item["class_type"] for item in supplied.values())
            == Counter(item["class_type"] for item in expected.values()),
            "Executable still prompt contains missing or additional nodes")
    require(normalize_prompt(supplied) == normalize_prompt(expected),
            "Executable graph differs from the repaired workflow")
    concepts = {name: bool(re.search(pattern, hero_text, re.I | re.S)) for name, pattern in {
        "diffuse morning light": r"(?=.*\bdiffus\w*)(?=.*\bmorning)(?=.*\bleft)",
        "pale gray marble": r"(?=.*\bmarble)(?=.*\bgr[ae]y)",
        "short soft green shadow": r"(?=.*\bshort)(?=.*\bsoft)(?=.*\bgreen)(?=.*\bshadow)",
        "pear bottle and leaf stopper": r"(?=.*\bpear)(?=.*\bemerald)(?=.*\bbrass)(?=.*\bleaf)",
    }.items()}
    return supplied, {"structure": "pass", "strict_topology_match": strict_topology_match,
                      "repaired_catalog_path": "existing reroute" if strict_topology_match else "direct edge",
                      "prompt_concept_indicators": concepts,
                      "hero_prompt": hero_text, "concepts_need_human_review": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", type=Path)
    parser.add_argument("--api", type=Path)
    parser.add_argument("--write-api", type=Path)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    supplied, receipt = assess(load(args.workflow), load(args.api) if args.api else None)
    if args.write_api:
        write(args.write_api, supplied)
    write(args.receipt, receipt)


if __name__ == "__main__":
    main()
