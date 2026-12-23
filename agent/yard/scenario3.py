"""Versioned planar benchmark. Geometry and task ownership are authoritative here.

Only Sim.observe() output or a legal projection of it belongs in a pilot input.
world_snapshot() is an evaluator-only, detached replay record.
"""
from copy import deepcopy
from math import cos, sin, tau, dist
import random

from .aero import Sim, policy
from .aero.arena import _advance, _movement
from .aero.catalog import DT, HORIZON, SENSE
from .aero.rewards import evaluate

STANDOFF = 1.5
ALIASES = {"left": "S0", "right": "S4"}


def _layout(s):
    """Public geometry and RNG streams do not depend on the hidden target."""
    rng = random.Random(f"planar3/geometry/{s.seed}/{s.task}")
    anchor = s.center

    def ray(src, direction, range_m):
        return [src[0] + range_m * cos(direction), src[1] + range_m * sin(direction)]

    def shuffled(indices):
        poses = [s.pos[i] for i in indices]
        rng.shuffle(poses)
        for k, i in enumerate(indices):
            s.pos[i] = poses[k]

    s.variant = "rotated"
    if s.task in ("coverage", "pursuit_evasion"):
        shuffled(range(3))
    if s.task == "pursuit_evasion" and rng.random() < 0.5:
        # A third pursuer occasionally starts outside direct visibility. A report
        # is possible because at least one other pursuer is within radio range.
        for _ in range(80):
            j = rng.randrange(3)
            candidate = ray(s.pos[3], rng.random() * tau, rng.uniform(46.0, 52.0))
            gaps = [dist(candidate, s.pos[i]) for i in range(3) if i != j]
            if 12.0 < min(gaps) < 54.0:
                s.pos[j] = candidate
                s.variant = "one_remote"
                break
    if s.task == "world_communication" and rng.random() < 0.5:
        # A forager may start beside rather than inside its own forest.
        j = rng.choice([3, 4])
        f = s.object("H" + str(j - 3))
        s.pos[j] = ray(f["pos"], 0.0 if j == 4 else tau / 2, rng.uniform(10.0, 14.0))
        s.variant = "one_outside"
    if s.task == "collection_delivery":
        shuffled((0, 1))
        if rng.randrange(2):
            for o in s.objects:
                o["color"] = "red" if o["color"] == "blue" else "blue"
            s.variant = "colors_swapped"
    if s.task == "guided_navigation":
        s.pos[0] = ray(s.pos[1], tau * 0.5 + rng.uniform(-0.25, 0.25), rng.uniform(11.0, 44.0))
    if s.task == "goal_concealment":
        shuffled((0, 1))
    # Guard against near-coincident initial glyphs. Forest *areas* may host agents.
    # Do not move public landmarks to repair a body conflict.
    canonical = [q for q in s.objects if not (s.task == "line_formation" and q["id"] in ALIASES)]
    locked = [o["pos"] for o in canonical]
    for i, p in enumerate(s.pos):
        for trial in range(150):
            if all(dist(s.pos[i], q) >= 3.25 for q in locked):
                break
            s.pos[i] = ray(p, rng.random() * tau, rng.uniform(3.5, 5.0))
        else:
            raise ValueError("no distinct initial body position")
        locked.append(s.pos[i])
    angle = rng.uniform(0.0, tau)

    def turn(p):
        a, b = [x - y for x, y in zip(p, anchor)]
        return [a * cos(angle) - b * sin(angle), a * sin(angle) + b * cos(angle)]

    geom = [(turn(q["pos"]), q.get("radius", 0.0)) for q in s.objects] + [
        (turn(x), 0.0) for x in s.pos
    ]
    offset = []
    for axis in (0, 1):
        low = max(-61.0 + r - p[axis] for p, r in geom)
        high = min(61.0 - r - p[axis] for p, r in geom)
        if low > high:
            raise ValueError("arena does not fit")
        offset.append(rng.uniform(max(low, -16.0), min(high, 16.0)))

    def move(point):
        return [x + b for x, b in zip(turn(point), offset)]

    s.pos = [move(q) for q in s.pos]
    for o in s.objects:
        o["pos"] = move(o["pos"])
    s.center = offset
    if s.task == "guided_navigation" and dist(*s.pos) > 55.0:
        raise ValueError("initial guide out of range")


