"""Read prebuilt mesh buffers. The cache builder runs independently."""
from pathlib import Path
import os,json
OUT=Path(os.environ.get("FLEET_DATA",Path.cwd()/"data")).resolve()
TOKYO=Path(os.environ.get('FLEET_TOKYO',OUT/'tokyo')).resolve()/'public'
CACHE=Path(os.environ.get('FLEET_MESH',OUT/'AirTilesV1')).resolve()
def load():
    metadata=CACHE/'geometry.json'
    if not metadata.is_file():
        raise FileNotFoundError('Missing AirTilesV1/geometry.json. See the flight asset guide.')
    items=json.loads(metadata.read_bytes())
    for row in items:
        if not (CACHE/row['key']).resolve().is_relative_to(CACHE):
            raise ValueError('Mesh entry outside the cache')
    return items
