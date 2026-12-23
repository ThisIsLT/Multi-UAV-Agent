import sys,os
from pathlib import Path
HERE=Path(__file__).resolve().parent
LEGACY=HERE.parents[1]/'flight16x48'
OUT=Path(os.environ.get("FLEET_RUNS",Path.cwd()/"runs")).resolve()
BASE=HERE.parents[1]/'config'
sys.path.insert(0,str(LEGACY))
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
