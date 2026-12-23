"""Write offline English model inputs, tools, messages and outputs for the website."""
import json
import sys
import tempfile
import importlib.util
import contextlib
import io
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from agent.yard import TASKS, prompt_for

def build():
    # Invoke the public demo CLI in-process so the web page and CLI use identical fixtures.
    entry=ROOT/'agent/flight/run.py'
    sys.path.insert(0,str(entry.parent))
    spec=importlib.util.spec_from_file_location('fleet_flight',entry)
    flight=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(flight)
    stdout=io.StringIO()
    previous=sys.argv
    try:
        sys.argv=[str(entry),'demo','--details']
        with contextlib.redirect_stdout(stdout):
            flight.main()
    finally:
        sys.argv=previous
    src=stdout.getvalue().lstrip()
    from provider import prompt_contract
    demos={}
    for key in flight.DOMAINS:
        demo,offset=json.JSONDecoder().raw_decode(src)
        d=demo['details']
        first=d['prompts'][0] if key=='air' else d['prompt']
        d={'system':prompt_contract(first),**d}
        demos[key]=d
        src=src[offset:].lstrip()
    from agent.yard import run as yard
    with tempfile.TemporaryDirectory() as tmp:
        previous=sys.argv
        try:
            sys.argv=['run.py','--task','all','--out',tmp+'/yard']
            with contextlib.redirect_stdout(io.StringIO()):
                yard.main()
        finally:
            sys.argv=previous
        for name in TASKS:
            path=Path(tmp)/'yard'/name/'events.jsonl'
            with path.open('rb') as f:
                start=json.loads(next(f))
            demos[name]=dict(plan_prompt=prompt_for(name,4721603,0),step_prompt=prompt_for(name,4721603,0,mode='step'),choice=start['choices']['0'],
                             action=start['execution'][0],messages=[r for r in start['step']['messages'] if r['sender']==0])
    assert len(demos)==13
    text=json.dumps(demos,ensure_ascii=False,indent=2,allow_nan=False)
    assert text.isascii()
    (ROOT/'data').mkdir(exist_ok=True)
    (ROOT/'data/english.json').write_text(text,encoding='utf8')
    (ROOT/'assets/examples.js').write_text('window.englishExamples='+text+'\n',encoding='utf8')
    print('Built',len(demos),'English examples without network calls.')

if __name__=='__main__':
    build()
