"""Independent third-iteration runner for the closed Tokyo air simulation only."""
from bootstrap import OUT,HERE
import concurrent_fly as cf
import focus3_sight
import fly
from spacing_route import SpacingRoute
import argparse,asyncio,sys,time,datetime
import numpy as np

class EvidenceNote:
    """Sparse measurements keep the transmitted original quality and frame."""
    def ingest(self,items,stamp,src,seq=0):
        super().ingest(items,stamp,src,seq)
        if items:
            weak={tuple(r['xyz']) for r in items if r['q']<=.49}
            if weak:
                for m in self.memory.values():
                    if m['source']==src and m['t']==stamp and tuple(m['p']) in weak:
                        m['weak_at']=stamp

    def weak(self,key):
        m=self.memory[key]
        return m.get('weak_at')==m['t']

    def question(self):
        prompt=super().question()
        current=[key for key in self.active[:16] if self.weak(key)]
        if current:
            prompt+='\nDistant sparse candidates observed here or by peers '+','.join(current)+'. A single paint pixel is supported only by depth and background. Check repeat updates, peer reports and new images.'
        return prompt

    def act(self):
        row=super().act()
        key=row.get('track')
        if key in self.memory and self.weak(key):
            m=self.memory[key]
            row['sparse_source']=dict(sender=m['source'],frame=m['frame'],seq=m['seq'],age=m['age'])
            row['text']+=' Sparse return from U%02d %s. Verify against local tracks.'%(m['source'],m['frame'])
            if m['age']<.76 and m['d']>=42.:
                row['next_front_fov']=self.lens=34.
        return row

class Search(EvidenceNote,fly.Orange3):pass
class Avoid(EvidenceNote,fly.Blue3):pass

class Dispersion(SpacingRoute):
    """Reconsider a crowded street early, using only fresh received reports."""
    def guide(self,a,turn,origin,weight):
        if (round(a.t*4)+a.i)%4==0 and self.replan>a.t and self.path:
            refs=[state['seq'] for _,x,state in a.team_positions()
                  if a.t-state['t']<=1. and ((x-a.p)@(x-a.p))<32.**2]
            if len(refs)>=3 and a.t-getattr(self,'updated',-99.)>=2.:
                self.updated=a.t
                self.replan=a.t
                self.nearby_refs=refs
        return super().guide(a,turn,origin,weight)

    def path_velocity(self,a,keys,turn):
        v=super().path_velocity(a,keys,turn)
        if getattr(self,'updated',None)==a.t:
            a.blue_path['crowd_refs']=self.nearby_refs
        return v

def configure(a):
    if not a.baseline_detector:fly.sense=focus3_sight.sense
    if not a.baseline_notes:fly.Orange3,fly.Blue3=Search,Avoid
    if not a.baseline_spacing:fly.SpacingRoute=Dispersion
    cfg=cf.config(a)
    cfg.update(variant='air_focus3',sparse_rgbd=not a.baseline_detector,
               local_evidence_notes=not a.baseline_notes,adaptive_spacing=not a.baseline_spacing,
               sparse_limits='>=1 paint, >=1 depth, optical depth 18..295 m, 7/8 farther ring, hue and footprint tests')
    return cfg

def main():
    import json
    preset=json.loads((HERE.parents[1]/"config/air.json").read_bytes())
    p=argparse.ArgumentParser()
    p.add_argument('name')
    for opt in ['baseline_detector','baseline_notes','baseline_spacing']:
        p.add_argument('--'+opt.replace('_','-'),action='store_true')
    p.add_argument('--duration',type=float,default=540.)
    p.add_argument('--seed',type=int,default=190581)
    p.add_argument('--start-at')
    p.add_argument('--qwen',action='store_true')
    a=p.parse_args()
    if a.start_at:
        when=datetime.datetime.fromisoformat(a.start_at)
        print('scheduled local',when,flush=True)
        while (left:=(when-datetime.datetime.now()).total_seconds())>0:time.sleep(min(1.,left))
    a.side=preset["side"];a.spacing=preset["spacing"];a.paced=True
    a.interval=preset['api_interval'];a.ttl=preset['model_ttl'];a.archive='full';a.scalar=a.keep_outside=False
    if not a.name.isascii() or not a.name.replace('-','').replace('_','').isalnum():raise ValueError('Invalid run name')
    root=OUT/a.name
    root.mkdir(parents=True,exist_ok=False)
    fly.config=configure
    fly.Atlas=cf.ConcurrentAtlas
    fly.observe=cf.ConcurrentAtlas.stream
    fly.save(root/'driver.json',dict(argv=sys.argv[1:],variant='air_focus3',engine=cf.VERSION,timing=cf.TIMING,
        sha256={k:fly.sha((HERE/k).read_bytes()) for k in ('focus3_fly.py','focus3_sight.py','concurrent_fly.py','fly.py','volume.py','peak_check.py')}))
    asyncio.run(fly.fly(a))
    fly.save(root/'rejected.json',sorted(cf.rejected,key=lambda z:(z['t'],z['frame'])))

if __name__=='__main__':main()
