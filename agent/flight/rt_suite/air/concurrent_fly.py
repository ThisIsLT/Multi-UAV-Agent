"""AirQ2 optics, overlapping CPU conversion/detection with the next GPU batch.

Lower-level benchmark module.
Only the owner of the GL context submits commands and reads the PBOs.
"""
from bootstrap import HERE, LEGACY, OUT
import argparse
import asyncio
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

import cv2
import numpy as np
import fly
from volume import filtered
from atlas_v2 import TrimAtlas

VERSION = 'rt_air_v3_trim_concurrent'
TIMING = {'render_ms': 'submission and readback including overlapped CPU work',
          'detection_ms': 'remaining CPU wait and ordered join after last dispatch',
          'sensor_ms': 'complete render, conversion, detection and scheduler latency'}
original_config = fly.config


rejected=[]
def config(args):
    original=original_config(args)
    if not args.scalar:
        import peak_check
        peak_check.install()
    if not args.keep_outside:fly.sense=filtered(fly.sense,original['bounds'],rejected)
    return dict(original, candidate_index=not args.scalar, public_bounds_margin_m=None if args.keep_outside else 1., runtime=VERSION, renderer='ConcurrentAtlas',
                detector_workers=6, sensor_timing=TIMING)


class ConcurrentAtlas(TrimAtlas):
    def __init__(self, side):
        super().__init__(side)
        self.host = [(self.raw, self.z), (np.empty_like(self.raw), np.empty_like(self.z))]
        self.info.update(runtime=VERSION, renderer='ConcurrentAtlas',
                         host_buffers=2, cpu_batch=self.cols, sensor_timing=TIMING)

    def convert_row(self, k, stop, row, raw, z, frames, rgb, dep, ids):
        # Each worker owns distinct contiguous scanlines and final camera slots.
        s = self.side
        y = row*s
        cm = z[y:y+s]
        np.multiply(cm, 100., out=cm)
        np.rint(cm, out=cm)
        for i in range(k, stop):
            x = (i-k)*s
            rgba = raw[y:y+s, x:x+s]
            cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR, dst=rgb[i])
            cv2.flip(rgb[i], 0, rgb[i])
            dep[i] = cm[::-1, x:x+s]
            ids[i] = rgba[::-1, :, 3]
        return fly.analyze(frames[k:stop], rgb[k:stop], dep[k:stop])

    def stream(self, workers, planes, views, t):
        start = perf_counter()
        n, s = len(views), self.side
        self.state[:, 1] = -2000
        for q in planes:
            i = int(q['i'])
            self.state[i, :3] = q['pos']
            self.state[i, 3] = math.radians(q['yaw'])
            self.vel[i, :3] = q['vel']
            self.aim[i*2:i*2+2, :3] = q['gaze']
        self.hull['time'].value = float(t)
        self.hull['loc'].write(self.state)
        self.hull['vel'].write(self.vel)
        self.hull['gaze'].write(self.aim)
        parts = self.visible(views)
        rgb = np.empty((n, s, s, 3), 'u1')
        dep = np.empty((n, s, s), 'u2')
        ids = np.empty((n, s, s), 'u1')
        size = self.rows*self.cols
        pending = [[], []]
        jobs = []

        def harvest(first, slot):
            # Host slots and GL transfer slots have independent lifetimes.
            # Never overwrite a host slot before its last reader has finished.
            for future in pending[slot]:
                future.result()
            raw, z = self.host[slot]
            rgba_pbo, depth_pbo = self.pbo[slot]
            rgba_pbo.read_into(raw)
            depth_pbo.read_into(z)
            end = min(n, first+size)
            pending[slot] = [
                workers.submit(self.convert_row, lo, min(end, lo+self.cols),
                               row, raw, z, views, rgb, dep, ids)
                for row, lo in enumerate(range(first, end, self.cols))]
            jobs.extend(pending[slot])

        previous = None
        for k in range(0, n, size):
            self.fbo.clear(depth=1.)
            for j, v in enumerate(views[k:k+size]):
                self.fbo.viewport = (s*(j % self.cols), s*(j//self.cols), s, s)
                self._render(k+j, v, parts)
            self.fbo.viewport = (0, 0, self.width, self.height)
            slot = (k//size) % 2
            color, depth = self.pbo[slot]
            self.fbo.read_into(color, components=4, attachment=0, alignment=1)
            self.fbo.read_into(depth, components=1, attachment=1, dtype='f4', alignment=1)
            if previous is not None:
                harvest(*previous)
            previous = (k, slot)
        if previous is not None:
            harvest(*previous)
        submitted = perf_counter()
        obs = [item for job in jobs for item in job.result()]
        return rgb, dep, ids, obs, submitted-start, perf_counter()-submitted


def snapshots(source, count=12):
    cfg = json.loads((source/'config.json').read_bytes())
    assert cfg['side'] == 448 and cfg['count'] == 64
    assert cfg['dt'] == .05 and cfg['sensor_dt'] == .25
    last = -1
    with (source/'tracks.jsonl').open('rb') as p, (source/'frames.jsonl').open('rb') as b:
        for step in range(0, int(cfg['duration']*4), int(cfg['duration']*4)//count):
            if last >= 0:
                for _ in range((step-last)*5-1):
                    next(p)
                for _ in range((step-last-1)*128):
                    next(b)
            track = json.loads(next(p))
            assert track['t'] == step*.25 and len(track['planes']) == 64
            saved = [json.loads(next(b)) for _ in range(128)]
            frames = []
            for i, shot in enumerate(saved):
                assert shot['t'] == track['t'] and shot['i'] == i//2
                assert shot['cam'] == ('down' if i % 2 else 'front')
                frames.append({key: shot[key] for key in
                               ('i', 'cam', 'pos', 'dir', 'up', 'right', 'fov', 't', 'frame')})
            yield track['t'], track['planes'], frames, saved
            last = step


def bench(root, version):
    source = OUT/'AirQ2'
    assert (source/'exit').read_text().strip() == '0', 'AirQ2 must be closed'
    rows = []
    serial = fly.observe
    concurrent = ConcurrentAtlas.stream
    with ThreadPoolExecutor(6) as workers:
        r = ConcurrentAtlas(448)
        try:
            for idx, (t, planes, inputs, saved) in enumerate(snapshots(source)):
                args = r, workers, planes, inputs, t
                if idx == 0:
                    serial(*args)
                    concurrent(*args)
                row = dict(t=t, serial=[], overlap=[], detections=sum(len(v['detections']) for v in saved))
                for rep in range(2):
                    if (idx+rep) % 2:
                        b = concurrent(*args)
                        a = serial(*args)
                    else:
                        a = serial(*args)
                        b = concurrent(*args)
                    row['serial'].append(sum(a[-2:])*1000.)
                    row['overlap'].append(sum(b[-2:])*1000.)
                    assert len(a[3]) == len(b[3]) == len(saved) == 128
                    for j, field in enumerate(('optical_sha256', 'depth_sha256', 'mask_sha256')):
                        assert a[j].dtype == b[j].dtype and a[j].shape == b[j].shape
                        for i, ref in enumerate(saved):
                            assert np.array_equal(a[j][i], b[j][i]), (t, rep, i, field)
                            if rep == 0:
                                assert fly.sha(a[j][i]) == ref[field], ('AirQ2', t, i, field)
                    for i, ref in enumerate(saved):
                        assert a[3][i] == b[3][i], (t, rep, i, 'ordered observations')
                        assert a[3][i]['detections'] == ref['detections'], ('AirQ2', t, i, 'detections')
                    del a, b
                rows.append(row)
                print(row, flush=True)
        finally:
            r.close()
    assert len(rows) == 12
    stats = {key: np.percentile([v for row in rows for v in row[key]], [50, 95]).tolist()
             for key in ('serial', 'overlap')}
    fly.save(root/'bench.json', dict(version=version, source=source.name, side=448, rows=rows,
             engine=r.info, stats=stats, units='median and p95 ms, render through ordered detection',
             pairs=2*len(rows), cameras_per_pair=128, archived_frames=len(rows)*128,
             checked=['RGB', 'uint16 depth', 'instance mask', 'ordered detections'],
             scope='fixed exposures only, no flight, controller or model requests'))
    print('verified', stats, flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('--scalar',action='store_true')
    p.add_argument('--keep-outside',action='store_true')
    p.add_argument('--bench', action='store_true')
    p.add_argument('--duration', type=float, default=20.)
    p.add_argument('--seed', type=int, default=190581)
    p.add_argument('--side', type=int, default=320)
    p.add_argument('--qwen', action='store_true')
    p.add_argument('--spacing', action='store_true')
    p.add_argument('--paced', action='store_true')
    p.add_argument('--ttl', type=float, default=6.)
    p.add_argument('--interval', type=float, default=12.)
    p.add_argument('--archive', choices=['key', 'full', 'none'], default='key')
    args = p.parse_args()
    root = OUT/args.name
    files = [HERE/name for name in ('concurrent_fly.py', 'fly.py', 'atlas_v2.py', 'rt_render.py', 'volume.py', 'peak_check.py')]
    files += [LEGACY/'sight.py', LEGACY/'aircamera.py']
    version = dict(argv=sys.argv, runtime=VERSION, renderer='ConcurrentAtlas', timing=TIMING,
                   sha256={path.name: fly.sha(path.read_bytes()) for path in files})
    fly.save(root/'driver.json', version)
    if args.bench:
        bench(root, version)
    else:
        fly.config = config
        fly.Atlas = ConcurrentAtlas
        fly.observe = ConcurrentAtlas.stream
        asyncio.run(fly.fly(args))
        fly.save(root/'rejected.json',sorted(rejected,key=lambda z:(z['t'],z['frame'])))
        print('bounds rejected',len(rejected),flush=True)


if __name__ == '__main__':
    main()
