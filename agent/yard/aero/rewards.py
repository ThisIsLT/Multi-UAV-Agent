"""Independent analytic evaluation for the nine planar games, per the public appendix."""
from itertools import permutations
from math import atan2, cos, sin, dist, exp, tau


def boundary(x):
    z = abs(x) / 70
    return 0.0 if z < 0.9 else 10 * (z - 0.9) if z < 1 else min(exp(2 * z - 2), 10.0)


def matching(points, slots, scale):
    # 5! assignments, dependency free. Cap applied *after* minimizing raw cost.
    cost = [[dist(p, q) / scale for q in slots] for p in points]
    assignment = min(
        permutations(range(len(slots))), key=lambda a: sum(row[j] for row, j in zip(cost, a))
    )
    return -sum(min(row[j], 2.0) for row, j in zip(cost, assignment)) / len(points)


def evaluate(w):
    task = w.task
    p = w.pos
    n = len(p)
    objects = w.objects
    L = [o["pos"] for o in objects if o["kind"] == "landmark"]
    diagnostics = {}
    reward = [0.0] * n
    goal_now = None

    def d(i, j):
        return dist(p[i], p[j]) / 70

    if task == "coverage":
        gaps = [min(dist(x, l) for x in p) for l in L]
        penalty = [sum(d(i, j) < 0.30 for j in range(n) if i != j) for i in range(n)]
        reward = [-0.5 * sum(gaps) / 70 - 0.5 * penalty[i] for i in range(n)]
        goal_now = max(gaps) <= 3.0
        diagnostics.update(landmark_gaps=gaps, pair_contacts=sum(penalty) // 2)
    elif task == "pursuit_evasion":
        contacts = sum(d(i, 3) < 0.125 for i in range(3))
        close = sum(dist(p[i], p[3]) <= 6.0 for i in range(3))
        reward = [10.0 * contacts] * 3 + [-10.0 * contacts - sum(map(boundary, p[3]))]
        goal_now = close >= 2
        diagnostics.update(contacts=contacts, within_6m=close)
    elif task == "guided_navigation":
        gap = dist(p[1], w.object(w.goal)["pos"])
        reward = [-((gap / 70) ** 2)] * 2
        goal_now = gap <= 3.0
        diagnostics.update(listener_gap=gap)
    elif task == "private_communication":
        # Only the synthetic in-game alphabet. Observer response is a fixed constant.
        wrong_r = 2.0 * (w.received is not None and w.received != w.symbol)
        wrong_o = 2.0 * (w.constant is not None and w.constant != w.symbol)
        reward = [wrong_o - wrong_r, wrong_o - wrong_r, -wrong_o]
        goal_now = w.received == w.symbol and bool(wrong_o)
        diagnostics.update(
            receiver_submitted=w.received is not None,
            reconstructed=w.received == w.symbol,
            constant_wrong=bool(wrong_o),
        )
    elif task in ("line_formation", "circular_formation"):
        slots = [w.object("S" + str(i))["pos"] for i in range(n)]
        errors = [dist(x, s) for x, s in zip(p, slots)]
        if task == "circular_formation":
            cx, cy = w.center
            angle = min(atan2(y - cy, x - cx) % tau for x, y in p)
            ideal = [
                [cx + 22 * cos(angle + i * tau / n), cy + 22 * sin(angle + i * tau / n)]
                for i in range(n)
            ]
            scale = 44.0
        else:
            ideal = slots
            scale = 56.0 / 1.25
        reward = [matching(p, ideal, scale)] * n
        goal_now = max(errors) <= 3.0
        diagnostics.update(owner_gaps=errors)
    elif task == "world_communication":
        food = [o["pos"] for o in objects if o["kind"] == "food"]
        col = [sum(d(i, j) < 0.12 for i in range(3)) for j in (3, 4)]
        visits = [sum(dist(p[j], q) / 70 < 0.075 for q in food) for j in (3, 4)]
        for i in range(3):
            reward[i] = 5 * sum(col) - 0.1 * min(d(i, 3), d(i, 4))
        for j in (3, 4):
            reward[j] = (
                -5 * col[j - 3]
                - 2 * sum(map(boundary, p[j]))
                + 2 * visits[j - 3]
                - 0.05 * min(dist(p[j], q) / 70 for q in food)
            )
        diagnostics.update(
            contacts=sum(col),
            food_contacts=sum(visits),
            forest_occupants=sum(bool(w.cover(p[j])) for j in (3, 4)),
        )
    elif task == "collection_delivery":
        available = [
            o["pos"] for o in objects if o["kind"] == "treasure" and o["id"] in w.available
        ]
        pick = drop = 0
        penalty = [0.0] * 4
        for i in (0, 1):
            if w.cargo[i] is None:
                gaps = [dist(p[i], q) / 70 for q in available]
                pick += sum(x < 0.075 for x in gaps)
            else:
                gaps = [d(i, j) for j in (2, 3) if w.compatible(w.cargo[i], j)]
                drop += sum(x < 0.125 for x in gaps)
            penalty[i] = 5 * (d(0, 1) < 0.10) + 0.1 * min(gaps, default=0.0)
        midpoint = [(a + b) / 2 for a, b in zip(*p[:2])]
        for j in (2, 3):
            penalty[j] = 0.1 * min(
                (d(i, j) for i in (0, 1) if w.compatible(w.cargo[i], j)),
                default=dist(p[j], midpoint) / 70,
            )
        reward = [5.0 * (pick + drop) - x for x in penalty]
        goal_now = len(w.delivered) == 4
        diagnostics.update(pick_contacts=pick, drop_contacts=drop, delivered=len(w.delivered))
    elif task == "goal_concealment":
        goal = w.object(w.goal)["pos"]
        friendly = min(dist(x, goal) for x in p[:2])
        enemy = dist(p[2], goal)
        reward = [(enemy - friendly) / 70] * 2 + [-enemy / 70]
        diagnostics.update(nearest_informed_m=friendly, adversary_m=enemy)
    else:
        raise ValueError(task)
    return reward, diagnostics, goal_now