def _visible_objects(s, rows):
    return [x for x in rows if not (s.task == "line_formation" and x["id"] in ALIASES)]


def _goal(obs, action):
    """Bound local rendezvous motion without consulting another actor's choice."""
    skill = action["skill"]
    p = obs["own"]["pos"]
    if skill == "follow_peer":
        key = action["params"]["target_id"]
        # A one-round-old report can be refined by a new direct sighting of
        # exactly the same object. Otherwise follow the unmodified report.
        seen = next((x for x in obs["visible"] if x["i"] == key), None)
        if seen is not None:
            return seen["pos"][:]
    dest = _movement(obs, action)
    if skill in ("meet_collector", "deliver_treasure"):
        gap = dist(p, dest)
        if gap <= 3.0:
            return p[:]
        # Maximum joint closing distance leaves 1.5 m when both cooperate.
        # A stationary peer is also reached within the 3 m interaction band.
        fraction = (gap - STANDOFF) / (2.0 * gap)
        return [a + fraction * (b - a) for a, b in zip(p, dest)]
    if skill == "evade_peer" and dist(p, dest) < 1.0e-9:
        # Deterministic fallback at exact coincidence, using own body only.
        if dist(p, (0.0, 0.0)) > 5.0:
            return [0.0, 0.0]
        phi = obs["i"] * 2.399963
        return [p[0] + 8.0 * cos(phi), p[1] + 8.0 * sin(phi)]
    return dest


