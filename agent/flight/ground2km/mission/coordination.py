"""Flight and communication. Only visual reports enter the shared contact list."""
from collections import Counter
import math

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

from vision import REQUESTED


def horiz(a, b):
    return math.hypot(a[0] - b[0], a[2] - b[2])


def clean(a):
    return [round(float(v), 4) for v in a]


class Track:
    """Localisation, velocity and confidence from time-stamped image reports."""

    def __init__(self, index, t, observation):
        self.index = index
        self.kind = observation["kind"]
        self.last = self.start = t
        self.pos = np.array(observation["pos"])
        self.v = np.zeros(3)
        self.votes = Counter()
        self.hits = 0
        self.owner = None
        self.seen = {}
        self.key = observation["key"]
        self.proof = None

    def next(self, t):
        return self.pos + self.v * min(t - self.last, 3.0)

    def observe(self, t, rows):
        ordered = sorted(rows, key=lambda r: r[1]["confidence"], reverse=True)
        self.seen = dict(ordered)
        self.proof = ordered[0]
        position = np.mean([o["pos"] for i, o in rows], axis=0)
        if t > self.last:
            speed = (position - self.pos) / (t - self.last)
            speed[1] = 0
            self.v = 0.55 * speed + 0.45 * self.v
        self.pos = position
        self.hits += 1
        self.last = t
        # Only one vote per contact per exposure, even at a camera overlap.
        i, o = self.proof
        self.votes[o["key"]] += max(0.08, o["confidence"])
        self.key = self.votes.most_common(1)[0][0]
        for _, entry in rows:
            entry["track"] = self.index

    @property
    def confidence(self):
        return self.votes[self.key] / sum(self.votes.values())

    def payload(self):
        return dict(
            track=self.index,
            kind=self.kind,
            key=self.key,
            pos=clean(self.pos),
            velocity=clean(self.v),
            first=self.start,
            last=self.last,
            hits=self.hits,
            owner=self.owner,
            support=round(self.confidence, 3),
        )


class Contacts:
    def __init__(self, moving):
        self.tracks = {}
        self.moving = moving

    def update(self, t, frames):
        batches = {}
        for kind in ("person", "vehicle"):
            current = [
                v
                for v in self.tracks.values()
                if v.kind == kind
                and (not self.moving or t - v.last <= (3.0 if v.owner is not None else 1.6))
            ]
            for v in current:
                v.seen.clear()
            positions = [v.next(t) if self.moving else v.pos for v in current]
            tree = cKDTree(np.array(positions)[:, [0, 2]]) if positions else None
            reports = [(f["i"], o) for f in frames for o in f["observations"] if o["kind"] == kind]
            radius = 1.05 if kind == "person" else 2.8
            gates = (
                tree.query_ball_point(
                    [[o["pos"][0], o["pos"][2]] for _, o in reports],
                    r=radius * (3.5 if self.moving else 1),
                )
                if tree and reports
                else [[]] * len(reports)
            )
            edges = []
            for j, (_, o) in enumerate(reports):
                for k in gates[j]:
                    tr = current[k]
                    distance = horiz(positions[k], o["pos"])
                    allowance = radius
                    if self.moving:
                        allowance += (
                            min(t - tr.last, 1.0)
                            * (2.1 if kind == "person" else 9.0)
                            * (1.0 if tr.hits < 3 else 0.56)
                        )
                    if distance < allowance:
                        penalty = 0 if o["key"] == tr.key else 0.4 * radius
                        edges.append((distance + penalty, j, k))
            used, assigned = set(), set()
            for _, j, k in sorted(edges):
                i, o = reports[j]
                if j in assigned or (k, i) in used:
                    continue
                used.add((k, i))
                assigned.add(j)
                batches.setdefault(current[k], []).append((i, o))
            # Group coincident reports from different cameras only.
            pending = {}
            for j, (i, o) in enumerate(reports):
                if j in assigned:
                    continue
                x, z = o["pos"][0::2]
                a, b = math.floor(x / radius), math.floor(z / radius)
                options = [
                    tr
                    for da in (-1, 0, 1)
                    for db in (-1, 0, 1)
                    for tr in pending.get((a + da, b + db), [])
                    if horiz(tr.pos, o["pos"]) < radius and all(q != i for q, _ in batches[tr])
                ]
                if options:
                    tr = min(options, key=lambda v: horiz(v.pos, o["pos"]))
                else:
                    tr = Track(len(self.tracks) + 1, t, o)
                    self.tracks[tr.index] = tr
                    pending.setdefault((a, b), []).append(tr)
                batches.setdefault(tr, []).append((i, o))
        for tr, rows in batches.items():
            tr.observe(t, rows)
        return list(batches)


