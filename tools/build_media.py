"""Rebuild the synchronized web camera tiles from the original simulator receipts."""
import argparse
from pathlib import Path
import json
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np

cv2.setNumThreads(1)
GROUPS = "StaticStable AtlasExtraStatic TaskCodes MixedV3 TurnEast TurnWest".split()
def load_rows(f):
    with f.open('rb') as src:
        for line in src:
            yield json.loads(line)

def resize(image, n):
    return cv2.resize(image,(n,n),interpolation=cv2.INTER_AREA)

def save(path, image, quality):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(cv2.imencode('.jpg',image,[cv2.IMWRITE_JPEG_QUALITY,quality])[1].tobytes())

def combine(images,cols):
    return np.vstack([np.hstack(images[j:j+cols]) for j in range(0,len(images),cols)])

def tile_air(job):
    path, images=job
    save(path,combine([resize(cv2.imdecode(np.frombuffer(data,np.uint8),1),96) for data in images],16),58)

def air(root, dest):
    src=root/'air_dev'/'AirRT3Local'
    rows=iter(load_rows(src/'frames.jsonl'))
    # Keep only the compressed JPEG preview. Skip private masks and depth.
    with (src/'camera.bin').open('rb') as stream, ThreadPoolExecutor(5) as pool:
        for k in range(0,2160,40):
            jobs=[]
            for tick in range(k,k+40):
                path=dest/'air'/f'{tick}.jpg'
                images=[]
                for slot in range(128):
                    r=next(rows)
                    assert r['i']==slot//2 and r['cam']==('front','down')[slot%2] and r['t']==tick/4
                    off,n=r['jpeg']
                    stream.seek(off)
                    images.append(stream.read(n))
                jobs.append((path, images))
            list(pool.map(tile_air,jobs))
            if k%320==0: print("Air",k)
        assert next(rows,None) is None

def ground(root, dest):
    for name in GROUPS:
        src=root/name
        def encode(pair):
            k,r=pair
            assert r['t']==k/4 and [v['i'] for v in r['views']]==list(range(16))
            save(dest/name/f'{k}.jpg',combine([resize(cv2.imread(str(src/'images'/(v['frame']+'.jpg'))),160) for v in r['views']],4),74)
        with ThreadPoolExecutor(5) as pool:
            list(pool.map(encode,enumerate(load_rows(src/'events.jsonl'))))
        print(name)
    
def yard(root,dest):
    src=root/'Y3PlanA'
    for s in json.loads((src/'suite.json').read_bytes()):
        key=s['key']
        for k,r in enumerate(load_rows(src/key/'events.jsonl')):
            def get(item):
                return cv2.imread(str(src/key/item['path']))
            for v in r['survey']:
                img=get(v)
                save(dest/key/f"{k}-{v['cam']}.jpg",cv2.resize(img,(640,round(640*img.shape[0]/img.shape[1])),interpolation=cv2.INTER_AREA),84)
            tiles=[]
            for i in s['controlled']:
                vs=r['images'][str(i)]['images']
                assert [v['cam'] for v in vs]==['front','right','back','left','down']
                tiles.extend([resize(get(v),180) for v in vs])
            save(dest/key/f'{k}.jpg',combine(tiles,5),80)
        print(key,k+1)
    events=json.loads((root/'Y3ClearFilms/movies.json').read_bytes())['Y3PlanA/collection_delivery']
    for i, evt in enumerate(events):
        for j,p in enumerate(evt['poses']):
            img=cv2.imread(str(root/p['path']))
            save(dest/'lift'/f'{i}-{j}.jpg',cv2.resize(img,(680,round(680*img.shape[0]/img.shape[1])),interpolation=cv2.INTER_AREA),85)
            
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('evidence',type=Path,help='Local rt_suite evidence root')
    ap.add_argument('--out',type=Path,default=Path('data'))
    ap.add_argument('--groups',nargs='+',default=['air','ground','yard'],choices=['air','ground','yard'])
    args=ap.parse_args()
    for key in args.groups:
        globals()[key](args.evidence,args.out)