class Scenario(Sim):
    """Same task and option dictionaries as Sim. Adds manifests and static pads."""

    def reset(self, seed=None):
        super().reset(seed)
        self.receipts = {}
        self.last_events = []
        _layout(self)
        return self

    def manifest(self, i):
        return [
            dict(id=key, color=self.object(key)["color"])
            for key in self.delivered
            if self.receipts[key]["deposit"] == i
        ]

    def observe(self, i):
        o = super().observe(i)
        o["objects"] = _visible_objects(self, o["objects"])
        if self.task == "collection_delivery":
            # Empty pads persist but cannot be used as collect_treasure targets.
            o["pads"] = [
                deepcopy(x)
                for x in self.objects
                if x["kind"] == "treasure" and dist(self.pos[i], x["pos"]) <= SENSE
            ]
        if self.roles[i].endswith("_deposit"):
            o["own"]["manifest"] = self.manifest(i)
        for v in o["visible"]:
            if v["role"].endswith("_deposit"):
                v["manifest"] = self.manifest(v["i"])
        return o

    def step(self, choices):
        if self.done:
            raise RuntimeError("episode has ended")
        if not isinstance(choices, dict):
            raise TypeError("expected body to label mapping")
        if any(type(i) is not int or i not in self.controlled for i in choices):
            raise ValueError("unassigned body")
        obs = [self.observe(i) for i in range(self.n)]
        decisions = []
        for i, o in enumerate(obs):
            fixed = i not in self.controlled
            letter = policy(o) if fixed else choices.get(i)
            item = next(
                (x for x in o["options"] if type(letter) is str and x["label"] == letter), None
            )
            valid = item is not None
            if not valid:
                item = o["options"][0]
            a = dict(
                i=i,
                role=o["role"],
                fixed=fixed,
                valid=valid,
                reason=None if valid else "missing" if i not in choices else "invalid",
                submitted=letter if type(letter) is str else None,
                **item,
            )
            a["destination"] = _goal(o, a)
            decisions.append(a)
            self.stats["invalid"] += int(not valid)
            self.stats["holds"] += int(a["skill"] == "hold_position")
            self.stats["skill:" + a["skill"]] += 1
        wire = self._wire(obs, decisions)
        before = self.pos
        self.pos = [
            _advance(before[i], a["destination"], self.speed[i]) for i, a in enumerate(decisions)
        ]
        self.vel = [[(x - y) / DT for x, y in zip(new, old)] for new, old in zip(self.pos, before)]
        for i, a in enumerate(decisions):
            a.update(velocity=self.vel[i], applied_to=i)
        events = self._events(decisions)
        self.last_events = deepcopy(events)
        for e in events:
            if e["kind"] == "delivery":
                if e["id"] in self.receipts:
                    raise AssertionError("duplicate delivery")
                self.receipts[e["id"]] = dict(
                    deposit=e["to"],
                    delivered_by=e["i"],
                    delivered_at=(self.round + 1) * DT,
                    delivery_pos=self.pos[e["to"]][:],
                )
        self.inbox = [[] for _ in self.roles]
        for m in wire:
            j = m["to"]
            self.inbox[j].append(m)
            self.stats["wire:" + m["kind"]] += 1
            if m["kind"] == "goal":
                self.signals[j] = m["data"]["target_id"]
            elif m["kind"] == "token":
                self.signals[j] = m["data"]["symbol"]
        self.round += 1
        rewards, diag, hit = evaluate(self)
        if self.task == "line_formation":
            hit = all(x < 3.0 for x in diag["owner_gaps"])
        self.totals = [u + v for u, v in zip(self.totals, rewards)]
        self.diagnostics = diag
        for k in ("contacts", "food_contacts", "forest_occupants"):
            if k in diag:
                self.stats[k] += diag[k]
        self.streak = self.streak + 1 if hit else 0
        if self.task == "private_communication":
            if self.round == 3:
                self.done = True
                self.ended = "protocol"
                self.success = bool(hit)
        else:
            reached = (
                self.streak >= 3
                if self.task
                in ("coverage", "guided_navigation", "circular_formation", "line_formation")
                else hit is True
            )
            if reached or self.round >= HORIZON:
                self.done = True
                self.ended = "satisfied" if reached else "horizon"
                self.success = bool(reached) if hit is not None else None
        return deepcopy(
            dict(
                round=self.round,
                time=self.round * DT,
                positions=self.pos,
                decisions=decisions,
                messages=wire,
                events=events,
                rewards=rewards,
                diagnostics=diag,
                streak=self.streak,
                done=self.done,
                success=self.success,
                ended=self.ended,
            )
        )


def world_snapshot(sim):
    """Detached judge-only snapshot, never an observation or model input."""
    items = []
    for obj in sim.objects:
        if obj["kind"] != "treasure":
            continue
        key = obj["id"]
        origin = obj["pos"]
        carrier = sim.cargo.index(key) if key in sim.cargo else None
        receipt = sim.receipts.get(key, {})
        dest = receipt.get("deposit")
        state = (
            "available"
            if key in sim.available
            else "carried"
            if carrier is not None
            else "delivered"
        )
        if int(key in sim.available) + int(carrier is not None) + int(dest is not None) != 1:
            raise AssertionError("ambiguous item owner")
        point = (
            sim.pos[carrier]
            if carrier is not None
            else sim.pos[dest]
            if dest is not None
            else origin
        )
        items.append(
            dict(
                id=key,
                color=obj["color"],
                pos=point,
                origin=origin,
                state=state,
                carrier=carrier,
                deposit=dest,
                delivered_by=receipt.get("delivered_by"),
                delivered_at=receipt.get("delivered_at"),
                delivery_pos=receipt.get("delivery_pos"),
            )
        )
    agents = [
        dict(
            i=i,
            role=name,
            pos=sim.pos[i],
            vel=sim.vel[i],
            cargo=sim._cargo(i),
            manifest=sim.manifest(i),
        )
        for i, name in enumerate(sim.roles)
    ]
    objects = [
        o
        for o in _visible_objects(sim, sim.objects)
        if o["kind"] != "treasure" or o["id"] in sim.available
    ]
    slots = [
        dict(id=o["id"], owner=int(o["id"][1:]), pos=o["pos"])
        for o in objects
        if o["kind"] == "slot"
    ]
    return deepcopy(
        dict(
            schema=3,
            task=sim.task,
            seed=sim.seed,
            variant=sim.variant,
            round=sim.round,
            time=sim.round * DT,
            roles=list(sim.roles),
            controlled=list(sim.controlled),
            positions=sim.pos,
            velocities=sim.vel,
            agents=agents,
            objects=objects,
            items=items,
            slots=slots,
            aliases=ALIASES if sim.task == "line_formation" else {},
            goal=sim.goal,
            center=sim.center,
            available=sorted(sim.available),
            cargo=sim.cargo,
            delivered=sim.delivered,
            last_events=sim.last_events,
            done=sim.done,
            success=sim.success,
            ended=sim.ended,
            streak=sim.streak,
            returns=sim.totals,
            episode_return=sim.report()["episode_return"],
        )
    )


