"""Check the full repository locally. No network requests or third-party packages."""
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import ast
import base64
import gzip
import runpy
import csv
import json
import re
import zipfile

BASE=Path(__file__).resolve().parents[1]
def read(rel):
    return json.loads((BASE/rel).read_bytes())

def require(condition, description):
    if not condition:
        raise ValueError(description)

def digest(p):
    return sha256(p.read_bytes()).hexdigest()

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.ids=set()
    def handle_starttag(self,tag,attrs):
        for key,value in attrs:
            if key in ('href','src') and value:self.links.append(value)
            if key=='id':
                require(value not in self.ids,'Duplicate HTML id '+value)
                self.ids.add(value)

def jpeg_size(f):
    """Find the JPEG frame header without decoding the image."""
    f.seek(2)
    while f.read(1)==b'\xff':
        marker=f.read(1)
        while marker==b'\xff':
            marker=f.read(1)
        length=int.from_bytes(f.read(2),'big')
        if length<2:break
        if marker in (b'\xc0',b'\xc1',b'\xc2'):
            f.read(1)
            return int.from_bytes(f.read(2),'big'),int.from_bytes(f.read(2),'big')
        f.seek(length-2,1)
    raise ValueError('Missing JPEG frame header')

def check_clip(path):
    clips={'static.mp4':200,'moving.mp4':280,'wall.mp4':260,'focus.mp4':260,
           **{f'bank{i}.mp4':260 for i in range(4)}}
    size=(2560,2560) if path.name.startswith('bank') else (3840,2160)
    data=path.read_bytes()
    require(path.name in clips and data[4:8]==b'ftyp',path.name)
    i=data.find(b'avc1',data.index(b'stsd'))
    require(i>0 and data[i+28:i+32]==b''.join(n.to_bytes(2,'big') for n in size),'Wrong H.264 resolution '+path.name)
    j=data.index(b'stsz')
    require(int.from_bytes(data[j+12:j+16],'big')==clips[path.name],'Incorrect clip length')
    k=data.index(b'mdhd')
    require(data[k+4]==0,'Unsupported media header')
    timescale=int.from_bytes(data[k+16:k+20],'big')
    # A B-frame reordering offset can extend the media header beyond the movie.
    # Check the per-sample time table and the duration presented to the viewer.
    t=data.index(b'stts')
    m=data.index(b'mvhd')
    interval=int.from_bytes(data[t+16:t+20],'big')
    clock=int.from_bytes(data[m+16:m+20],'big')
    duration=int.from_bytes(data[m+20:m+24],'big')
    require(data[m+4]==0 and clock and duration*5==clock*clips[path.name],'Incorrect presentation duration')
    require(timescale>0 and interval*5==timescale and int.from_bytes(data[t+8:t+12],'big')==1
            and int.from_bytes(data[t+12:t+16],'big')==clips[path.name],'Expected a constant 5 Hz timeline')
    require(data.index(b'moov')<data.index(b'mdat'),'Missing fast-start header')

