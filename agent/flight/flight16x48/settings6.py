from pathlib import Path
import os
OUT=Path(os.environ.get("FLEET_DATA",Path.cwd()/"data")).resolve()
COUNT=64
ORANGE=16
BLUE=48
MAP=Path(os.environ.get('FLEET_TERRAIN',OUT/'tokyo1700.npz')).resolve()
X0=-100.
Z0=-50.
S=2.0
