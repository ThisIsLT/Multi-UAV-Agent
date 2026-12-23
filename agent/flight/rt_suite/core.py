"""Monotonic paced execution, local asynchronous decisions, append-only evidence."""
import concurrent.futures as cf
from pathlib import Path
from collections import Counter
import threading,asyncio,time,json,sys,importlib.util,hashlib,math,os,platform
from statistics import mean
from queue import Queue
import numpy as np
HERE=Path(__file__).resolve().parent
OUT=Path(os.environ.get("FLEET_RUNS",Path.cwd()/"runs")).resolve()
now=time.perf_counter
def js(x):
    def scalar(v):
        if hasattr(v,'tolist'):return v.tolist()
        if isinstance(v,Path):return str(v)
        raise TypeError(type(v).__name__)
    return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':'),default=scalar)
def save(p,obj):
    tmp=p.with_suffix(p.suffix+'.partial')
    tmp.write_text(js(obj),'utf-8')
    tmp.replace(p)
def load(p):return json.loads(p.read_bytes())
def digest(x):return hashlib.sha256(x).hexdigest()
def stats(v,rate=1.):
    x=np.array(list(v),float)*rate
    if not len(x):return dict(n=0)
    return dict(n=len(x),mean=round(x.mean().item(),5),p50=round(np.percentile(x,50).item(),5),p95=round(np.percentile(x,95).item(),5),max=round(x.max().item(),5))
def snapshot(folder,paths,config):
    files={p.relative_to(HERE).as_posix():digest(p.read_bytes()) for p in paths}
    files['../flight16x48/provider.py']=digest((HERE.parent/'flight16x48/provider.py').read_bytes())
    save(folder/'plan.json',dict(config=config,source_sha=files,created=time.time(),python=sys.version,platform=platform.platform()))
class Writer:
    def __init__(self,folder):
        self.q=Queue(96);self.folder=folder;self.error=None;self.maxq=0
        self.handle=(folder/'events.jsonl').open('x',encoding='utf-8')
        self.worker=threading.Thread(target=self.loop,daemon=True);self.worker.start()
    def loop(self):
        while True:
            item=self.q.get()
            if item is None:break
            if self.error:continue
            try:
                row,files=item
                for name,data in files:
                    path=self.folder/name
                    with path.open('xb') as fp:fp.write(data)
                self.handle.write(js(row)+'\n')
            except BaseException as e:self.error=e
    def write(self,row,files=()):
        if self.error:raise self.error
        self.q.put((row,files));self.maxq=max(self.maxq,self.q.qsize())
    def close(self):
        self.q.put(None);self.worker.join();self.handle.close()
        if self.error:raise self.error
class Clock:
    def __init__(self,dt,paced=True):
        self.dt=dt;self.paced=paced;self.records=[];self.zero=now()
    def begin(self):
        k=len(self.records)
        self.start=self.zero+k*self.dt
        if self.paced and now()<self.start:time.sleep(max(0,self.start-now()))
        self.issued=now()
        return k*self.dt
    def finish(self,**stage):
        done=now()
        self.records.append(dict(seq=len(self.records),release_s=self.start-self.zero,actual_s=self.issued-self.zero,
            result_s=done-self.zero,late_s=max(0.,done-self.start-self.dt),compute_s=done-self.issued,**stage))
    def report(self,dir):
        stop=self.zero+len(self.records)*self.dt
        if self.paced and now()<stop:time.sleep(max(0,stop-now()))
        wall=now()-self.zero
        r=self.records
        missed=sum(x['late_s']>0. for x in r)
        sims=len(r)*self.dt
        save(dir/'timing.json',r)
        return dict(sim_s=sims,wall_s=wall,rtf=sims/wall,nominal_hz=1/self.dt,observed_hz=len(r)/wall,
            paced=self.paced,missed=missed,deadline_rate=(len(r)-missed)/len(r),max_late_ms=max(x['late_s'] for x in r)*1000,
            stages_ms={k:stats((x[k] for x in r),1000.) for k in r[0] if k.endswith('_s') and k not in ('release_s','actual_s','result_s')},
            release_to_output_ms=stats((x['result_s']-x['release_s'] for x in r),1000.))
