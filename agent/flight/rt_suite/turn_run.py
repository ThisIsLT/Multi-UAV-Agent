"""Live, observational identity extension to the frozen ground runner.
Launch using run.py tracking RunName. Pilots never see this ledger.
"""
from core import *
import coast
from turn_test import TurnCoast,CFG
from functools import partial
import run_ground as driver
import verify
def main():
    if sys.argv[2]=='--check':
        coast.Coast=partial(TurnCoast,mode='both')
        for key in sys.argv[3:]:
            assert load(OUT/key/'plan.json')['config']['turn_mode']=='both'
            verify.verify_ground(OUT/key)
        return
    assert '--coast' in sys.argv
    def freeze(folder,paths,config):
        snapshot(folder,paths+[HERE/k for k in ('turn_test.py','turn_run.py','ledger_eval.py')],
            dict(config,turn_mode='both',turn_config=CFG))
    # Dependency injection is confined to this process. TurnCoast was defined
    # against the archived Coast, which cannot be replaced within its own MRO.
    coast.Coast=partial(TurnCoast,mode='both')
    driver.snapshot=freeze
    driver.main()
if __name__=='__main__':main()
