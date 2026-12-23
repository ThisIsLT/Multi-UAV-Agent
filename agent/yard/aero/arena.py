"""Fixed-altitude local multi-agent benchmark. Only observe(i) is a pilot input."""
from collections import Counter
from copy import deepcopy
from math import cos, sin, tau, dist, hypot
import random
from .catalog import TASKS, ROLES, FIXED, STILL, OBJECTIVE, DT, SENSE, RADIO, HORIZON, SKILLS
from .rewards import evaluate
from .local import policy


def _option(skill, target=None, symbol=None):
    assert skill in SKILLS
    params = {}
    if target is not None:
        params["target_id"] = target
    if symbol is not None:
        params["symbol"] = symbol
    return dict(skill=skill, params=params)


def _options(o):
    role = o["role"]
    private = o["private"]
    objs = o["objects"]
    near = o["visible"]
    a = [_option("hold_position")]

    def add(skill, x=None):
        a.append(_option(skill, x))

    def objects(skill, kind, exclude=None):
        for q in objs:
            if q["kind"] == kind and q["id"] != exclude:
                add(skill, q["id"])

    if role == "searcher":
        objects("cover_landmark", "landmark")
    elif role in ("pursuer", "leader"):
        for v in near:
            if v["role"] in ("forager", "evader"):
                add("pursue_target", v["i"])
                if role == "leader":
                    add("signal_target", v["i"])
        if role == "pursuer":
            for key in sorted(
                set(m["data"]["target_id"] for m in o["messages"] if m["kind"] == "target")
            ):
                add("follow_peer", key)
    elif role in ("evader", "forager"):
        for v in near:
            if v["role"] in ("pursuer", "leader"):
                add("evade_peer", v["i"])
        if role == "forager":
            objects("seek_food", "food")
            objects("seek_cover", "forest")
    elif role == "speaker":
        add("signal_goal", private["goal"])
    elif role == "listener":
        if "signal" in o["own"]:
            add("follow_signal", o["own"]["signal"])
    elif role == "sender":
        a.append(_option("encode_message", symbol=private["symbol"]))
    elif role == "receiver" and "token" in o["own"]:
        a.append(_option("decode_message", symbol=o["own"]["token"]))
    elif role == "observer":
        a.append(_option("guess_message", symbol=0))
    elif role in ("circle_member", "line_member"):
        add("take_formation_slot", private["slot"])
    elif role == "collector":
        if not o["own"]["cargo"]:
            objects("collect_treasure", "treasure")
        else:
            for v in near:
                if v["role"] == o["own"]["cargo"]["color"] + "_deposit":
                    add("deliver_treasure", v["i"])
    elif role.endswith("_deposit"):
        for v in near:
            if (
                v["role"] == "collector"
                and v["cargo"]
                and v["cargo"]["color"] + "_deposit" == role
            ):
                add("meet_collector", v["i"])
    elif role == "informed":
        add("approach_goal", private["goal"])
        objects("approach_decoy", "landmark", private["goal"])
    elif role == "adversary":
        objects("infer_goal", "landmark")
    if role not in STILL:
        add("explore_local")
        if max(map(abs, o["own"]["pos"])) > 50:
            add("return_in_bounds")
    return [dict(label=chr(j + 65), **v) for j, v in enumerate(a)]


