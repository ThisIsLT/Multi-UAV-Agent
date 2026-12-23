"""Independent post-transition audit of the nine local games.

Importing this file does not import the simulator, environment rewards, providers,
or telemetry. Call verify_state(sim, sim.step(actions)) at *every* step of a run.
Only the self-test imports the simulator under test. No file writes.
"""
from math import atan2, cos, sin, pi, exp, isfinite, isclose, hypot, fsum
from weakref import WeakKeyDictionary

ROSTERS = {
    "coverage": ("searcher",) * 3,
    "pursuit_evasion": ("pursuer",) * 3 + ("evader",),
    "guided_navigation": ("speaker", "listener"),
    "private_communication": ("sender", "receiver", "observer"),
    "circular_formation": ("circle_member",) * 5,
    "line_formation": ("line_member",) * 5,
    "world_communication": ("leader", "pursuer", "pursuer", "forager", "forager"),
    "collection_delivery": ("collector", "collector", "red_deposit", "blue_deposit"),
    "goal_concealment": ("informed", "informed", "adversary"),
}
FIXED = {"evader", "forager", "adversary", "observer"}
TRACK = WeakKeyDictionary()
SUSTAIN = {"coverage", "guided_navigation", "circular_formation", "line_formation"}
TOL = 1e-8


def require(test, where):
    if not test:
        raise AssertionError(where)


def equal(observed, expected, tag):
    if isinstance(expected, (tuple, list)):
        require(
            isinstance(observed, (tuple, list)) and len(observed) == len(expected), tag + " length"
        )
        for j, (x, y) in enumerate(zip(observed, expected)):
            equal(x, y, f"{tag}[{j}]")
    elif type(expected) in (int, float):
        require(
            type(observed) in (int, float)
            and isfinite(observed)
            and isclose(observed, expected, abs_tol=TOL, rel_tol=1e-10),
            f"{tag} observed {observed!r}, expected {expected!r}",
        )
    elif expected is None or type(expected) is bool:
        require(observed is expected, f"{tag} observed {observed!r}, expected {expected!r}")
    else:
        require(observed == expected, f"{tag} observed {observed!r}, expected {expected!r}")


def distance(p, q):
    return hypot(p[0] - q[0], p[1] - q[1])


def boundary(point):
    # In metres. Over the validated [-70,70]^2 domain b reaches exactly 1.
    value = 0.0
    for x in map(abs, point):
        if x >= 70:
            value += min(10.0, exp((x - 70.0) / 35.0))
        elif x > 63:
            value += (x - 63.0) / 7.0
    return value


def assignment(points, sites, scale):
    # Dynamic programming over subsets, no permutation enumeration or runtime solver.
    # Raw minimum-cost assignment first, then cap every assigned cost at two units.
    partial = {0: (0.0, ())}
    for p in points:
        nxt = {}
        for mask, (raw, edges) in partial.items():
            for j, q in enumerate(sites):
                bit = 1 << j
                if mask & bit:
                    continue
                dst = mask | bit
                cand = (raw + distance(p, q) / scale, edges + (j,))
                if dst not in nxt or cand < nxt[dst]:
                    nxt[dst] = cand
        partial = nxt
    path = partial[(1 << len(points)) - 1][1]
    return -fsum(min(2.0, distance(x, sites[j]) / scale) for x, j in zip(points, path)) / len(
        points
    )