def main():
    expected={}
    for line in (BASE/'manifest.sha256').read_text(encoding='utf8').splitlines():
        h,key=line.split('  ',1)
        require(key not in expected and (BASE/key).resolve().is_relative_to(BASE),key)
        expected[key]=h
    tags={}
    docs={}
    total=0
    ranges='['+chr(0x3400)+'-'+chr(0x9fff)+chr(0xf900)+'-'+chr(0xfaff)+']'
    pattern=re.compile(ranges+r'|\\u(?:[4-9][a-f0-9]{3}|3[4-9a-f][a-f0-9]{2})|(?<![a-z0-9_])[a-z]:[\\/]+(?:users|desktop|projects|work|temp|data|program|codex)|sk-[a-z0-9]{20,}|gh[pousr]_[a-z0-9]{26,}|-----BEGIN [A-Z ]*PRIVATE KEY-----',re.I)
    if (BASE/'.git').exists():
        import subprocess
        listing=subprocess.check_output(['git','ls-files','-z'],cwd=BASE)
        tracked=set(listing.decode('utf8').split('\0'))-{'','manifest.sha256'}
        require(tracked==set(expected),'Manifest does not match the tracked files')
    else:
        for file in BASE.rglob('*'):
            if not file.is_file():continue
            name=file.relative_to(BASE).as_posix()
            if name=='manifest.sha256' or set(file.relative_to(BASE).parts).intersection({'.git','runs','.venv','__pycache__','node_modules','replay-media'}):continue
            require(name in expected,'Unexpected file in publication tree '+name)
    for rel,h in expected.items():
        p=BASE/rel
        require(p.is_file() and not p.is_symlink() and digest(p)==h,'Missing or changed file '+rel)
        n=p.stat().st_size
        total+=n
        require(n<(90 if p.suffix=='.mp4' else 25)*1024**2,'Oversized public file '+rel)
        require(not pattern.search(rel),'Invalid name '+rel)
        require(not re.search(r'(^|/)(\.env|\.secrets|credentials\.json|id_rsa|auth\.json)|\.(pem|key|log|pfx|token)$',rel,re.I),'Private file '+rel)
        if p.suffix=='.mp4':
            check_clip(p)
            continue
        if p.suffix=='.jpg':
            with p.open('rb') as f:
                start=f.read(2)
                f.seek(-2,2)
                require(start==b'\xff\xd8' and f.read()==b'\xff\xd9','Invalid JPEG '+rel)
                if rel.startswith('data/records/'):
                    require(jpeg_size(f)==(1350,1350),'Unexpected map resolution '+rel)
                elif rel.startswith('data/'):
                    require(jpeg_size(f)==((2160,3840) if rel.startswith(('data/fleet/','data/demos/')) else (1280,1280)),'Unexpected demo resolution '+rel)
            continue
        if p.suffix in ('.woff2','.zip','.npz'):continue
        if p.suffix=='.glb':
            with p.open('rb') as f:
                head=f.read(20)
                require(head[:4]==b'glTF' and int.from_bytes(head[8:12],'little')==n,rel)
                text=f.read(int.from_bytes(head[12:16],'little')).decode('ascii')
                json.loads(text)
        else:
            text=p.read_text(encoding='utf-8-sig')
        if text.startswith('window.flightBlob('):
            packed=json.loads('['+text.strip().split('(',1)[1][:-1]+']')
            text=gzip.decompress(base64.b64decode(packed[1],validate=True)).decode('utf8')
        require(not pattern.search(text),'Review non-English or private content '+rel)
        if rel.startswith('agent/'):
            require(text.isascii(),'Check agent language '+rel)
        if p.suffix=='.py':ast.parse(text,filename=rel)
        if p.suffix=='.json':json.loads(text)
        if p.suffix=='.html':
            parser=Links()
            parser.feed(text)
            tags[rel]=parser.ids
            docs[rel]=parser.links
        if p.suffix=='.md':docs[rel]=re.findall(r'\]\(([^)]+)\)',text)
    runpy.run_path(str(BASE/'tools/verify_records.py'))['main'](BASE)
    require(total<1000000000,'Site exceeds the Pages budget')
    count=0
    for rel,urls in docs.items():
        for link in urls:
            u=urlsplit(link)
            if u.netloc=='thisislt.github.io' and u.path.startswith('/Multi-UAV-Agent/'):
                # Absolute links in a rendered README should also work on the project site.
                name=unquote(u.path[len('/Multi-UAV-Agent/'):])
                if not name or name.endswith('/'):name+='index.html'
                require(name in expected,rel+' missing project URL '+link)
                if name in tags and u.fragment:
                    require(u.fragment in tags[name],rel+' missing project anchor '+link)
                count+=1
                continue
            if u.scheme or u.netloc:continue
            require(not u.path.startswith('/'),'Root-relative link '+link)
            path=((BASE/rel).parent/unquote(u.path)).resolve() if u.path else BASE/rel
            key=path.relative_to(BASE).as_posix()
            require(key in expected or path.is_dir(),rel+' missing link '+key)
            if key in tags and u.fragment:
                require(u.fragment in tags[key],rel+' missing anchor '+link)
            count+=1
    print('Checked',len(expected),'manifest entries,',total,'bytes and',count,'local links')
    for name in ('static','moving'):
        require('data/demos/'+name+'.mp4' in expected,'Missing demonstration clip')
    def content(key):
        return (BASE/key).read_text(encoding='utf8')
    bib=content('CITATION.bib').strip()
    cff=content('CITATION.cff')
    require('license: MIT' in cff.splitlines() and content('LICENSE').startswith('MIT License\n'),'Project license metadata')
    refs=content('docs/references.bib')
    require(bib.startswith('@misc{') and bib.count('@misc{')==1,'Software BibTeX entry')
    for key in ('README.md','index.html','guide.html'):
        require(bib in content(key),'Outdated citation in '+key)
    for value in ('ThisIsLT','Multi-UAV-Agent','2026','https://github.com/ThisIsLT/Multi-UAV-Agent'):
        require(value in cff and value in bib,'Software citation mismatch')
    for row in read('scenes/sources.json')['cities'].values():
        url=row['repository']+'/tree/'+row['revision']
        require(url in refs and url in content('README.md'),'Stale scene reference')
    for item in ('2609.18520','1609.01775'):
        require('https://arxiv.org/abs/'+item in refs and 'https://arxiv.org/abs/'+item in content('README.md'),'Missing paper '+item)
    runs=read('data/runs.json')
    for name,run in runs.items():
        if run['group']!='ground':continue
        summary=run['summary']
        truth,pred,true_positive=(summary[k] for k in ('motion_truth_steps','motion_pred_steps','idtp'))
        require(truth==run['frames']*summary['moving_n'],'Moving reference count')
        if not truth:continue
        score=round(2*true_positive/(truth+pred),5)
        require(score==summary['idf1'],'Moving-track IDF1 mismatch')
        line=f'| {name} | {truth:,} | {pred:,} | {true_positive:,} | {score:.5f} |'
        require(line in content('docs/RECORDINGS.md'),'Outdated IDF1 table')
    print('Checked software citation, source revisions and moving-track scores')
    require(len(runs)==16 and len(read('data/english.json'))==13,'Missing runs or demos')
    require((BASE/'data/runs.js').read_text(encoding='utf8').startswith('window.receiveRuns('),'Loader')
    def wrapper(path):
        text=(BASE/path).read_text(encoding='utf8').strip()
        if text.startswith('window.flightBlob('):
            key,data=json.loads('['+text.split('(',1)[1][:-1]+']')
            return json.loads(gzip.decompress(base64.b64decode(data,validate=True)))
        return json.loads(text.split('(',1)[1][:-1])
    require(wrapper('data/runs.js')==runs,'Run catalog mismatch')
    require(json.loads((BASE/'assets/examples.js').read_text(encoding='utf8').split('=',1)[1])==read('data/english.json'),'Examples differ')
    for key,text in wrapper('assets/library.js').items():
        require((BASE/key).read_text(encoding='utf8')==text,'Stale preview '+key)
    samples=Counter()
    actions=messages=0
    delivery_counts=Counter()
    seen=set()
    recent={}
    def check_packet(packet,frame):
        seq,src,kind,arrives,targets,details,read_at,*rest=packet
        require(seq not in seen and 0<=src<64,'Invalid packet sequence or sender')
        seen.add(seq)
        if isinstance(targets,str):
            require(targets==('S' if src<16 else 'E'),'Packet team')
            targets=[i for i in range(64) if i!=src and (i<16)==(src<16)]
        require(len(set(targets))==len(targets) and src not in targets,'Packet recipients')
        require(all(0<=i<64 and (i<16)==(src<16) for i in targets),'Cross-team transmission')
        if read_at is None:
            require(arrives>(runs['air']['frames']-1)/4 and not rest,'Missing receipt')
            return
        require(frame/4<=arrives<=read_at<arrives+.25,'Receipt timing')
        excluded=rest[0] if rest else []
        require(len(rest)<=1 and set(excluded).issubset(targets),'Exclusions')
        retired=runs['air']['summary']['found']
        require(sorted(excluded)==sorted(i for i in targets if retired[i] is not None and retired[i]<=read_at),'Retired recipient')
        delivery_counts[kind]+=len(targets)-len(excluded)
        if kind!='state':
            recent[seq]=(src,frame/4+runs['air']['config']['packet_issue_offset'],read_at,set(targets)-set(excluded))
    for name,run in runs.items():
        group=run['group']
        step=run['chunk']
        for start in range(0,run['frames'],step):
            key,idx,rows=wrapper('data/'+name+'/trace-'+str(start//step)+'.js')
            require(key==name and idx==start//step and len(rows)==min(step,run['frames']-start),name)
            for j,row in enumerate(rows,start):
                prefix='data/'+name+'/'+str(j)
                require(prefix+'.jpg' not in expected,'Remove the low-resolution camera sheet '+prefix)
                require(len(row['p'])==run['agents'],prefix+' positions')
                if group=='yard':
                    for angle in ('map','oblique'):require(prefix+'-'+angle+'.jpg' in expected,prefix)
                    if j==run['frames']-1:require(not row['a'],'Terminal action')
                else:
                    require(len(row['a'])==run['agents'],prefix+' actions')
                if group=='air':
                    actions+=len(row['a'])
                    messages+=len(row['w'])
                    for packet in row['w']:
                        check_packet(packet,j)
                samples[group]+=1
    require(samples==Counter(air=2160,ground=1088,yard=135),str(samples))
    air=runs['air']
    require(actions==air['summary']['actions'] and messages==sum(air['summary']['sent'].values()),'Air totals')
    require(delivery_counts==air['summary']['deliveries'],'Read counts by message type')
    print('Reconciled',len(seen),'transmissions and',sum(delivery_counts.values()),'individual deliveries.')
    require(len(air['found'])==24 and all(r['t']-r['start']==5 for r in air['found']),'Windows')
    for event in air['found']:
        i=event['i']
        require(event['t']+.25==event['effective']==air['summary']['found'][i]
                and event['effective']<=air['summary']['stopped'][i],'Retirement and stop times')
    lift=runs['collection_delivery']['lift']
    require(len(lift)==8 and all(e['frames']==11 for e in lift),'Cargo events')
    for i in range(8):
        for j in range(11):require(f'data/lift/{i}-{j}.jpg' in expected,'Cargo image')
    show=json.loads((BASE/'data/show.js').read_text(encoding='utf8').removeprefix('window.flightRecords='))
    for name in ('focus','wall',*(f'bank{i}' for i in range(4))):
        require('data/fleet/'+name+'.mp4' in expected,'Missing camera feed')
    fleet=json.loads((BASE/'data/fleet.js').read_text(encoding='utf8').removeprefix('window.fleetData='))
    footage=json.loads(content('data/flights.js').removeprefix('window.recordings='))
    air=footage['air']
    require(air['hz']==5 and len(air['symbols'])==len(air['samples'])==260,'Camera timeline')
    require(all(len(q)==32 for q in air['symbols']+air['samples']),'All camera pairs')
    require(all(t==62+f/5 and 0<=a<8<=b<32 for f,t,a,b in air['chapters']),'Air chapter clock')
    require(len([key for key in expected if key.endswith('.mp4')])==8,'Unexpected video')
    require(len(footage['flights'])==3,'Video sessions')
    for name,n,ticks in [('static',64,200),('moving',128,280)]:
        film=footage['films'][name]
        require(len(film['notes'])==len(film['samples'])==ticks,'Ground chapter duration')
        require(all(0<=t<=60 and 0<=i<n and 0<=j<n and i!=j for t,i,j in film['samples']),'Ground camera assignment')
        require(film['chapters'][0][0]==0 and all(0<=k*5<ticks for k,label in film['chapters']),'Video chapters')
    rigpath='agent/flight/ground2km/world/assets/'
    rigs=read(rigpath+'manifest.assets.json')['assets']
    require(len(rigs)==4,'Pedestrian models')
    for rig in rigs:
        require(rig['license']=='CC0-1.0' and expected[rigpath+'processed/'+rig['id']+'.glb']==rig['sha256'],'Pedestrian rig')
    def rows(key):
        with (BASE/'data'/key).open(encoding='utf8') as file:return list(csv.DictReader(file))
    def formatted(data):
        return [{k:'' if v is None else str(v) for k,v in row.items()} for row in data]
    attempts=rows('flight-calls.csv')
    pilots=rows('flight-usage.csv')
    require(len(pilots)==224,'Per-pilot usage')
    for task,n,nframes,summary in zip(('air','static','moving'),(32,64,128),(750,121,151),footage['flights']):
        calls=[r for r in attempts if r['task']==task]
        ids={f'U{i:02d}' for i in range(n)}
        require({r['aircraft'] for r in calls if r['applied']=='1'}==ids,'Missing adopted decision')
        require({r['aircraft'] for r in pilots if r['task']==task}==ids,'Missing pilot summary')
        met=[r for r in calls if r['input']]
        require(summary['n']==summary['adopted']==n,'Pilot coverage')
        require(len(calls)==summary['attempts'] and len(met)==summary['metered'],'Attempt accounting')
        require(all(r['model']=='qwen3.7-flash' and int(r['input'])>=int(r['image'])>0 for r in met),'Model usage')
        for col in ('input','image','output'):
            require(abs(sum(int(r[col]) for r in met)/len(met)-summary[col])<.0001,'Mean '+col)
        log=rows(task+'-samples.csv')
        require(len(log)==nframes*n,'Sample count '+task)
        require(len(set((r['sim_s'],r['aircraft']) for r in log))==len(log),'Duplicate flight sample')
        require({r['aircraft'] for r in log}==ids,'Flight samples')
        prefix='window.loadPlans("'+task+'",'
        requests=json.loads(content('data/plans-'+task+'.js').strip().removeprefix(prefix).removesuffix(')'))
        require(len(requests)==summary['applied'] and set(requests)=={r['request'] for r in calls if r['applied']=='1'},'Applied model responses')
        for ref,q in requests.items():
            require(q['prompt'] and q['answer'] and q['images'],'Incomplete model record')
            require(all(not path or expected[path]==h for label,h,path in q['images']),'Model attachment')
        if task!='air':
            targets=rows(task+'-targets.csv')
            require(len(targets)==len({e['id'] for e in targets})==(1000 if n==64 else 96),'Target inventory')
            if n==128:
                require(set(Counter(r['label'] for r in targets).values())=={16},'Six tracking classes')
                require(all(r['qualified']!='True' or float(r['best_continuous_s'])>=5 for r in targets),'Tracking duration')
    print('Checked 224 pilots, model decisions, camera timestamps, targets and moving classes')
    require(rows('usage.csv')==formatted(fleet['usage']),'Per-call task table')
    require(rows('aircraft.csv')==formatted(fleet['units']),'Individual rates')
    require(len(fleet['usage'])==17 and set(r['id'] for r in fleet['usage'][:-1])==set(runs),'Task coverage')
    for row in fleet['usage']:
        require(row['model']=='qwen3.7-flash' and row['measured']<=row['requests'],'Usage report')
        require(abs(row['share']-100*row['image']/row['input'])<.001,'Image fraction')
        require((row['gap'] is None)==(row['gaps']==0),'Timing coverage')
    log=rows('air-calls.csv')
    require(len(log)==2614 and len(fleet['units'])==64,'Air requests')
    def check_rate(row,items):
        diffs=[float(c['gap_s']) for c in items if c['gap_s']]
        require(abs(sum(diffs)/len(diffs)-row['gap'])<.00001,'Mean interval')
        for k in ('input','image','output'):
            require(abs(sum(int(c[k]) for c in items)/len(items)-row[k])<.00001,'Token mean '+k)
        require(abs(row['share']-100*row['image']/row['input'])<.001,'Image share')
    for i,row in enumerate(fleet['units']):
        require(row['id']==f'U{i:02}','Aircraft ID')
        calls=[c for c in log if c['id']==row['id']]
        require(row['requests']==len(calls) and not calls[0]['gap_s'],'Request count')
        for j,c in enumerate(calls):
            require(int(c['text'])+int(c['image'])==int(c['input']),'Input breakdown')
            if j:require(float(c['gap_s'])==float(c['start_s'])-float(calls[j-1]['start_s']),'Adjacent gap')
            if row['retired'] is not None:require(float(c['start_s'])<row['retired'],'Retirement time')
        check_rate(row,calls)
    for group,(a,b) in zip(fleet['groups'],[(0,64),(0,16),(16,64)]):
        check_rate(group,[c for c in log if a<=int(c['id'][1:])<b])
    check_rate(fleet['usage'][0],log)
    print('Checked 64 timing records, 2614 calls, 17 reference task averages and 260 synchronized air samples')
    for role,name in zip(show['roles'],('search','blue3')):
        require(role==read('agent/flight/flight16x48/'+name+'_team.json'),'Skill definitions')
    require(len(show['cases'])==3,'Missing trace')
    for case in show['cases']:
        require(case['request']<case['adopted']<case['effective'],'Request timing')
        require(case['decision']['tool']==case['action']['tool'],'Tool mapping')
        for event in case['events']:
            require(event['actor'] in (case['sender'],case['receiver']),'Unexpected event actor')
            if event['module']=='Communication':
                # A reply can also cite a query read on an earlier cycle.
                times=[]
                for seq in re.findall(r'#(\d+)',event['input']+' '+event['output']):
                    src,issued,read_at,dest=recent[int(seq)]
                    actor=int(event['actor'][1:])
                    require(src==actor or actor in dest,'Wrong participant for #'+seq)
                    times.append(issued if src==actor else read_at)
                if times:
                    require(max(times)==event['t'],'Incorrect communication time')
        for packet in case['radio']:
            src,issued,read_at,dest=recent[packet['seq']]
            require(packet['sender']==f'U{src:02}' and issued==packet['issued']
                    and read_at==packet['consumed'] and len(dest)==packet['deliveryCount'],'Trace receipt')
        for img in case['images']:
            require(expected.get('assets/inputs/'+Path(img['path']).name)==img['sha256'],'Request JPEG mismatch')
        ids=[case['sourceFrame'],case['tool']['frame']]
        for t in (case['request'],case['effective'],case['effective']+.25):
            ids.extend([case['receiver']+'-'+cam+format(round(t*4),'04') for cam in 'FD'])
        for view in ids:require('data/views/'+view+'.jpg' in expected,'Missing view '+view)
    episodes=json.loads((BASE/'data/timing.js').read_text(encoding='utf8').removeprefix('window.moduleTimeline='))
    require([d['agent'] for d in episodes]==[11,36],'Timeline episodes')
    for d in episodes:
        rows=d['cycles']
        require(d['end']-d['start']==30 and d['dt']==.25 and len(rows)==120,'Timeline length')
        require(sum(r['exec']['steps'] for r in rows)==600,'Physics step count')
        require(sum(r['sense']['n'] for r in rows)==d['summary']['detections'],'Detection counts')
        packets=d['packets']
        for i,r in enumerate(rows):
            t=d['start']+i*.25
            require(t==r['t']==r['k']/4 and r['exec']['decided']==t-.25,'Cycle clock')
            require(len(r['sense']['frames'])==2 and r['memory']['n']==len(r['memory']['items']),'Frame or memory count')
            for group,field in [('sent','issued'),('received','consumed'),('queued','shot')]:
                require(all(packets[str(n)][field]==t for n in r['radio'][group]),'Packet event time')
            for n in r['memory']['refs']+r['memory']['stateRefs']:
                require(packets[str(n)]['consumed']<=t,'Track used before receipt')
        require(len(d['calls'])==3,'Missing timeline calls')
        for a in d['calls']:
            for stamp,field in [('t','issue'),('end','adopt'),('effective','rid')]:
                row=rows[round((a[stamp]-d['start'])*4)]
                require(row['exec' if field=='rid' else 'plan'][field]==a['rid'],'Request and action link')
    for name in ('agent','timing','timing36','exchange'):
        require('assets/architecture/'+name+'.svg' in expected,'Missing architecture figure')
    records=wrapper('data/review.js')
    with (BASE/'data/decisions.csv').open(encoding='utf8') as f: cases=list(csv.DictReader(f))
    require(cases==records['cases'] and Counter(r['sign6'] for r in cases)==Counter(gain=22,tie=23,loss=107),'Decision review')
    require(read('data/dispatch.json')==records['dispatch'],'Dispatch')
    require(expected['assets/U00-F0000.jpg']=='8c55ceb2407e6a059a6f063fb27be279123b3c3c6533984e304c190bd85c693e','Forward request image')
    require(expected['assets/U00-D0000.jpg']=='5447d733e742ad7d4aeee95303cbbba7c34a75452481df776054811ae4dbdfd8','Downward request image')
    models=read('agent/flight/config/vehicles.json')
    require(len(models)==132,'Vehicle pack')
    for item in models:
        require(item['license']=='CC0-1.0' and expected['agent/flight/vehicles/models/'+item['key']+'.glb']==item['sha256'],item['key'])
    print('Checked',dict(samples),'samples,',actions,'air actions,',messages,'air transmissions and',len(models),'GLBs')
    with zipfile.ZipFile(BASE/'downloads/multi-uav-agent-code.zip') as z:
        require(z.testzip() is None,'Invalid code ZIP')
        require(len(z.namelist())==len(set(z.namelist())),'Duplicate ZIP entry')
        names={key.removeprefix('Multi-UAV-Agent/') for key in z.namelist()}
        require({'LICENSE','CITATION.bib','CITATION.cff','docs/references.bib','scenes/sources.json','README.md','requirements.txt','agent/yard/run.py','agent/flight/run.py','configs/ground.json'}<=names,'Missing offline entry point')
        for path in z.namelist():
            require(path.startswith('Multi-UAV-Agent/'),'Invalid archive root')
            key=path.removeprefix('Multi-UAV-Agent/')
            if key=='docs/site-template.html.txt':key='index.html'
            require(key in expected and key!='downloads/multi-uav-agent-code.zip',path)
            require(sha256(z.read(path)).hexdigest()==expected[key],path)
        require(z.read('Multi-UAV-Agent/LICENSE')==(BASE/'LICENSE').read_bytes(),'Packaged license differs')
        print('Verified',len(z.namelist()),'code package files.')
    print('Publication checks passed.')

if __name__=='__main__':
    main()