def _movement(o, action):
    p = o["own"]["pos"]
    k = action["skill"]
    key = action["params"].get("target_id")
    if k in (
        "hold_position",
        "signal_goal",
        "signal_target",
        "encode_message",
        "decode_message",
        "guess_message",
    ):
        return p[:]
    if k == "return_in_bounds":
        return [0.0, 0.0]
    if k == "explore_local":
        t = (o["round"] // 4 + o["i"] * 2) * tau / 7
        return [20 * cos(t), 20 * sin(t)]
    if k == "follow_peer":
        return next(
            m["data"]["pos"][:]
            for m in o["messages"]
            if m["kind"] == "target" and m["data"]["target_id"] == key
        )
    if k in ("pursue_target", "evade_peer", "deliver_treasure", "meet_collector"):
        row = next(v for v in o["visible"] if v["i"] == key)
        q = row["pos"]
        if k == "evade_peer":
            return [x + 2 * (x - y) for x, y in zip(p, q)]
        return q[:]
    return next(v["pos"][:] for v in o["objects"] if v["id"] == key)


def _advance(pos, dest, speed):
    step = speed * DT
    gap = dist(pos, dest)
    fraction = min(1.0, step / max(gap, 1.0e-12))
    return [max(-70.0, min(70.0, x + fraction * (y - x))) for x, y in zip(pos, dest)]


class Sim:
    def __init__(self, task, seed=1, reports=True):
        if task not in TASKS:
            raise ValueError(task)
        self.task = task
        self.reports = reports
        self.roles = ROLES[task]
        self.n = len(self.roles)
        self.controlled = tuple(i for i, k in enumerate(self.roles) if k not in FIXED)
        self.reset(seed)

    def reset(self, seed=None):
        self.seed = seed if seed is not None else self.seed
        r = random.Random(self.seed)
        self.round = 0
        self.done = False
        self.success = None
        self.streak = 0
        self.ended = None
        self.totals = [0.0] * self.n
        self.stats = Counter()
        self.diagnostics = {}
        self.inbox = [[] for _ in self.roles]
        self.signals = [None] * self.n
        self.symbol = None
        self.key = None
        self.received = None
        self.constant = None
        self.cargo = [None] * self.n
        self.available = set()
        self.delivered = []
        self.objects = []
        self.goal = None
        self.seq = 0
        self.vel = [[0.0, 0.0] for _ in self.roles]
        self.speed = [0.0 if k in STILL else 8.5 if k == "evader" else 7.0 for k in self.roles]
        # Same distribution over the initial map for all arms, with independent geometry jitter.
        self.center = [r.uniform(-4, 4), r.uniform(-4, 4)]
        phase = r.uniform(-0.35, 0.35)

        def point(x, y, jitter=1.8):
            x += r.uniform(-jitter, jitter)
            y += r.uniform(-jitter, jitter)
            return [
                self.center[0] + cos(phase) * x - sin(phase) * y,
                self.center[1] + sin(phase) * x + cos(phase) * y,
            ]

        def obj(key, kind, p, **fields):
            self.objects.append(dict(id=key, kind=kind, pos=p, **fields))

        if self.task in ("coverage", "guided_navigation", "goal_concealment"):
            for j, (x, y) in enumerate([(-26, 18), (0, 33), (26, 18)]):
                obj("L" + str(j), "landmark", point(x, y))
            if self.task == "coverage":
                self.pos = [point(-13, -16), point(0, -22), point(13, -16)]
            elif self.task == "guided_navigation":
                self.pos = [point(-14, -21), point(0, -18)]
            else:
                self.pos = [point(-12, -15), point(12, -15), point(0, -29)]
            if self.task != "coverage":
                self.goal = "L" + str(r.randrange(3))
        elif self.task == "pursuit_evasion":
            self.pos = [point(-22, -11, 4), point(20, -15, 4), point(0, 24, 4), point(0, 0, 5)]
        elif self.task == "private_communication":
            self.pos = [point(-9, 0), point(9, 0), point(0, 8)]
            self.symbol = r.randrange(4)
            self.key = r.randrange(4)
        elif self.task in ("circular_formation", "line_formation"):
            circular = self.task == "circular_formation"
            for j in range(self.n):
                t = j * tau / self.n
                q = (
                    point(22 * cos(t), 22 * sin(t), 0.0)
                    if circular
                    else point((j - 2) * 14, 0.0, 0.0)
                )
                obj("S" + str(j), "slot", q)
            if circular:
                obj("center", "center", self.center[:])
            else:
                obj("left", "endpoint", self.objects[0]["pos"][:])
                obj("right", "endpoint", self.objects[4]["pos"][:])
            self.pos = [point((i - 2) * 9, -28, 3) for i in range(self.n)]
        elif self.task == "world_communication":
            self.pos = [
                point(0, -14),
                point(-24, -22),
                point(24, -22),
                point(-17, 17),
                point(17, 17),
            ]
            for j, s in enumerate((-1, 1)):
                obj("F" + str(j), "food", point(s * 27, 31))
                obj("H" + str(j), "forest", point(s * 17, 15), radius=9.0)
        elif self.task == "collection_delivery":
            self.pos = [point(-14, -14), point(14, -14), point(-14, 16), point(14, 16)]
            for j, (s, c) in enumerate(((-1, "red"), (1, "blue"), (-1, "blue"), (1, "red"))):
                key = "T" + str(j)
                self.available.add(key)
                obj(key, "treasure", point(s * (13 if j < 2 else 21), -4 if j < 2 else 6), color=c)
        return self

    def object(self, key):
        return next(o for o in self.objects if o["id"] == key)

    def cover(self, x):
        return {
            o["id"]
            for o in self.objects
            if o["kind"] == "forest" and dist(x, o["pos"]) <= o["radius"]
        }

    def compatible(self, cargo, j):
        return cargo is not None and self.object(cargo)["color"] + "_deposit" == self.roles[j]

    def _cargo(self, i):
        key = self.cargo[i]
        return None if key is None else dict(id=key, color=self.object(key)["color"])

    def observe(self, i):
        if type(i) is not int or not 0 <= i < self.n:
            raise IndexError(i)
        k = self.roles[i]
        p = self.pos[i]
        radius = 100.0 if k == "leader" else SENSE
        near = []
        items = []
        for j, q in enumerate(self.pos):
            if j == i or dist(p, q) > radius:
                continue
            if (
                self.task == "world_communication"
                and k != "leader"
                and self.cover(q) - self.cover(p)
            ):
                continue
            near.append(
                dict(i=j, role=self.roles[j], pos=q, vel=self.vel[j], cargo=self._cargo(j))
            )
        for obj in self.objects:
            if obj["kind"] == "treasure" and (
                obj["id"] not in self.available or dist(p, obj["pos"]) > radius
            ):
                continue
            items.append(obj)
        own = dict(
            pos=p,
            vel=self.vel[i],
            cargo=self._cargo(i),
            speed_limit=self.speed[i],
            sense=radius,
            radio=RADIO,
        )
        private = {}
        if k in ("speaker", "informed"):
            private["goal"] = self.goal
        if k in ("line_member", "circle_member"):
            private["slot"] = "S" + str(i)
        if k in ("sender", "receiver"):
            private["key"] = self.key
        if k == "sender":
            private["symbol"] = self.symbol
        if k == "listener" and self.signals[i] is not None:
            own["signal"] = self.signals[i]
        if k in ("receiver", "observer") and self.signals[i] is not None:
            own["token"] = self.signals[i]
        o = deepcopy(
            dict(
                i=i,
                task=self.task,
                role=k,
                round=self.round,
                time=self.round * DT,
                objective=OBJECTIVE[self.task],
                own=own,
                private=private,
                visible=near,
                objects=items,
                messages=self.inbox[i],
            )
        )
        o["options"] = _options(o) if not self.done else []
        return o

    def _wire(self, observations, actions):
        wire = []
        for i, (o, a) in enumerate(zip(observations, actions)):
            if not a["valid"]:
                continue
            k = a["skill"]
            key = a["params"].get("target_id")

            def emit(kind, data, recipients):
                for j in recipients:
                    if j == i or dist(self.pos[i], self.pos[j]) > RADIO:
                        continue
                    self.seq += 1
                    wire.append(
                        dict(
                            seq=self.seq,
                            sender=i,
                            to=j,
                            round=self.round,
                            available_round=self.round + 1,
                            kind=kind,
                            data=deepcopy(data),
                        )
                    )

            if k == "signal_goal":
                emit("goal", dict(target_id=key), [1])
            if k == "encode_message":
                emit("token", dict(symbol=(o["private"]["key"] ^ a["params"]["symbol"])), [1, 2])
            if not self.reports or i not in self.controlled:
                continue
            if k == "signal_target" or (k == "pursue_target" and self.task == "pursuit_evasion"):
                entity = next(x for x in o["visible"] if x["i"] == key)
                emit("target", dict(target_id=key, pos=entity["pos"]), self.controlled)
            if self.task in (
                "coverage",
                "collection_delivery",
                "line_formation",
                "circular_formation",
                "world_communication",
                "pursuit_evasion",
            ):
                emit("intent", dict(skill=k, target_id=key, pos=o["own"]["pos"]), self.controlled)
        return wire

    def _events(self, actions):
        events = []
        # Ties on the same treasure are resolved by range then actor id.
        requests = {}
        for i, a in enumerate(actions):
            k = a["skill"]
            key = a["params"].get("target_id")
            if k == "decode_message":
                self.received = a["params"]["symbol"] ^ self.key
            elif k == "guess_message":
                self.constant = 0
            elif k == "collect_treasure":
                gap = dist(self.pos[i], self.object(key)["pos"])
                if gap <= 3.0 and self.cargo[i] is None and key in self.available:
                    requests.setdefault(key, []).append((gap, i))
            elif (
                k == "deliver_treasure"
                and self.compatible(self.cargo[i], key)
                and dist(self.pos[i], self.pos[key]) <= 3.0
            ):
                item = self.cargo[i]
                self.cargo[i] = None
                self.delivered.append(item)
                events.append(dict(kind="delivery", i=i, id=item, to=key))
        for key, request in requests.items():
            _, i = min(request)
            self.cargo[i] = key
            self.available.remove(key)
            events.append(dict(kind="pickup", i=i, id=key))
        return events

    def step(self, choices):
        if self.done:
            raise RuntimeError("episode has ended")
        if not isinstance(choices, dict):
            raise TypeError("expected body to label mapping")
        if any(type(i) is not int or i not in self.controlled for i in choices):
            raise ValueError("unassigned body")
        obs = [self.observe(i) for i in range(self.n)]
        decisions = []
        # Every actor is validated against the same pre-step world.
        for i, o in enumerate(obs):
            fixed = i not in self.controlled
            letter = policy(o) if fixed else choices.get(i)
            valid = (
                type(letter) is str
                and len(letter) == 1
                and "A" <= letter <= "Z"
                and ord(letter) - 65 < len(o["options"])
            )
            action = o["options"][ord(letter) - 65] if valid else o["options"][0]
            reason = None if valid else ("missing" if i not in choices else "invalid")
            item = dict(
                i=i,
                role=o["role"],
                fixed=fixed,
                valid=valid,
                reason=reason,
                submitted=letter if type(letter) is str else None,
                **action,
            )
            item["destination"] = _movement(o, item)
            decisions.append(item)
            self.stats["invalid"] += int(not valid)
            self.stats["holds"] += int(action["skill"] == "hold_position")
            self.stats["skill:" + action["skill"]] += 1
        wire = self._wire(obs, decisions)
        old = self.pos
        self.pos = [
            _advance(old[i], a["destination"], self.speed[i]) for i, a in enumerate(decisions)
        ]
        self.vel = [[(x - y) / DT for x, y in zip(p, q)] for p, q in zip(self.pos, old)]
        for i, a in enumerate(decisions):
            a.update(velocity=self.vel[i], applied_to=i)
        events = self._events(decisions)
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
        reward, diag, goal_now = evaluate(self)
        self.totals = [x + y for x, y in zip(self.totals, reward)]
        self.diagnostics = diag
        for k in ("contacts", "food_contacts", "forest_occupants"):
            if k in diag:
                self.stats[k] += diag[k]
        self.streak = self.streak + 1 if goal_now else 0
        if self.task == "private_communication":
            self.done = self.round == 3
        elif self.task in (
            "coverage",
            "guided_navigation",
            "circular_formation",
            "line_formation",
        ):
            self.done = self.streak >= 3
        elif self.task in ("collection_delivery", "pursuit_evasion"):
            self.done = bool(goal_now)
        if self.done:
            self.ended = "protocol" if self.task == "private_communication" else "satisfied"
            self.success = bool(goal_now)
        elif self.round == HORIZON:
            self.done = True
            self.ended = "horizon"
            self.success = None if goal_now is None else False
        return deepcopy(
            dict(
                round=self.round,
                time=self.round * DT,
                positions=self.pos,
                decisions=decisions,
                messages=wire,
                events=events,
                rewards=reward,
                diagnostics=diag,
                streak=self.streak,
                done=self.done,
                success=self.success,
                ended=self.ended,
            )
        )

    def report(self):
        return deepcopy(
            dict(
                task=self.task,
                seed=self.seed,
                reports=self.reports,
                rounds=self.round,
                time=self.round * DT,
                controlled=list(self.controlled),
                done=self.done,
                success=self.success,
                ended=self.ended,
                episode_return=sum(self.totals[i] for i in self.controlled) / len(self.controlled),
                returns=self.totals,
                messages=self.seq,
                invalid=self.stats["invalid"],
                stats=dict(self.stats),
                final=self.diagnostics,
            )
        )
