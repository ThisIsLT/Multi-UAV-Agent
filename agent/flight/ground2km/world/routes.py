"""Derive constant-speed street and sidewalk routes from surveyed public layers."""
from paths import CACHE, PPM
from scipy.ndimage import gaussian_filter1d
import numpy as np, cv2

STEP = 0.35


def lengths(q):
    return np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]


def regular(q, step=STEP):
    l = lengths(q)
    s = np.arange(0, l[-1], step)
    return np.column_stack([np.interp(s, l, r) for r in q.T])


def runs(mask):
    if mask.all():
        yield np.arange(len(mask))
        return
    k = int(np.argmax(~mask))
    boundaries = np.where(np.diff(np.r_[False, np.roll(mask, -k), False]))[0]
    for a, b in boundaries.reshape(-1, 2):
        if b - a > 10:
            yield np.arange(a + k, b + k) % len(mask)


def candidates(mode):
    vehicle = mode == "road"
    mask = cv2.imread(str(CACHE / (mode + ".png")), 0)
    mask[:32, :] = mask[-32:, :] = mask[:, :32] = mask[:, -32:] = 0
    distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5) / PPM

    def index(q, a=PPM):
        return (q[:, 1] * a).astype("i4"), (q[:, 0] * a).astype("i4")

    layers = [3.3, 2.4, 4.6, 6.5] if vehicle else [1.25, 1.75, 0.95]
    min_len = 82 if vehicle else 42
    for margin in layers:
        segments = []
        curves, _ = cv2.findContours(
            (distance > margin).astype("uint8"), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE
        )
        for ring in curves:
            if len(ring) < min_len * PPM / 1.415:
                continue
            q = regular((np.vstack((ring[:, 0], ring[0, 0])) + 0.5) / PPM)
            q = gaussian_filter1d(q, (6.5 if vehicle else 1.95) / STEP, mode="wrap", axis=0)
            if lengths(q)[-1] < min_len:
                continue
            q = regular(np.vstack((q, q[0])))
            d = np.roll(q, -1, axis=0) - np.roll(q, 1, axis=0)
            d /= np.linalg.norm(d, axis=1, keepdims=True).clip(0.01)
            turn = np.linalg.norm(np.roll(d, -1, axis=0) - np.roll(d, 1, axis=0), axis=1) / (
                2 * STEP
            )
            valid = turn < (0.108 if vehicle else 0.63)
            radius = 1.91 if vehicle else 0.91
            for at in np.arange(-5.5, 5.7, 0.5) if vehicle else [0]:
                v = q + d * at
                valid &= distance[index(v)] > radius
            for idx in runs(valid):
                if len(idx) * STEP < min_len:
                    continue
                seg = q[idx]
                # Left-hand traffic, with the kerb on the driver's left.
                curb = d[idx][:, [1, 0]] * [1, -1]
                if vehicle and np.median(distance[index(seg + curb)]) < np.median(
                    distance[index(seg - curb)]
                ):
                    seg = seg[::-1]
                segments.append(seg.astype("f4"))
        lengths_m = np.array([len(s) * STEP for s in segments])
        print(mode, margin, len(segments), int(lengths_m.sum()), int(lengths_m.max(initial=0)))
        yield from segments


if __name__ == "__main__":
    for m in ("road", "walk"):
        lines = list(candidates(m))
        np.savez(CACHE / ("segments_" + m + ".npz"), *lines)