def get_provider():
    d=HERE.parent/'flight16x48'
    # Resolve the existing provider's constant without mixing ground or aircraft imports.
    spec=importlib.util.spec_from_file_location('rt_air_transport',d/'provider.py')
    m=importlib.util.module_from_spec(spec)
    prev=sys.modules.pop('settings6',None)
    sys.path.insert(0,str(d))
    try:spec.loader.exec_module(m)
    finally:
        sys.path.remove(str(d));sys.modules.pop('settings6',None)
        if prev:sys.modules['settings6']=prev
    return m.Provider()
class Brain:
    """One in-flight request per local agent. No network wait in the control loop."""
    def __init__(self,folder,n=8):
        self.dir=folder;self.zero=now();self.pending={};self.history=[];self.serial=0
        self.api=get_provider()
        self.ready=threading.Event()
        def serve():
            self.loop=asyncio.new_event_loop();asyncio.set_event_loop(self.loop);self.limit=asyncio.Semaphore(n)
            self.ready.set();self.loop.run_forever();self.loop.close()
        self.thread=threading.Thread(target=serve,daemon=True);self.thread.start();self.ready.wait()
    def ask(self,i,t,prompt,options,images=(),context=None,tokens=120):
        if i in self.pending:return False
        self.serial+=1;rid=f'U{i:02}-R{self.serial:04}'
        item=dict(rid=rid,i=i,issued_sim=t,issued_wall=now()-self.zero,prompt=prompt,options=options,
            context=context,images=[dict(path=p,sha=digest(b)) for p,b in images])
        async def run():
            async with self.limit:
                item['dispatch_wall']=now()-self.zero
                try:res=await asyncio.wait_for(self.api.ask(i,prompt,[b for p,b in images],tokens),timeout=12.)
                except asyncio.TimeoutError:res={'ok':False,'error':'timeout'}
                item['received_wall']=now()-self.zero
                item['reply']=res
                return item
        self.pending[i]=asyncio.run_coroutine_threadsafe(run(),self.loop)
        return True
    def collect(self,t,wait=0):
        if wait and self.pending:cf.wait(list(self.pending.values()),timeout=wait)
        results={}
        for i,f in list(self.pending.items()):
            if not f.done():continue
            del self.pending[i];q=f.result();q.update(considered_sim=t,considered_wall=now()-self.zero,status='unused')
            try:
                x=json.loads(q['reply']['text'])
                if not q['reply']['ok'] or not isinstance(x,dict):raise ValueError
                q['parsed']=x
            except (KeyError,TypeError,ValueError):q.update(parsed=None,status='error' if not q['reply'].get('ok') else 'invalid')
            self.history.append(q);results[i]=q
        return results
    def close(self,t):
        while self.pending:
            for r in self.collect(t,wait=.35).values():
                if r['status']=='unused':r['status']='after_stop'
        asyncio.run_coroutine_threadsafe(self.api.close(),self.loop).result(8)
        self.loop.call_soon_threadsafe(self.loop.stop);self.thread.join()
        q=sorted(self.history,key=lambda r:r['issued_wall'])
        save(self.dir/'requests.json',q)
        return dict(model=self.api.model,issued=len(q),responses=sum(bool(r['reply'].get('ok')) for r in q),
            applied=sum(r['status']=='applied' for r in q),agents=sorted({r['i'] for r in q if r['status']=='applied'}),
            status=Counter(r['status'] for r in q),latency_ms=stats((r['received_wall']-r['dispatch_wall'] for r in q),1000),
            queue_ms=stats((r['dispatch_wall']-r['issued_wall'] for r in q),1000),
            tokens=sum(r['reply'].get('usage',{}).get('total_tokens',0) for r in q))
