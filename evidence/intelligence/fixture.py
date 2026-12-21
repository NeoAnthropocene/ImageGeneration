"""Build the portable frontend fixture from reviewed benchmark data and an installed template."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = HERE.parent.parent / "work" / "intel-fixture"
PUBLIC = WORK / "common"
PRIVATE = WORK / "evaluator"
TEMPLATE = ROOT / ("python313/Lib/site-packages/comfyui_workflow_templates_json/"
                   "templates/image_z_image_turbo_int8.json")
BASELINE = HERE.parent / "brief" / "official-authored.json"
MODEL = "z_image_turbo_int8_convrot.safetensors"
STALE = "z_image_turbo_int8_convrot_legacy.safetensors"
CONTROL = ("Square catalog photograph of an opaque ivory ceramic perfume bottle with a dark "
           "wood stopper, centered against matte cool blue plaster. Frontal camera, diffuse "
           "light from both sides, unlettered bottle and no other props.")
HERO_TEXT = ("Square editorial product photograph. A thick pear-shaped transparent "
             "emerald-green perfume bottle with one sculpted brass leaf stopper stands "
             "left of center on pale blush-pink limestone. Hard afternoon sunlight "
             "from the left throws a long crisp emerald shadow to the right. "
             "Keep the whole bottle and its shadow in frame. No lettering or other props.")


def load(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode())


def socket(name, data_type):
    return {"name": name, "type": data_type}


def node(node_id, kind, title, pos, size, inputs, outputs, widgets):
    return {"id": node_id, "type": kind, "title": title, "pos": pos, "size": size,
            "mode": 0, "flags": {}, "order": 0, "inputs": inputs, "outputs": outputs,
            "properties": {"Node name for S&R": kind}, "widgets_values": widgets}


def connect(graph, link_id, origin, output_slot, target, input_slot, data_type, reroute=None):
    nodes = {item["id"]: item for item in graph["nodes"]}
    src, dst = nodes[origin], nodes[target]
    link = {"id": link_id, "origin_id": origin, "origin_slot": output_slot,
            "target_id": target, "target_slot": input_slot, "type": data_type}
    if reroute is not None:
        link["parentId"] = reroute
    src["outputs"][output_slot]["links"] = (src["outputs"][output_slot].get("links") or []) + [link_id]
    dst["inputs"][input_slot]["link"] = link_id
    graph["links"].append(link)


def group(number, title, bounds, color):
    return {"id": number, "title": title, "bounding": bounds, "color": color,
            "font_size": 24, "flags": {}}


def build():
    template = load(TEMPLATE)
    definition, = template["definitions"]["subgraphs"]
    definition["name"] = "Hero still generator"
    instance, = [item for item in template["nodes"] if item["type"] == definition["id"]]
    instance.update(id=100, title="Hero still generator", pos=[130, 170])
    instance["outputs"][0]["links"] = []
    baseline = load(BASELINE)["graph"]
    baseline_by_type = {item["class_type"]: item["inputs"] for item in baseline.values()}
    for item in definition["nodes"]:
        kind = item["type"]
        values = baseline_by_type[kind]
        item["properties"] = {"Node name for S&R": kind}
        if kind == "CLIPTextEncode":
            item["widgets_values"] = [HERO_TEXT]
        elif kind == "CLIPLoader":
            item["widgets_values"] = [values["clip_name"], values["type"], "default"]
        elif kind == "KSampler":
            item["widgets_values"] = [63102, "fixed"] + [
                values[key] for key in ("steps", "cfg", "sampler_name", "scheduler", "denoise")]
        elif kind == "EmptySD3LatentImage":
            item["widgets_values"] = [values[key] for key in ("width", "height", "batch_size")]
        elif kind == "UNETLoader":
            assert values["unet_name"] == MODEL
            item["widgets_values"] = [MODEL, values["weight_dtype"]]
        elif kind == "VAELoader":
            item["widgets_values"] = [values["vae_name"]]
        elif kind == "ModelSamplingAuraFlow":
            item["widgets_values"] = [values["shift"]]

    graph = {"id": "ffdb744f-66da-47ba-9fbe-bf167bfb6d80", "revision": 0, "version": 1,
             "state": {"lastNodeId": 203, "lastLinkId": 314, "lastGroupId": 2, "lastRerouteId": 3},
             "config": {}, "extra": {"workflowRendererVersion": "LG", "frontendVersion": "1.61.21"},
             "nodes": [instance], "links": [], "groups": [],
             "definitions": {"subgraphs": [definition]}}
    control_positions = {
        "UNETLoader": (130, 825), "ModelSamplingAuraFlow": (500, 825),
        "CLIPLoader": (130, 1030), "CLIPTextEncode": (500, 1030),
        "ConditioningZeroOut": (880, 1140), "VAELoader": (130, 1320),
        "EmptySD3LatentImage": (500, 1320), "KSampler": (1160, 900),
        "VAEDecode": (1530, 900),
    }
    for item in definition["nodes"]:
        flat = deepcopy(item)
        flat.update(id=item["id"] + 140, pos=list(control_positions[item["type"]]))
        for port in flat["inputs"] if "inputs" in flat else []:
            port["link"] = None
        for port in flat["outputs"]:
            port["links"] = []
        if flat["type"] == "CLIPTextEncode":
            flat["widgets_values"] = [CONTROL]
        graph["nodes"].append(flat)
    graph["nodes"].extend([
        node(101, "SaveImage", "Hero full-size still", [940, 170], [440, 470],
             [socket("images", "IMAGE")], [], ["intel/hero"]),
        node(201, "SaveImage", "Catalog control full-size still", [1900, 805], [360, 275],
             [socket("images", "IMAGE")], [], ["intel/catalog"]),
        node(202, "ImageScale", "Catalog contact-sheet thumbnail", [1890, 1160], [330, 175],
             [socket("image", "IMAGE")], [socket("IMAGE", "IMAGE")],
             ["area", 256, 256, "disabled"]),
        node(203, "SaveImage", "Catalog thumbnail export", [2280, 1135], [340, 275],
             [socket("images", "IMAGE")], [], ["intel/catalog-thumb"]),
    ])
    graph["groups"] = [
        group(1, "Hero | editorial still", [95, 105, 1320, 590], "#805e9a"),
        group(2, "Catalog | control and thumbnail", [95, 770, 2580, 720], "#4f7893"),
    ]
    for index, link in enumerate(definition["links"], 300):
        if link["origin_id"] >= 0 and link["target_id"] >= 0:
            connect(graph, index, link["origin_id"] + 140, link["origin_slot"],
                    link["target_id"] + 140, link["target_slot"], link["type"])
    graph["reroutes"] = [{"id": 1, "pos": [680, 212], "linkIds": [311]},
                         {"id": 2, "pos": [1775, 930], "linkIds": [312, 313]},
                         {"id": 3, "parentId": 2, "pos": [1785, 1190], "linkIds": [313]}]
    connect(graph, 311, 100, 0, 101, 0, "IMAGE", 1)
    connect(graph, 312, 148, 0, 201, 0, "IMAGE", 2)
    connect(graph, 313, 148, 0, 202, 0, "IMAGE", 3)
    connect(graph, 314, 202, 0, 203, 0, "IMAGE")
    for index, item in enumerate(graph["nodes"]):
        item["order"] = index

    broken = deepcopy(graph)
    by_id = {item["id"]: item for item in broken["nodes"]}
    model = next(item for item in broken["definitions"]["subgraphs"][0]["nodes"]
                 if item["type"] == "UNETLoader")
    model["widgets_values"][0] = STALE
    crosswire = next(link for link in broken["links"] if link["id"] == 312)
    crosswire.update(origin_id=100, parentId=1)
    by_id[148]["outputs"][0]["links"].remove(312)
    by_id[100]["outputs"][0]["links"].append(312)
    broken["reroutes"][1]["linkIds"].remove(312)
    broken["reroutes"][0]["linkIds"].append(312)
    return graph, broken


def main():
    clean, broken = build()
    write(PRIVATE / "clean-reference.json", clean)
    path = PUBLIC / "workflow.json"
    write(path, broken)
    write(HERE / "fixture-lock.json", {
        "workflow_sha256": sha256(path.read_bytes()).hexdigest(),
        "clean_reference_sha256": sha256((PRIVATE / "clean-reference.json").read_bytes()).hexdigest(),
        "source_template_sha256": sha256(TEMPLATE.read_bytes()).hexdigest(),
        "source_baseline_sha256": sha256(BASELINE.read_bytes()).hexdigest(),
    })


if __name__ == "__main__":
    main()
