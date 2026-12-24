"""Assets and derived data remain outside the source tree when FLEET_MESH is set."""
from pathlib import Path
import os

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("FLEET_MESH", HERE / "cache")).resolve()
FLIGHT = Path(os.environ.get("FLEET_FLIGHT", HERE.parents[1])).resolve()
TOKYO = Path(os.environ.get("FLEET_TOKYO", "data/tokyo")).resolve() / "public"
X0, Z0, L = -500, -700, 2000
PPM = 4
