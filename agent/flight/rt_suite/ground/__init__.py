"""Live vehicle sensor. The controller only receives geometric observations and camera frames."""
from .catalog import PUBLIC as CATALOG
from .pipe import encode,mapped
import json,os,secrets,subprocess,sys,shutil,hashlib,time,math
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent

class Worker:
    def __init__(self,name,log,config):
        si=subprocess.STARTUPINFO()
        si.dwFlags|=subprocess.STARTF_USESHOWWINDOW;si.wShowWindow=subprocess.SW_HIDE
        env={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('KEY','SECRET','TOKEN','PASSWORD','QWEN','DASHSCOPE'))}
        env.update(PYTHONIOENCODING='utf-8',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
        executable=Path(sys.executable).with_name('pythonw.exe')
        with log.open('xb') as f:
            self.p=subprocess.Popen([str(executable),'-u','-B','-m','ground.'+name],cwd=HERE.parent,startupinfo=si,
                creationflags=subprocess.CREATE_NO_WINDOW|8,env=env,stdin=-1,stdout=-1,stderr=f)
        self.log=log
        self.submit(config)
    def submit(self,row):
        self.p.stdin.write(encode(row));self.p.stdin.flush()
    def read(self):
        value=self.p.stdout.readline()
        if not value:raise RuntimeError(f'Ground sensor closed unexpectedly, see {self.log}')
        return json.loads(value)
    def close(self):
        if self.p.poll() is None:
            try:self.submit(None)
            except OSError:pass
            self.p.stdin.close()
        self.p.stdout.close()
        try:return self.p.wait(timeout=25)
        except subprocess.TimeoutExpired:
            self.p.kill();return self.p.wait()

class Ground:
    def __init__(self,root,seed=64012,moving=0,count=38,side=512,workers=6,pipelined=False):
        self.root=root=Path(root).resolve()
        root.mkdir(parents=True,exist_ok=True)
        if list(root.iterdir()):raise FileExistsError(root)
        assert 192<=side<=1280 and 1<=workers<=16
        atlas=HERE.parents[1]/'config/atlas.jpg'
        assert hashlib.sha256(atlas.read_bytes()).hexdigest()=='d99f3f8a42004f1403021649e05e0e02a5e0347e22ce153d383711201256ff2b'
        shutil.copyfile(atlas,root/'atlas.jpg')
        (root/'catalog.json').write_text(json.dumps(CATALOG,indent=1),'utf8')
        self.stream=(root/'observations.jsonl').open('xb')
        self.index=0;self.last=-1.;self.children=[];self.closed=False
        name='ground_'+secrets.token_hex(16)
        self.mem,self.colors,self.depths=mapped(side,name)
        cfg=dict(root=str(root),seed=seed,moving=moving,count=count,side=side)
        self.split=workers if pipelined else 0
        if pipelined:cfg.update(split=self.split)
        try:
            self.scene=Worker('private',root/'renderer.log',dict(cfg,buffer=name));self.children.append(self.scene)
            self.workers=[]
            for i in range(workers):
                w=Worker('perceive',root/f'worker{i}.log',[side,name])
                self.workers.append(w);self.children.append(w)
            self.info=self.scene.read()['info']
            for w in self.workers:assert w.read() is True
            (root/'sensor.json').write_bytes(encode(dict({k:v for k,v in cfg.items() if k!='root'},workers=workers,renderer=self.info)))
        except BaseException:
            self.close(failed=True);raise
    def capture(self,t,views):
        if self.closed or not 1<=len(views)<=64:raise ValueError('ground camera count')
        if not math.isfinite(t) or t<=self.last:raise ValueError('exposure order')
        self.last=t
        request=[]
        for v in views:
            i=int(v['i']);pos=list(map(float,v['pos']));aim=list(map(float,v['aim']));fov=float(v.get('fov',68))
            if not (0<=i<64 and 10<=fov<=110 and len(pos)==len(aim)==3 and aim[1]<pos[1]):raise ValueError(v)
            request.append(dict(i=i,pos=pos,aim=aim,fov=fov,frame=f'U{i:02}-F{self.index:06d}' if t>=0 else f'U{i:02}-warm'))
        assert len(set(q['i'] for q in request))==len(request)
        start=time.perf_counter()
        self.scene.submit([t,request])
        raw=[];result=[None]*len(request);records=[]
        pending=set()
        def drain(worker):
            for k,size,items,cov,total,ms in worker.read():
                row=raw[k];d=self.depths[k].copy();rgb=self.colors[k].reshape(-1)[:size].tobytes()
                assert size>10 and rgb[:2]==b'\xff\xd8'
                result[k]=dict(row,depth=d,rgb=rgb,items=items,coverage=cov)
                records.append(dict(frame=row['frame'],i=row['i'],meta=hashlib.sha256(encode(row)).hexdigest(),depth=hashlib.sha256(d).hexdigest(),rgb=hashlib.sha256(rgb).hexdigest(),items=items,total=total,process_ms=ms))
            pending.remove(worker)
        while len(raw)<len(request):
            chunk=self.scene.read()
            assert len(chunk)==min(self.split or len(request),len(request)-len(raw))
            assert all(set(r)=={'i','frame','side','t','matrix','pose','fov'} for r in chunk)
            pos=len(raw);raw.extend(chunk)
            assert all(v['frame']==request[pos+i]['frame'] for i,v in enumerate(chunk))
            rendered=time.perf_counter()
            jobs=list(enumerate(chunk,pos));active=self.workers[:len(jobs)]
            for j,worker in enumerate(active):
                if worker in pending:drain(worker)
                worker.submit(jobs[j::len(active)])
                pending.add(worker)
        for worker in self.workers:
            if worker in pending:drain(worker)
        assert len(records)==len(result) and all(r is not None for r in result)
        if t>=0:
            self.stream.write(encode(dict(t=t,views=records,render_ms=round((rendered-start)*1e3,3),capture_ms=round((time.perf_counter()-start)*1e3,3))))
            self.index+=1
        return result
    def close(self,failed=False):
        if self.closed:return
        self.closed=True
        flags=[w.close() for w in self.children]
        self.stream.close()
        self.depths=self.colors=None;self.mem.close()
        if not failed:
            assert not any(flags),flags
            (self.root/'closed.json').write_bytes(encode(dict(batches=self.index,closed=True)))
    def __enter__(self):return self
    def __exit__(self,t,v,tb):self.close(failed=t is not None)

def evaluate(root):
    root=Path(root)
    if not (root/'closed.json').is_file():raise RuntimeError('evaluation requires closed flight')
    from .offline import evaluate as _evaluate
    return _evaluate(root)