def offers(planes, updated, t, initial=False):
    """A minimum distance matching offers exclusive contacts. Pilots can decline."""
    ready = [p for p in planes if not p.target]
    candidates = [
        q
        for q in updated
        if q.key in REQUESTED and q.owner is None and q.confidence >= 0.55 and (q.hits >= 2 or initial)
    ]
    guarded = [p.target for p in planes if p.target]
    pending = []
    for q in sorted(candidates, key=lambda q: (q.hits, q.confidence), reverse=True):
        # A broken trajectory can reappear under a fresh contact ID. Keep an
        # exclusive geometric reservation around each currently owned contact.
        radius = 1.15 if q.kind == "person" else 3.5
        if any(q.kind == old.kind and horiz(q.pos, old.next(t)) < radius for old in guarded):
            continue
        pending.append(q)
        guarded.append(q)
    if not ready or not pending:
        return {}

    def cost(p, q):
        pref = p.policy
        distance = horiz(p.pos, q.pos)
        return (
            distance
            - (30 if p.i in q.seen else 0.0)
            + (35 if pref in ("person", "vehicle") and q.kind != pref else 0.0)
        )

    a = np.array([[cost(p, q) for q in pending] for p in ready])
    rows, cols = linear_sum_assignment(a)
    return {ready[i].i: pending[j] for i, j in zip(rows, cols) if a[i, j] < 570}


