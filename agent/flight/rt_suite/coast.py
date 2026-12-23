"""Reattach the public identity of a moving track after a long blind interval.
No change to detection, class vote, trajectory or model selection. A retired
identity cannot be used twice in the same tick. Evaluation runs only after close.
"""
import math
from stable_ledger import Stable
from tracks import sep
class Coast(Stable):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.alias={};self.history={}
    def update(self,t,items):
        group=super().update(t,items)
        assigned={self.alias.get(q['track'],q['track']) for q in group}
        self.history={k:d for k,d in self.history.items() if t-d[0]<=16.}
        offers=[]
        for v in group:
            agent=self.all[v['track']]
            if v['n']!=1:continue
            for k,(stamp,p,vel,length,code) in self.history.items():
                gap=t-stamp
                if k in assigned or gap<=6:continue
                travel=sep(p,agent.x)
                if not (gap*1.1<travel<gap*5.):continue
                scale=abs(agent.appearance[0]-length)
                d=sep(p+gap*vel,agent.x)
                if scale>1.3 or d>4.5+.32*gap:continue
                if code not in agent.w and d>2.2:continue
                offers.append((d+scale+(code!=agent.code),k,v['track']))
        taken=set()
        for cost,k,new in sorted(offers):
            if new in taken or k in assigned:continue
            if any(abs(e-cost)<1. and (k==i or j==new) and (k,new)!=(i,j) for e,i,j in offers):continue
            self.alias[new]=k;assigned.add(k);taken.add(new);self.history.pop(k,None)
        for q in group:
            original=q['track'];tr=self.all[original];k=self.alias.get(original,original)
            if q['moving'] and q['n']>=4 and q['strong'] and 1.6<math.hypot(tr.v[0],tr.v[2])<5.:
                self.history[k]=(t,tr.x.copy(),tr.v.copy(),tr.appearance[0],tr.code)
            elif not q['moving'] and q['n']>=4:self.history.pop(k,None)
            q['track']=k
        assert len(set(v['track'] for v in group))==len(group)
        return group
if __name__=='__main__':
    from pathlib import Path
    import stable_ledger,ledger_eval,sys
    stable_ledger.Stable=Coast
    ledger_eval.main(Path(sys.argv[1]),sys.argv[2:])
