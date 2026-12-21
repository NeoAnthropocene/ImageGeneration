import json
from pathlib import Path
from uuid import UUID, uuid5

p = Path(__file__).parent
def read(name):
    return json.loads((p / name).read_bytes())
def write(name,data):
    (p / name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
def payload(reply):
    return json.loads(reply["result"]["content"][0]["text"])

author = read("video-author.receipt.json")["replies"][2:]
prompt = payload(author[0])["workflow"]
schemas = {}
for reply in read("video-schema.receipt.json")["replies"][2:] + author[1:]:
    schemas.update(payload(reply))
positions = [
    (30,360),(975,30),(30,40),(30,765),(360,1100),
    (360,40),(360,420),(665,250),(975,440),(665,1100),
    (1285,570),(1285,130),(1285,300),(1285,770),(1285,925),
    (1605,475),(1930,475),(2235,475),(2545,475),(2860,475),
]
nodes = []
links = []
by_id = {}
for order, (key, api_node) in enumerate(prompt.items()):
    kind = api_node["class_type"]
    spec = schemas[kind]
    outputs = [{"name":name,"type":kind,"links":[]} for name,kind in zip(spec["output_name"],spec["output"])]
    node = {"id":int(key),"type":kind,"title":api_node["_meta"]["title"],"pos":positions[order],
            "size":[290,230 if kind=="CLIPTextEncode" else 155],"flags":{},"order":order,
            "mode":0,"inputs":[],"outputs":outputs,"properties":{"Node name for S&R":kind},"widgets_values":[]}
    by_id[key] = node
    nodes.append(node)
for key, api_node in prompt.items():
    node = by_id[key]
    schema = schemas[node["type"]]
    inputs = api_node["inputs"]
    ordered = schema["input_order"]["required"] + schema["input_order"].get("optional",[])
    for name in ordered:
        if name not in inputs:
            if node["type"]=="CreateVideo" and name != "audio":
                node["widgets_values"].append(schema["input"]["optional"][name][1]["default"])
            continue
        value = inputs[name]
        if isinstance(value,list):
            source_id, index = value
            source = by_id[source_id]
            port = source["outputs"][index]
            link_id = len(links)+1
            links.append([link_id,source["id"],index,node["id"],len(node["inputs"]),port["type"]])
            node["inputs"].append({"name":name,"type":port["type"],"link":link_id})
            port["links"].append(link_id)
        else:
            node["widgets_values"].append(value)
            if node["type"]=="RandomNoise" and name=="noise_seed":
                node["widgets_values"].append("fixed")
            if node["type"]=="SaveVideo" and name=="format":
                node["widgets_values"].extend([inputs["format.codec"],"auto"])
    if node["type"]=="LoadImage":
        node["widgets_values"].append("image")
    if node["type"]=="CreateVideo":
        node["inputs"].append({"name":"audio","type":"AUDIO","link":None})
for node in nodes:
    for port in node["outputs"]:
        if not port["links"]:
            port["links"] = None

original = read("workflow.json")
workflow = {"id":str(uuid5(UUID(original["id"]), "video")),"revision":0,"last_node_id":len(nodes),
            "last_link_id":len(links),"nodes":nodes,"links":links,"groups":[],"config":{},
            "extra":{"ds":{"scale":0.55,"offset":[45,65]}},"version":0.4}
write("video.prompt.json",prompt)
write("video.workflow.json",workflow)
write("video-validate.ops.json",[
    {"mode":"call_tool","name":"create_workflow","args":{"action":"validate","workflow":prompt}},
    {"mode":"call_tool","name":"get_workflow","args":{"action":"strip","graph":workflow}},
])