class Pilot:
    def __init__(self, i, moving, survey):
        self.i = i
        self.moving = moving
        nx = 16 if moving else 8
        self.home = np.array([-500 + (i % nx + 0.5) * 2000 / nx, 0.0, -700 + (i // nx + 0.5) * 250.0])
        dx = 28 if moving else 55
        dz = 58
        self.route = [self.home + [x, 0.0, z] for x, z in ((-dx, -dz), (dx, -dz), (dx, dz), (-dx, dz))]
        self.survey = survey
        self.cruise = 137 if moving else 145
        self.pos = self.home.copy()
        # Start near the sector centre in open air with a clear vertical corridor.
        self.pos = min(
            (self.home + [x, 0.0, z] for x in range(-30, 31, 10) for z in range(-30, 31, 10)),
            key=lambda q: horiz(q, self.home) + max(0, survey.top(q[0], q[2], 3) - self.cruise + 7),
        )
        self.pos[1] = max(self.cruise, survey.top(self.pos[0], self.pos[2], 3) + 8)
        self.target = None
        self.index = 0
        self.step = 1
        self.skill = "search"
        self.policy = "nearest"
        self.calls = []
        self.active_decision = None
        self.received_at = None
        self.acquired_at = None
        self.blocked = 0
        self.zoom = 83.0
        self.tilt = np.zeros(2)
        self.camera_time = None

    def plan(self, decision, t):
        self.active_decision = decision["ref"]
        self.calls.append(decision["ref"])
        self.policy = decision["policy"]
        self.step = 1 if decision["turn"] == "cw" else -1
        if self.skill == "search":
            self.index = int(decision["corner"])
        self.received_at = t

    def accept(self, target, t):
        assert self.target is None and target.owner is None
        target.owner = self.i
        self.target = target
        self.skill = "approach"
        self.acquired_at = t
        self.closest = horiz(self.pos, target.pos)
        self.progress = t
        self.climb = None

    def release(self):
        self.target.owner = None
        self.target = None
        self.skill = "search"
        self.acquired_at = None

    def camera(self, t):
        aim = self.pos - [0, 100.0, 0]
        fov = 83 if self.moving else 82
        if self.target:
            aim = self.target.next(t)
            height = max(8.0, self.pos[1] - aim[1])
            offset = aim - self.pos
            offset[1] = -height
            offset[0::2] *= min(1.0, 0.565 * height / max(0.1, horiz(self.pos, aim)))
            aim = self.pos + offset
            if self.skill == "follow":
                fov = 36 if self.target.kind == "vehicle" else 17
            elif self.skill == "approach" and horiz(self.pos, aim) < 14:
                fov = 58
        if self.moving:
            elapsed = 0.0 if self.camera_time is None else t - self.camera_time
            self.camera_time = t
            self.zoom += min(32 * elapsed, max(-32 * elapsed, fov - self.zoom))
            fov = round(self.zoom, 2)
            desired = (aim - self.pos)[0::2] / max(0.5, self.pos[1] - aim[1])
            change = desired - self.tilt
            self.tilt += change * min(1.0, elapsed * 0.75 / max(1e-8, np.linalg.norm(change)))
            aim = self.pos + [self.tilt[0] * 100.0, -100.0, self.tilt[1] * 100.0]
        return dict(
            i=self.i,
            pos=clean(self.pos),
            aim=clean(aim),
            fov=fov,
            skill=self.skill,
            track=self.target.index if self.target else None,
            focus=clean(self.target.next(t)) if self.target else None,
            decision=self.active_decision,
            box=None,
        )

    def waypoint(self, t):
        if self.target:
            q = self.target
            point = q.next(t + 0.75)
            # Offset along the observed motion so an oblique view retains body
            # detail while the aircraft stays above the same traversable corridor.
            gap = horiz(point, self.pos)
            if gap < self.closest - 3 or gap < 16.0:
                self.progress = t
                self.closest = gap
            if t - self.progress > 2.4 and gap > 18.0 and self.climb is None:
                # A blind street corner or a tower can trap a straight-line
                # controller. Climb over the surveyed obstruction before retry.
                self.climb = max(self.pos[1] + 9.0, self.survey.top(self.pos[0], self.pos[2], 14) + 7.0)
                self.climb = min(self.climb, 249.0)
            if self.climb is not None:
                if self.pos[1] < self.climb - 0.3:
                    return np.array([self.pos[0], self.climb, self.pos[2]])
                self.climb = None
                self.progress = t
                self.closest = gap
            speed = math.hypot(q.v[0], q.v[2])
            if gap < 35 and speed > 0.45 and t - q.last < 0.8:
                behind = point - (8.0 / speed) * q.v
                if self.survey.top(behind[0], behind[2], 2) < point[1] + 21.0:
                    point = behind
            point[1] += min(
                self.cruise, 27.0 + max(0.0, gap - 11.0) * 0.8 + min(50.0, (t - q.last) * 22)
            )
            return point
        point = self.route[self.index].copy()
        if horiz(self.pos, point) < 6.0 or self.blocked > 6:
            self.index = (self.index + self.step) % 4
            point = self.route[self.index].copy()
            self.blocked = 0
        point[1] = self.cruise
        return point

    def advance(self, t, dt, neighbours):
        goal = self.waypoint(t)
        delta = goal - self.pos
        length = math.hypot(delta[0], delta[2])
        step = min(length, dt * (17 if self.target else 10))
        ux, uz = delta[0] / max(0.01, length), delta[2] / max(0.01, length)
        best = None
        for angle in (0, 32, -32, 65, -65, 95, -95, 180):
            cs, sn = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            vx, vz = cs * ux - sn * uz, sn * ux + cs * uz
            x, z = self.pos[0] + step * vx, self.pos[2] + step * vz
            if not (-497 <= x <= 1497 and -697 <= z <= 1297):
                continue
            # Conservative clearance for the whole segment, including descent.
            ceiling = (
                self.survey.top(
                    (x + self.pos[0]) * 0.5,
                    (z + self.pos[2]) * 0.5,
                    max(abs(x - self.pos[0]), abs(z - self.pos[2])) * 0.5 + 1.6,
                )
                + 4.0
            )
            if ceiling > self.pos[1]:
                continue
            y = max(ceiling, self.pos[1] + min(6.0 * dt, max(-6.0 * dt, goal[1] - self.pos[1])))
            end = np.array([x, y, z])
            if len(neighbours):
                # Reject any segment that approaches another swept path.
                start = neighbours[:, 0, :] - self.pos
                rel = neighbours[:, 1, :] - end - start
                p = np.clip(-np.sum(start * rel, 1) / np.maximum(1e-8, np.sum(rel**2, 1)), 0.0, 1.0)
                if np.min(np.sum((start + p[:, None] * rel) ** 2, 1)) < 4.5**2:
                    continue
            score = horiz(end, goal) + abs(y - goal[1]) * 0.48 + 0.015 * abs(angle)
            if not best or score < best[0]:
                best = (score, end)
            if angle == 0 and ceiling <= y and y <= goal[1] + 0.25:
                break
        if not best:
            self.blocked += 1
            return self.pos
        self.blocked = self.blocked + 1 if horiz(best[1], goal) >= length - 0.03 else 0
        return best[1]


def move(planes, t, dt):
    points = np.stack([p.pos for p in planes])
    paths = np.stack((points, points), axis=1)
    for i, p in enumerate(planes):
        near = np.sum((points - p.pos) ** 2, axis=1) < (5 + 2 * dt * 19) ** 2
        near[i] = False
        paths[i, 1] = p.advance(t, dt, paths[near])
    for p, point in zip(planes, paths[:, 1]):
        p.pos = point.copy()
