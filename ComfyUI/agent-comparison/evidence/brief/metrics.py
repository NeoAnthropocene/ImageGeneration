"""Summarize measured timings, token use and guarded action counts from JSONL."""
import json
from pathlib import Path


here = Path(__file__).resolve().parent
result = {}
for path in sorted(here.glob('*.jsonl')):
    events = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    phases = {name:[event for event in events if event['phase']==name]
              for name in ('setup','model','tool','rejected','dispatch','rendered','summary')}
    models = phases['model']
    rendered = phases['rendered']
    first = phases['dispatch'][0]['ms_since_start'] if phases['dispatch'] else None
    design = [item for item in models if first is None or item['ms_since_start'] < first]
    setup = phases['setup'][0]['setup_ms'] if phases['setup'] else None
    total = phases['summary'][-1]['active_ms'] if phases['summary'] else None
    result[path.stem] = dict(
        replies=len(models), model_ms=round(sum(item['model_ms'] for item in models),2),
        total_prompt_tokens=sum(item['usage']['prompt_tokens'] for item in models),
        cached_prompt_tokens=sum(item['usage'].get('prompt_tokens_details',{}).get('cached_tokens',0) for item in models),
        completion_tokens=sum(item['usage']['completion_tokens'] for item in models),
        design_model_ms=round(sum(item['model_ms'] for item in design),2),
        design_completion_tokens=sum(item['usage']['completion_tokens'] for item in design),
        setup_ms=setup, design_elapsed_ms=round(first-setup,2) if first is not None and setup is not None else total,
        active_ms=total, dispatched=len(phases['dispatch']), rendered=len(rendered),
        render_tool_ms=[item['tool_ms'] for item in rendered],
        accepted_nonrender_actions=sum(not item['dispatch'] for item in phases['tool']),
        guarded_rejections=[dict(tool=item['tool'],reason=item['result']['rejected']) for item in phases['rejected']],
        complete=bool(phases['summary']),
    )
(here/'metrics.json').write_text(json.dumps(result, indent=2)+'\n',encoding='utf-8')