def formation_geometry(kind, points, objects):
    slots = [objects[f"S{i}"]["pos"] for i in range(5)]
    require(all(objects[f"S{i}"]["kind"] == "slot" for i in range(5)), "slot identity")
    if kind == "circular_formation":
        mid = objects["center"]["pos"]
        for i, x in enumerate(slots):
            equal(distance(x, mid), 22.0, "circle slot radius")
            equal(distance(x, slots[(i + 1) % 5]), 44.0 * sin(pi / 5), "circle spacing")
        ref = min(atan2(q[1] - mid[1], q[0] - mid[0]) % (2 * pi) for q in points)
        ideal = [
            [mid[0] + 22.0 * cos(ref + j * 2 * pi / 5), mid[1] + 22.0 * sin(ref + j * 2 * pi / 5)]
            for j in range(5)
        ]
        score = assignment(points, ideal, 44.0)
    else:
        a, b = objects["left"]["pos"], objects["right"]["pos"]
        equal(distance(a, b), 56.0, "line endpoints")
        ideal = [[x + (y - x) * i / 4 for x, y in zip(a, b)] for i in range(5)]
        equal(slots, ideal, "assigned line geometry")
        score = assignment(points, ideal, 56.0 / 1.25)
    return score, [distance(x, y) for x, y in zip(points, slots)]


def cargo_state(sim, moves, events, before, objects):
    # Check transfer legalities independently. Account for simultaneous pickup ties.
    available, cargo, delivered = before
    available = set(available)
    cargo = list(cargo)
    delivered = list(delivered)
    p = sim.pos
    matching = {"red": 2, "blue": 3}
    pickup = {}
    expected = []
    for j in (0, 1):
        a = moves[j]
        kind = a["skill"]
        if kind not in ("collect_treasure", "deliver_treasure"):
            continue
        key = a["params"]["target_id"]
        if kind == "collect_treasure":
            require(key in available and cargo[j] is None, "unavailable pickup")
            d = distance(p[j], objects[key]["pos"])
            if d <= 3.0:
                pickup[key] = min((d, j), pickup.get(key, (float("inf"), j)))
        else:
            item = cargo[j]
            require(
                item is not None and matching[objects[item]["color"]] == key, "wrong delivery role"
            )
            if distance(p[j], p[key]) <= 3.0:
                expected.append(("delivery", j, item, key))
                delivered.append(item)
                cargo[j] = None
    for key, (_, j) in pickup.items():
        available.remove(key)
        cargo[j] = key
        expected.append(("pickup", j, key, None))
    actual = [(e["kind"], e["i"], e["id"], e.get("to")) for e in events]
    equal(sorted(actual), sorted(expected), "object transition events")
    require(available == sim.available, "available treasure state")
    equal(sim.cargo, cargo, "cargo")
    equal(sim.delivered, delivered, "delivered")
    return frozenset(available), tuple(cargo), tuple(delivered)


