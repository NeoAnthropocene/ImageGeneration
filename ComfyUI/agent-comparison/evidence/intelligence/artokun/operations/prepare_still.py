import copy
import json
from pathlib import Path

arm = Path(__file__).parent

def read(name):
    return json.loads((arm / name).read_bytes())

def write(name, data):
    (arm / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

workflow = read("workflow.json")
nodes = {n["id"]: n for n in workflow["nodes"]}
hero = workflow["definitions"]["subgraphs"][0]
internal = {n["id"]: n for n in hero["nodes"]}
internal[28]["widgets_values"][0] = "z_image_turbo_int8_convrot.safetensors"
internal[27]["widgets_values"][0] = (
    "Square editorial product photograph. A thick pear-shaped transparent emerald-green perfume bottle "
    "with one sculpted brass leaf stopper stands left of center on honed pale gray marble. "
    "Cool, diffuse morning window light comes from the left. The emerald glass casts a short, "
    "soft green shadow to the right, clearly visible against the light matte marble. "
    "Keep the whole bottle and its shadow in frame. No lettering or other props."
)
control_link = next(e for e in workflow["links"] if e["id"] == 312)
assert control_link["origin_id"] == 100
control_link.update(origin_id=148, parentId=2)
nodes[100]["outputs"][0]["links"].remove(312)
nodes[148]["outputs"][0]["links"].append(312)
reroutes = {r["id"]: r for r in workflow["reroutes"]}
reroutes[1]["linkIds"].remove(312)
reroutes[2]["linkIds"].append(312)
write("still.workflow.json", workflow)

# Normalize only the copy sent to the compact converter.
graph = copy.deepcopy(workflow)
definition = graph["definitions"]["subgraphs"][0]
for scope in (graph, definition):
    fields = ("id", "origin_id", "origin_slot", "target_id", "target_slot", "type")
    scope["links"] = [[link[field] for field in fields] for link in scope["links"]
                      if link["origin_id"] != -10]
    scope.pop("reroutes", None)
for node in definition["nodes"]:
    for socket in node.get("inputs", []):
        if socket.get("link") in {34, 35, 36, 71, 72, 73, 74, 75}:
            socket["link"] = None
definition["inputs"] = []
write("still-convert.ops.json", [{"mode":"call_tool","name":"get_workflow",
                                 "args":{"action":"strip","graph":graph}},
                                {"mode":"call_tool","name":"get_workflow",
                                 "args":{"action":"query","graph":workflow,
                                         "types":["SaveImage","ImageScale"],"fields":"detail"}}])