def verify_v3_observation(sim, i, o):
    """Optional audit of a raw local observation, including endpoint aliases."""
    from .sky.rules_check import verify_observation, require

    z = deepcopy(o)
    if sim.task == "collection_delivery":
        pads = [
            dict(id=x["id"], color=x["color"], pos=x["pos"], kind="treasure")
            for x in sim.objects
            if x["kind"] == "treasure" and dist(sim.pos[i], x["pos"]) <= 45.0
        ]
        require(z.pop("pads", None) == pads, "origin pads")
    else:
        require("pads" not in z, "unexpected pads")
    if sim.roles[i].endswith("_deposit"):
        require(z["own"].pop("manifest", None) == sim.manifest(i), "own manifest")
    else:
        require("manifest" not in z["own"], "unexpected own manifest")
    require(
        set(z)
        == {
            "i",
            "task",
            "role",
            "round",
            "time",
            "objective",
            "own",
            "private",
            "visible",
            "objects",
            "messages",
            "options",
        },
        "unexpected local fields",
    )
    own = {"pos", "vel", "cargo", "speed_limit", "sense", "radio"}
    if sim.signals[i] is not None:
        key = "signal" if sim.roles[i] == "listener" else "token"
        own.add(key)
        require(z["own"].get(key) == sim.signals[i], "received signal")
    require(set(z["own"]) == own, "unexpected own fields")
    require(
        z["own"]["speed_limit"] == sim.speed[i] and z["own"]["cargo"] == sim._cargo(i),
        "own speed or cargo",
    )
    for v in z["visible"]:
        require(
            v["vel"] == sim.vel[v["i"]] and v["cargo"] == sim._cargo(v["i"]),
            "peer velocity or cargo",
        )
        if v["role"].endswith("_deposit"):
            require(v.pop("manifest", None) == sim.manifest(v["i"]), "visible manifest")
    if sim.task == "line_formation":
        by_id = {x["id"]: x for x in z["objects"]}
        for name, key in ALIASES.items():
            require(name not in by_id and key in by_id, "duplicate or missing endpoint")
            z["objects"].append(dict(id=name, kind="endpoint", pos=by_id[key]["pos"]))
    return verify_observation(sim, i, z)


def verify_v3_state(sim, step):
    """Call after every step. No writes to sim, and no model or graphics import."""
    from .sky.rules_check import verify_state, require

    require(set(sim.delivered) == set(sim.receipts), "receipt ids")
    for v in sim.receipts:
        r = sim.receipts[v]
        require(sim.roles[r["deposit"]] == sim.object(v)["color"] + "_deposit", "receipt color")
        require(
            r["delivered_by"] in (0, 1) and 0.0 < r["delivered_at"] <= sim.round * DT,
            "receipt stamp",
        )
    require(sim.last_events == step["events"], "event snapshot")
    return verify_state(sim, step, literal_line=True)