def independent_score(sim, objects, cargo, literal_line):
    # All radii expressed as metric contact distances, with strict contact tests.
    task = sim.task
    p = sim.pos

    def sites(name):
        return [o["pos"] for o in objects.values() if o["kind"] == name]

    def gap(i, j):
        return distance(p[i], p[j])

    def near(i, sites):
        return min((distance(p[i], q) for q in sites), default=0.0)

    def ground_goal():
        require(
            len(sites("landmark")) == 3 and objects[sim.goal]["kind"] == "landmark", "goal schema"
        )
        return objects[sim.goal]["pos"]

    extra = {}
    if task == "coverage":
        L = sites("landmark")
        require(len(L) == 3, "landmark count")
        error = [min(distance(q, x) for x in p) for q in L]
        shared = -fsum(error) / 140.0
        hits = [sum(gap(i, j) < 21.0 for j in range(3) if j != i) for i in range(3)]
        r = [shared - 0.5 * c for c in hits]
        ok = all(e <= 3.0 for e in error)
        extra.update(landmark_gaps=error, pair_contacts=sum(hits) // 2)
    elif task == "pursuit_evasion":
        ds = [gap(i, 3) for i in (0, 1, 2)]
        hit = sum(x < 8.75 for x in ds)
        nearby = sum(x <= 6.0 for x in ds)
        r = [10.0 * hit] * 3 + [-10.0 * hit - boundary(p[3])]
        ok = nearby >= 2
        extra.update(contacts=hit, within_6m=nearby)
    elif task == "guided_navigation":
        d = distance(p[1], ground_goal())
        r = [-d * d / 4900.0] * 2
        ok = d <= 3.0
        extra.update(listener_gap=d)
    elif task == "private_communication":
        # Only compare submitted synthetic symbols. Never infer hidden information.
        require(type(sim.symbol) is int and sim.symbol in range(4), "synthetic symbol")
        require(sim.constant == 0, "fixed observer output")

        def cost(x):
            if x is None:
                return 0
            require(type(x) is int and x in range(4), "submitted symbol")
            return sum((int(x == k) - int(sim.symbol == k)) ** 2 for k in range(4))

        a, b = cost(sim.received), cost(sim.constant)
        r = [b - a, b - a, -b]
        ok = sim.received is not None and a == 0 and b > 0
        extra.update(
            receiver_submitted=sim.received is not None,
            reconstructed=sim.received == sim.symbol,
            constant_wrong=b > 0,
        )
    elif task in ("circular_formation", "line_formation"):
        score, err = formation_geometry(task, p, objects)
        r = [score] * 5
        ok = (max(err) < 3.0) if literal_line and task == "line_formation" else (max(err) <= 3.0)
        extra.update(owner_gaps=err)
    elif task == "world_communication":
        food = sites("food")
        forest = [o for o in objects.values() if o["kind"] == "forest"]
        require(len(food) == len(forest) == 2, "forest/food count")
        pairs = [(i, j) for i in (0, 1, 2) for j in (3, 4) if gap(i, j) < 8.4]
        r = [5.0 * len(pairs) - near(i, p[3:]) / 700.0 for i in range(3)]
        visits = woods = 0
        for j in (3, 4):
            count = sum(distance(p[j], q) < 5.25 for q in food)
            woods += int(any(distance(p[j], o["pos"]) <= o["radius"] for o in forest))
            visits += count
            r.append(
                -5.0 * sum(j == m for _, m in pairs)
                - 2.0 * boundary(p[j])
                + 2.0 * count
                - near(j, food) / 1400.0
            )
        ok = None
        extra.update(contacts=len(pairs), food_contacts=visits, forest_occupants=woods)
    elif task == "collection_delivery":
        available, load, done = cargo
        L = [objects[k]["pos"] for k in available]
        mid = [(x + y) * 0.5 for x, y in zip(p[0], p[1])]
        owners = {2: [], 3: []}
        pickup = drop = 0
        penalty = []
        for j in (0, 1):
            if load[j] is None:
                pickup += sum(distance(p[j], x) < 5.25 for x in L)
                d = near(j, L)
            else:
                target = {"red": 2, "blue": 3}[objects[load[j]]["color"]]
                owners[target].append(p[j])
                d = gap(j, target)
                drop += int(d < 8.75)
            penalty.append(d / 700.0 + (5.0 if gap(0, 1) < 7.0 else 0.0))
        for j in (2, 3):
            penalty.append(near(j, owners[j] or [mid]) / 700.0)
        r = [5.0 * (pickup + drop) - v for v in penalty]
        ok = len(done) == 4
        extra.update(pick_contacts=pickup, drop_contacts=drop, delivered=len(done))
    elif task == "goal_concealment":
        err = [distance(q, ground_goal()) for q in p]
        ally = min(err[:2])
        other = err[2]
        r = [(other - ally) / 70.0] * 2 + [-other / 70.0]
        ok = None
        extra.update(nearest_informed_m=ally, adversary_m=other)
    else:
        raise AssertionError("unknown task")
    return r, ok, extra


def _verify(sim, step, literal_line):
    task = sim.task
    roles = ROSTERS[task]
    k = step["round"]
    label = f"{task} / {k}"
    require(type(k) is int and 1 <= k <= 24 and k == sim.round, label + " round")
    equal(step["time"], k * 0.5, label + " elapsed")
    equal(sim.roles, roles, label + " roles")
    controlled = [j for j, name in enumerate(roles) if name not in FIXED]
    equal(sim.controlled, controlled, label + " controlled")
    n = len(roles)
    require(n == len(sim.pos) == len(step["decisions"]) == sim.n, label + " population")
    equal(step["positions"], sim.pos, label + " positions")
    objects = {q["id"]: q for q in sim.objects}
    require(len(objects) == len(sim.objects), label + " duplicate object")
    tkeys = {q["id"] for q in sim.objects if q["kind"] == "treasure"}
    require(len(tkeys) == (4 if task == "collection_delivery" else 0), label + " treasure count")
    if k == 1:
        prev = dict(
            tick=0,
            streak=0,
            sums=[0.0] * n,
            done=False,
            cargo=(frozenset(tkeys), (None,) * n, ()),
            mode=literal_line,
        )
    else:
        prev = TRACK.get(sim)
        require(
            prev is not None and prev["tick"] == k - 1 and not prev["done"],
            label + " call after every step, starting at round 1",
        )
        require(prev["mode"] == literal_line, "changed adherence mode")
    for i, (x, d) in enumerate(zip(sim.pos, step["decisions"])):
        require(len(x) == 2 and all(isfinite(v) and -70 <= v <= 70 for v in x), label + " bounds")
        require(
            d["i"] == d["applied_to"] == i and roles[i] == d["role"],
            label + " execution ownership",
        )
        equal(d["fixed"], i not in controlled, label + " opponent mask")
        if not d["valid"]:
            equal(d["skill"], "hold_position", "invalid action needs own-body hold")
        if not d["valid"] or roles[i] in ("speaker", "sender", "receiver", "observer"):
            equal(d["velocity"], [0.0, 0.0], label + " stationary role")
        if k > 1:
            predicted = [x0 + v * 0.5 for x0, v in zip(prev["positions"][i], d["velocity"])]
            equal(x, predicted, label + " motion clock")
    cargo = prev["cargo"]
    if task == "collection_delivery":
        cargo = cargo_state(sim, step["decisions"], step["events"], cargo, objects)
    else:
        require(not step["events"], label + " unexpected object event")
    raw, current, extra = independent_score(sim, objects, cargo, literal_line)
    equal(step["rewards"], raw, label + " role reward")
    for key, value in extra.items():
        equal(step["diagnostics"][key], value, label + " " + key)
    streak = prev["streak"] + 1 if current else 0
    if task == "private_communication":
        done = k == 3
        ended = "protocol" if done else None
        success = bool(current) if done else None
    else:
        won = streak >= 3 if task in SUSTAIN else current is True
        done = won or k >= 24
        ended = ("satisfied" if won else "horizon") if done else None
        success = bool(won) if done and current is not None else None
    for field, expected in [
        ("streak", streak),
        ("done", done),
        ("ended", ended),
        ("success", success),
    ]:
        equal(step[field], expected, label + " step." + field)
        equal(getattr(sim, field), expected, label + " state." + field)
    sums = [old + new for old, new in zip(prev["sums"], raw)]
    equal(sim.totals, sums, label + " role totals")
    team = fsum(sums[j] for j in controlled) / len(controlled)
    report = sim.report()
    for field, value in [
        ("rounds", k),
        ("time", 0.5 * k),
        ("episode_return", team),
        ("returns", sums),
        ("done", done),
        ("ended", ended),
        ("success", success),
        ("controlled", controlled),
    ]:
        equal(report[field], value, label + " summary." + field)
    TRACK[sim] = dict(
        tick=k,
        positions=tuple(tuple(q) for q in sim.pos),
        sums=sums,
        done=done,
        streak=streak,
        mode=literal_line,
        cargo=cargo,
    )
    return dict(
        ok=True,
        round=k,
        rewards=raw,
        episode_return=team,
        streak=streak,
        done=done,
        ended=ended,
        success=success,
    )


def verify_state(sim, step, *, literal_line=False):
    """Post-step audit. Call exactly once per step. New first rounds reset history.

    literal_line=True enforces the appendix line-specific wording 'below 3 m'
    instead of the inclusive 3 m used in this simulator and in the other tasks.
    """
    try:
        return _verify(sim, step, literal_line)
    except (TypeError, KeyError, ValueError, IndexError, AttributeError, OverflowError) as ex:
        raise AssertionError(f"malformed simulation evidence: {ex}") from ex


def verify_observation(sim, i, o):
    """Optional local schema audit for the *unmodified* planar observation."""
    roster = ROSTERS[sim.task]
    require(0 <= i < len(roster), "unknown actor")
    role = roster[i]
    require(o["role"] == role and o["task"] == sim.task and o["i"] == i, "local owner")
    equal(o["round"], sim.round, "local round")
    equal(o["time"], sim.round * 0.5, "local time")
    equal(o["own"]["pos"], sim.pos[i], "local pose")
    equal(o["own"]["vel"], sim.vel[i], "local velocity")
    sensing = 100.0 if role == "leader" else 45.0
    equal(o["own"]["sense"], sensing, "sensing radius")
    equal(o["own"]["radio"], 55.0, "radio radius")
    private = {}
    if role in ("speaker", "informed"):
        private["goal"] = sim.goal
    if role in ("sender", "receiver"):
        private["key"] = sim.key
    if role == "sender":
        private["symbol"] = sim.symbol
    if role in ("circle_member", "line_member"):
        private["slot"] = "S" + str(i)
    require(private == o["private"], "private role fields")
    expected = {j for j, q in enumerate(sim.pos) if j != i and distance(sim.pos[i], q) <= sensing}
    if role != "leader":
        for item in sim.objects:
            if item["kind"] == "forest" and distance(sim.pos[i], item["pos"]) > item["radius"]:
                expected = {
                    j for j in expected if distance(sim.pos[j], item["pos"]) > item["radius"]
                }
    require(sorted(expected) == sorted(a["i"] for a in o["visible"]), "visible actor set")
    for v in o["visible"]:
        require(
            set(v) == {"i", "role", "pos", "vel", "cargo"} and roster[v["i"]] == v["role"],
            "peer metadata",
        )
        equal(v["pos"], sim.pos[v["i"]], "peer pose")
    expected = {
        v["id"]: v
        for v in sim.objects
        if v["kind"] != "treasure"
        or (v["id"] in sim.available and distance(sim.pos[i], v["pos"]) <= sensing)
    }
    require(
        expected == {v["id"]: v for v in o["objects"]} and len(expected) == len(o["objects"]),
        "object visibility",
    )
    require(o["messages"] == sim.inbox[i], "inbox mismatch")
    for m in o["messages"]:
        require(
            m["to"] == i and m["available_round"] == sim.round and m["round"] == sim.round - 1,
            "message delay",
        )
    return True


def _check_packets(initial, step, sim):
    inbox = [[] for _ in initial]
    expected = []
    for action in step["decisions"]:
        if not action["valid"]:
            continue
        src, skill = action["i"], action["skill"]
        channels = []
        if skill == "signal_goal":
            channels.append(("goal", [1]))
        if skill == "encode_message":
            channels.append(("token", [1, 2]))
        if sim.reports and src in sim.controlled:
            if skill == "signal_target" or (
                sim.task == "pursuit_evasion" and skill == "pursue_target"
            ):
                channels.append(("target", sim.controlled))
            if sim.task in {"coverage", "collection_delivery", "line_formation",
                            "circular_formation", "world_communication", "pursuit_evasion"}:
                channels.append(("intent", sim.controlled))
        for kind, recipients in channels:
            expected.extend((src, j, kind) for j in recipients
                            if src != j and distance(initial[src], initial[j]) <= 55)
    require(expected == [(m["sender"], m["to"], m["kind"]) for m in step["messages"]],
            "missing or unexpected packet")
    for offset, m in enumerate(step["messages"], start=sim.seq - len(expected) + 1):
        require(m["seq"] == offset, "packet sequence")
        src, dst = m["sender"], m["to"]
        require(distance(initial[src], initial[dst]) <= 55 and src != dst, "range violation")
        require(m["round"] + 1 == m["available_round"] == step["round"], "packet age")
        kind = m["kind"]
        origin = step["decisions"][src]
        require(origin["valid"], "invalid invocation sent message")
        if kind == "goal":
            require(
                sim.task == "guided_navigation"
                and src == 0
                and dst == 1
                and m["data"] == {"target_id": sim.goal},
                "guide",
            )
        elif kind == "token":
            require(
                sim.task == "private_communication"
                and src == 0
                and dst in (1, 2)
                and m["data"] == {"symbol": sim.symbol ^ sim.key},
                "symbol channel",
            )
        else:
            require(
                sim.reports and src in sim.controlled and dst in sim.controlled,
                "forbidden optional report",
            )
            if kind == "target":
                require(origin["skill"] in ("pursue_target", "signal_target"), "target source")
                target = origin["params"]["target_id"]
                require(m["data"]["target_id"] == target, "relabelled target")
                equal(m["data"]["pos"], initial[target], "stale target")
            else:
                require(kind == "intent" and m["data"]["skill"] == origin["skill"], "intent")
                require(m["data"]["target_id"] == origin["params"].get("target_id"),
                        "intent target")
                equal(m["data"]["pos"], initial[src], "sender position")
        inbox[dst].append(m)
    require(inbox == sim.inbox, "radio delivery")


def self_test(count=16):
    """CPU fixtures, including deliberately damaged copies of post-step evidence."""
    import random
    from copy import deepcopy
    from collections import Counter
    from ..aero import Sim, policy, TASKS

    def rejected(fn, label):
        try:
            fn()
        except AssertionError:
            return
        raise AssertionError("unexpected acceptance: " + label)

    rs = random.Random(308805)
    require(tuple(ROSTERS) == TASKS, "task enumeration")
    totals = Counter()
    for task in ROSTERS:
        for seed in range(815101, 815101 + count):
            for strategy in ("policy", "no_reports", "hold", "random"):
                s = Sim(task, seed, reports=strategy != "no_reports")
                totals["episodes"] += 1
                while not s.done:
                    prior = deepcopy(s.pos)
                    obs = [s.observe(i) for i in range(s.n)]
                    for j, o in enumerate(obs):
                        verify_observation(s, j, o)
                        totals["local_views"] += 1
                    cmd = {
                        i: "A"
                        if strategy == "hold"
                        else rs.choice(obs[i]["options"])["label"]
                        if strategy == "random"
                        else policy(obs[i])
                        for i in s.controlled
                    }
                    ev = s.step(cmd)
                    _check_packets(prior, ev, s)
                    totals["messages"] += len(ev["messages"])
                    if seed == 815101 and not s.round % 4:
                        for j in range(s.n):
                            broken = deepcopy(ev)
                            broken["rewards"][j] += 0.5
                            rejected(lambda: verify_state(s, broken), "changed individual reward")
                            totals["negative_rewards"] += 1
                    if seed == 815101 and (s.done or s.round == 2):
                        for field in ["success", "streak", "done", "ended", "time"]:
                            broken = deepcopy(ev)
                            broken[field] = "invalid"
                            rejected(lambda: verify_state(s, broken), field)
                            totals["negative_state"] += 1
                    verify_state(s, ev)
                    totals["transitions"] += 1
                    totals["role_rewards"] += s.n
                    totals["invalid"] += sum(not d["valid"] for d in ev["decisions"])
    # Isolate the one literal wording ambiguity with an exactly representable 3 m.
    for literal in (False, True):
        s = Sim("line_formation")
        for item in s.objects:
            key = item["id"]
            item["pos"] = [{"left": -28.0, "right": 28.0}.get(key, 0.0), 0.0]
            if key.startswith("S"):
                item["pos"][0] = 14.0 * (int(key[1:]) - 2)
        s.pos = [v["pos"][:] for v in s.objects[:5]]
        s.pos[2][1] = 3.0
        e = s.step({i: "A" for i in s.controlled})
        if literal:
            rejected(lambda: verify_state(s, e, literal_line=True), "strict 3 m line limit")
        else:
            require(verify_state(s, e)["streak"] == 1, "inclusive line limit")
    totals["line_boundary_cases"] = 2
    s = Sim("coverage")
    s.pos = [[0.0, 0.0], [45.0, 0.0], [55.0, 0.0]]
    require([q["i"] for q in s.observe(0)["visible"]] == [1], "45 m inclusive")
    z = s.step({0: "Z", 1: "A", 2: "A"})
    require([x["sender"] for x in s.inbox[0]] == [1, 2], "55 m inclusive")
    verify_state(s, z)
    require(not z["decisions"][0]["valid"], "malformed option")
    s.reset()
    s.pos = [[0.0, 0.0], [45.001, 0.0], [55.001, 0.0]]
    require(not s.observe(0)["visible"], "45 m exclusive outside")
    z = s.step({0: "A", 1: "A", 2: "A"})
    require([x["sender"] for x in s.inbox[0]] == [1], "55 m exclusive outside")
    verify_state(s, z)
    totals["range_cases"] = 2
    # Forest visibility and the distinct 100 m leader exception.
    s = Sim("world_communication")
    s.objects[1]["pos"] = [48.0, 0.0]
    s.objects[3]["pos"] = [0.0, 65.0]
    s.pos = [[-52.0, 0.0], [38.0, 0.0], [45.0, 0.0], [48.0, 0.0], [48.001, 0.0]]
    for i in range(5):
        verify_observation(s, i, s.observe(i))

    def visible_ids(i):
        return {r["i"] for r in s.observe(i)["visible"]}

    require(3 in visible_ids(0) and 4 not in visible_ids(0), "100 m leader boundary")
    require(3 not in visible_ids(1) and 3 in visible_ids(2), "forest boundary")
    totals["forest_cases"] = 1
    # Directly construct post-step positions with one exact 8.75 m reward
    # distance and two simultaneous 6 m success distances.
    s = Sim("pursuit_evasion")
    s.pos = [[6.0, 0.0], [0.0, 6.0], [0.0, -8.75], [0.0, 0.0]]
    r, ok, diag = independent_score(s, {}, None, False)
    require(ok and diag["contacts"] == 2 and r == [20.0, 20.0, 20.0, -20.0], "pursuit equality")
    s.pos = [[6.0, 0.0], [0.0, 6.1], [0.0, -8.74], [0.0, 0.0]]
    r, ok, diag = independent_score(s, {}, None, False)
    require(not ok and diag["contacts"] == 3 and r[0] == 30.0, "pursuit contact only")
    totals["pursuit_equality_cases"] = 2
    # Swapping assigned owners leaves matching reward unchanged but
    # must not produce three rounds of owner alignment.
    for kind in ("line_formation", "circular_formation"):
        s = Sim(kind)
        s.pos = [v["pos"][:] for v in s.objects[:5]]
        s.pos[0], s.pos[1] = s.pos[1], s.pos[0]
        for _ in range(3):
            e = s.step({j: "A" for j in s.controlled})
            check = verify_state(s, e)
            require(not check["done"] and check["streak"] == 0, "owner swap")
            equal(check["rewards"], [0.0] * 5, "matching after slot swap")
        totals["permuted_formation_cases"] += 1
    for x in (0, 1, 2, 3):
        for k in (0, 1, 2, 3):
            s = Sim("private_communication")
            s.symbol = x
            s.key = k
            while not s.done:
                ev = s.step({i: policy(s.observe(i)) for i in s.controlled})
                verify_state(s, ev)
            require(
                s.round == 3 and s.received == x and s.constant == 0, "synthetic delivery check"
            )
            totals["symbol_cases"] += 1
    return dict(totals)


if __name__ == "__main__":
    import sys, json

    print(json.dumps(self_test(int(sys.argv[1]) if len(sys.argv) > 1 else 16), sort_keys=True))
