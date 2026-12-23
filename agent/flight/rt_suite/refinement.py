"""Second revision, no simulated identity or city-specific thresholds by position."""
import numpy as np,cv2
from tracks import Pilot,Bank,Track,sep,rank
from scipy.optimize import linear_sum_assignment
from core import digest,js
def packet(frame,options):
    if not options:return None
    thumb=cv2.imdecode(np.frombuffer(frame['rgb'],np.uint8),cv2.IMREAD_COLOR)
    cols=min(3,len(options));size=180
    jpg=np.full((size*((len(options)+cols-1)//cols),size*cols,3),238,'u1')
    for j,item in enumerate(options):
        x,y,w,h=map(int,item['box'])
        edge=max(w,h);pad=max(4,int(edge*.22))
        roi=thumb[max(y-pad,0):y+h+pad,max(x-pad,0):x+w+pad]
        scale=min(168/roi.shape[1],144/roi.shape[0])
        tile=cv2.resize(roi,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
        ly=180*(j//cols);lx=180*(j%cols)
        yy=ly+30+(145-tile.shape[0])//2;xx=lx+(180-tile.shape[1])//2
        jpg[yy:yy+tile.shape[0],xx:xx+tile.shape[1]]=tile
        cv2.rectangle(jpg,(lx+1,ly),(lx+178,ly+27),(55,41,18),-1)
        cv2.putText(jpg,'KEY '+str(item['key']),(lx+9,ly+21),cv2.FONT_HERSHEY_SIMPLEX,.63,(250,250,250),1,cv2.LINE_AA)
    return cv2.imencode('.jpg',jpg,[cv2.IMWRITE_JPEG_QUALITY,93])[1].tobytes()
class RefinedPilot(Pilot):
    def request(self,frame,items,catalog):
        _,opts=super().request(frame,items,catalog)
        if not opts:
            return 'No candidates passed quality checks. Scan. Return only {"key":0,"code":0,"skill":"scan","why":"empty view"}.',opts
        prompt=('Classify vehicles in a simulation. Image 1 is the raw view, image 2 has enlarged crops labeled with independent KEY numbers, image 3 is the public guide. '
                'Select one local key from the upper left corner of a crop. The key is independent of the class code. '
                'Choose the best visual match from top, the candidate codes based on 3D outlines. '
                'Roof color alone is insufficient evidence of propulsion or purpose. Prioritize moving vehicles. Use follow for motion and verify otherwise. '
                'Return one JSON object in English with integer key and code, skill follow or verify, and one visible structure in why, at most 14 words.\n'+catalog+'\nOptions '+js(opts))
        return prompt,opts
    def receive_model(self,q,t):
        r=q['parsed']
        if r and q['options'] and r.get('code') not in next((v['top'] for v in q['options'] if v['key']==r.get('key')),[]):
            q['status']='outside_shortlist';return
        super().receive_model(q,t)
    def decide(self,t,peers):
        # Use external position cues to help only when no fresh, moving
        # observation already occupies the local camera. Never turn away
        # from one vehicle solely to chase another pilot's new report.
        keep=any(a.moving and t-a.t<=.5 and sep(a.x,self.p)<39. for a in self.local.all.values())
        if keep:
            peers=[]
            if self.focus is not None:
                a=self.local.all.get(self.focus)
                if not a or not a.moving:self.focus=None
        else:
            projected=[]
            for m in peers:
                rows=[]
                for a in m['items']:
                    if a['moving'] and a['n']>=4 and 1.75<=np.linalg.norm(a['vel'])<=7.:
                        x=np.array(a['xyz'])
                        if sep(x,self.home)>sep(x+np.array(a['vel']),self.home) and sep(x,self.home)<50:rows.append(a)
                if rows:projected.append(dict(m,items=rows))
            peers=projected
        return Pilot.decide(self,t,peers)
class Merge(Bank):
    """Keep lost motion tracks briefly. Require size and speed agreement after blind gaps."""
    def __init__(self,adaptive=True):
        super().__init__(adaptive)
        self.retained={}
    def update(self,t,items):
        before=set(self.all)
        previous={i:a for i,a in self.all.items() if a.moving and a.n>=4 and a.strong>0}
        group=super().update(t,items)
        if not self.adaptive:return group
        used=set(v['track'] for v in group)
        self.retained.update(previous)
        self.retained={i:a for i,a in self.retained.items() if t-a.t<=6.0 and a.moving}
        sources=[a for i,a in self.retained.items() if i not in used and 2.25<t-a.t<=6]
        children=[v for v in group if v['track'] not in before]
        if not sources or not children:return group
        cost=np.full((len(sources),len(children)),1e6)
        for i,a in enumerate(sources):
            age=t-a.t
            for j,v in enumerate(children):
                new=self.all[v['track']]
                pred=a.x+a.v*age
                d=sep(pred,new.x);base=sep(a.x,new.x)
                length=abs(a.appearance[0]-new.appearance[0])
                if not (d<5.+.45*age and 1.1*age<base<5.*age and length<1.25):continue
                if a.code not in new.w and d>2.5:continue
                cost[i,j]=d+length+(a.code!=new.code)
        for i,j in zip(*linear_sum_assignment(cost)):
            if cost[i,j]>=1e5:continue
            a=sources[i];v=children[j];b=self.all.pop(v['track'])
            age=t-a.t
            a.v=(b.x-a.x)/age;a.v[1]=0
            a.x=b.x;a.t=t;a.n+=1;a.h.clear();a.h.append((t,b.x))
            a.strong+=b.strong;a.last_fit=b.last_fit;a.appearance=b.appearance
            a.w.update(b.w);a.code=a.w.most_common(1)[0][0];a.model_sources.update(b.model_sources)
            a.owner=b.owner;a.frame=b.frame;a.idx=b.idx;a.quality=b.quality
            self.all[a.id]=a
            v.update(a.export(t))
        return group
