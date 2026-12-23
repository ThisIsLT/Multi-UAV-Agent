"""Experimental voter, always leave pilot decisions and measurements intact."""
from stable_ledger import Stable
class EvidenceGate(Stable):
    geometry_only=False
    def update(self,t,items):
        gated=[]
        for item in items:
            vote=item.get('hint')
            if vote and (self.geometry_only or (item.get('fit')==2 and item['suggest'] and vote['code']!=item['suggest'][0])):
                item=dict(item)
                item.pop('hint')
            gated.append(item)
        return super().update(t,gated)
if __name__=='__main__':
    from pathlib import Path
    import stable_ledger,ledger_eval,sys
    # Only the isolated replay imports this override. Original pilot decisions
    # and all ground-truth associations are read back after forecasts are sealed.
    stable_ledger.Stable=EvidenceGate
    if '--geometry-only' in sys.argv:
        sys.argv.remove('--geometry-only')
        EvidenceGate.geometry_only=True
    ledger_eval.main(Path(sys.argv[1]),sys.argv[2:])
