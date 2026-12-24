"""Build the documentation, source package and optional archive of the experiment records."""
from pathlib import Path
import argparse
import subprocess
import tempfile
from hashlib import sha256
import json
import zipfile
import re
import markdown

ROOT=Path(__file__).resolve().parent.parent
MANIFEST=ROOT/'manifest.sha256'
CODE=ROOT/'downloads/multi-uav-agent-code.zip'
HIDDEN={'.git','runs','node_modules','__pycache__','.venv'}
TOP={'LICENSE','CITATION.cff','CITATION.bib','.nojekyll','.gitignore','.gitattributes','README.md','index.html','guide.html','requirements.txt'}
FOLDERS={'agent','assets','configs','data','docs','downloads','scenes','tools'}
PREVIEWS=['agent/yard/run.py','agent/flight/run.py','agent/flight/rt_suite/air/focus3_local.py',
          'agent/flight/flight16x48/provider.py','agent/flight/flight16x48/referee.py',
          'agent/flight/rt_suite/ground/vision.py','agent/flight/rt_suite/ground/roof.py',
          'agent/flight/rt_suite/coast.py','agent/flight/rt_suite/score_ground.py',
          'agent/yard/protocol.py','agent/yard/intent3.py','agent/yard/runner.py',
          'configs/air.json','configs/ground.json','configs/yard.json','scenes/bridge.mjs','scenes/catalog.json']
def docs():
    src=(ROOT/'README.md').read_text(encoding='utf-8')
    src=re.sub(r'^\[Project page\].*$', '', src, flags=re.MULTILINE)
    src=src.replace('](docs/MODELS.md)','](#models)')
    src=src.replace('](docs/BUILD.md)','](#build)')
    src=src.replace('](docs/RECORDINGS.md)','](#evidence)').replace('](docs/YARD.md)','](#yard)')
    for key,name in [('evidence','RECORDINGS'),('yard','YARD'),('models','MODELS'),('build','BUILD')]:
        text=(ROOT/f'docs/{name}.md').read_text(encoding='utf-8').replace('](BUILD.md)','](#build)')
        text=text.replace('](../','](').replace('](YARD.md)','](#yard)')
        text=re.sub(r'^(#+) ',r'#\1 ',text,flags=re.MULTILINE)
        src+='\n\n<a id="'+key+'"></a>\n\n'+text
    page=markdown.markdown(src,extensions=['tables','fenced_code','toc'])
    html="""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>User guide · Multi-UAV-Agent</title>
<link rel="icon" href="assets/mark.svg"><link rel="stylesheet" href="assets/main.css?v=7"></head><body>
<header><div class="wrap nav"><a class="brand" href="index.html"><img src="assets/mark.svg" alt="">Multi-UAV-Agent</a>
<nav aria-label="Guide"><a href="#quick-start">Quick start</a><a href="#yard">Tasks</a><a href="#evidence">Viewer</a><a href="#build">Setup</a><a href="#citation">Citation</a></nav>
<a class="btn small ink" href="index.html#replay">Flight replay</a></div></header><main class="guide">"""+page+"""
<p><a href="index.html">← Return to Multi-UAV-Agent</a></p></main></body></html>"""
    # Named anchors above headings remain stable when the page changes.
    html=re.sub(r'(?:<p>)?<a id="([^"]+)"></a>(?:</p>)?\s*<h(\d) id="[^"]+">',r'<h\2 id="\1">',html)
    (ROOT/'guide.html').write_text(html,encoding='utf8')
    examples={k:(ROOT/k).read_text(encoding='utf8') for k in PREVIEWS}
    (ROOT/'assets/library.js').write_text('window.receiveFiles('+json.dumps(examples,ensure_ascii=False)+')\n',encoding='utf8')

def inventory():
    # Keep local recordings, credentials and downloads out of both archives.
    if (ROOT/'.git').exists():
        out=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT)
        keys=set(out.decode('utf8').split('\0'))-{''}
    elif MANIFEST.is_file():
        keys={line.split('  ',1)[1] for line in MANIFEST.read_text(encoding='utf8').splitlines()}
    else:
        raise ValueError('Use a full checkout or full release archive to build the project.')
    keys.discard('manifest.sha256')
    keys.add(CODE.relative_to(ROOT).as_posix())
    if 'index.html' not in keys or 'data/fleet/wall.mp4' not in keys:
        raise ValueError('The full recording and site files are required.')
    entries=[]
    for key in sorted(keys):
        rel=Path(key)
        p=ROOT/rel
        if (rel.parts[0] not in FOLDERS|TOP or HIDDEN.intersection(rel.parts)
            or '..' in rel.parts or p.resolve()!=p or (p!=CODE and not p.is_file())
            or re.search(r'(^|/)(\.env|\.secrets|credentials\.json|id_rsa|auth\.json)|\.(pem|key|log|pfx|token)$',key,re.I)):
            raise ValueError('Unexpected release file '+key)
        entries.append((p,key))
    return entries

def compact(rel):
    return (rel.startswith(('agent/','configs/','scenes/','docs/','tools/','assets/cities/','assets/architecture/','assets/inputs/'))
            and not rel.endswith('.glb')) or rel in {
            'requirements.txt','assets/mark.svg','assets/manrope.woff2','assets/manrope-OFL.txt',
            'assets/records.css','assets/record-data.js','assets/record-media.js','assets/record-details.js','assets/records.js','assets/main.css','assets/app.js','assets/fleet.js','assets/fleet.css','data/fleet.js','data/aircraft.csv','data/air-calls.csv',
            'assets/timing.js','assets/timing.css','data/timing.js','assets/show.css','assets/show.js','data/show.js','data/usage.csv','data/fleet/wall.jpg','data/flights.js','assets/plans.js','data/flight-calls.csv','data/flight-usage.csv','index.html','assets/examples.js','data/runs.js','data/review.js','assets/library.js','data/english.json','data/runs.json','data/decisions.csv',
            'LICENSE','CITATION.cff','CITATION.bib','data/dispatch.json','README.md','.gitignore','.gitattributes'}

def make_zip(dest,entries,full=False):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        work=Path(temp)/'bundle.zip'
        with zipfile.ZipFile(work,'w') as z:
            for p,key in entries+([(MANIFEST,'manifest.sha256')] if full else []):
                if p==dest or not (full or compact(key)):
                    continue
                if not full and key=='index.html':
                    key='docs/site-template.html.txt'
                info=zipfile.ZipInfo('Multi-UAV-Agent/'+key)
                info.create_system=3
                info.external_attr=0o100644 << 16
                z.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
        work.replace(dest)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive',type=Path)
    args=ap.parse_args()
    if args.archive and (args.archive.resolve().is_relative_to(ROOT) or args.archive.exists()):
        ap.error('Use a new archive path outside the repository.')
    entries=inventory()
    docs()
    make_zip(CODE,entries)
    checks=[sha256(p.read_bytes()).hexdigest()+'  '+rel for p,rel in entries]
    MANIFEST.write_text('\n'.join(checks)+'\n',encoding='utf8')
    print('Manifest entries',len(checks),'Code package bytes',CODE.stat().st_size)
    if args.archive:
        make_zip(args.archive,entries,True)
        print('Full archive bytes',args.archive.stat().st_size)

if __name__=='__main__':
    main()
