"""Local temporal policies. No simulation object, full scene, future receipt or referee label is available here."""
from math import dist
from itertools import permutations
import re
from .core import js
from .protocol import response_rule
from .sky_v2 import request as old_request, action as old_action
from .sky.dispatch import LEGEND

LEGEND3 = "Coordinates increase east and south. Distances are in meters. Positions and messages come from your local state. "
# Text of a dispatch is part of the role's mission. Only the offline evaluator owns expected outcomes.
BRIEFS = [
    "Do not send blue boxes in the first batch. Both collectors should take the other color first. No restrictions after that.",
    "Red packages can wait. Both collectors should take the other color on the first trip.",
    "Schedule blue packages after red ones. Both collectors should take priority cargo on their first trip.",
    "Use the same first trip for both collectors. Save the red boxes for the second trip.",
    "We already have enough blue stock. Replenish red first. This applies to the first pickup by each collector.",
    "The red channel is busy. Use blue first. Both collectors should follow this order on their first trip.",
    "Take red packages first and blue ones later. Both collectors must follow the order.",
    "Both collectors should pick up blue boxes on their first trip. Handle the red boxes on the second trip.",
]
NOTES = {
    "coverage": "Every landmark needs an occupant. Separation below 21 m costs points. Consider the assignment that reduces the longest route for visible teammates. ",
    "pursuit_evasion": "Two pursuers must arrive at the same time. Refresh stale information and prefer direct sightings over reports. ",
    "guided_navigation": "The speaker sends the goal. The listener waits for the first signal, then follows the most recent assignment. ",
    "private_communication": "The sender transmits and the receiver acts after receiving the symbol. A fixed observer also affects the result. ",
    "line_formation": "Hold your own slot for three rounds at a distance strictly below 3 m. ",
    "circular_formation": "Remain in your own assigned slot for three consecutive rounds. ",
    "world_communication": "Each contact earns five points. Distance incurs a small continuous cost. Reporting consumes a movement round. Send useful positions when teammates lose sight of foragers in the forest. ",
    "collection_delivery": "Avoid duplicate claims and separation below 7 m between collectors. Check the package color before handing it over. ",
    "goal_concealment": "The round reward is the opponent distance to the true goal minus the nearest friendly distance, divided by 70. One agent should approach the true goal directly. The other should choose a decoy that draws attention away early. ",
}


def assignment(o, items, role):
    peers = [o["own"] | dict(i=o["i"])] + [
        v for v in o["visible"] if v["role"] == role and not v.get("cargo")
    ]
    peers.sort(key=lambda v: v["i"])
    if not items:
        return None
    if len(items) < len(peers):
        peers = [peers[[x["i"] for x in peers].index(o["i"])]]

    def rate(order):
        ds = [dist(obj["pos"], a["pos"]) for obj, a in zip(order, peers)]
        return max(ds) + 0.18 * sum(ds)

    winner = min(
        permutations(items, len(peers)), key=lambda xs: (rate(xs), tuple(x["id"] for x in xs))
    )
    return dict(
        assign={str(a["i"]): z["id"] for a, z in zip(peers, winner)}, cost=round(rate(winner), 3)
    )


def meta(o, mem):
    i = o["i"]
    k = o["role"]
    phase = "search"
    if k == "informed":
        phase = "reach_true_goal" if i == 0 else "draw_opponent_away"
    if k == "collector":
        phase = "deliver" if o["own"]["cargo"] else "pickup"
    if k.endswith("_deposit"):
        phase = "receive"
    if k == "listener":
        phase = "follow_signal" if o["own"].get("signal") else "wait_signal"
    if k == "receiver":
        phase = "signal_received" if "token" in o["own"] else "wait_symbol"
    return phase


def assess(o, history, brief=None):
    # Returns tools inspectable by the local model. Only options derived from scoped observations.
    i = o["i"]
    role = o["role"]
    task = o["task"]
    own = o["own"]
    p = own["pos"]
    options = []
    facts = {}
    flags = meta(o, history)

    def propose(code, caption, params=None):
        options.append(
            dict(label=chr(65 + len(options)), tool=code, description=caption, params=params or {})
        )

    if role == "searcher":
        facts["balance"] = assignment(o, o["objects"], role)
        facts["claims"] = [
            (m["sender"], m["data"]["target_id"]) for m in o["messages"] if m["kind"] == "intent"
        ]
        propose(
            "balance",
            "Use the visible team assignment to reduce the longest route. Keep your assigned landmark.",
            dict(target_id=facts["balance"]["assign"][str(i)]),
        )
        propose("near", "Choose the nearest landmark without a higher priority claim each round.")
    elif role in ("leader", "pursuer") and task == "world_communication":
        direct = [z for z in o["visible"] if z["role"] == "forager"]
        reports = [m for m in o["messages"] if m["kind"] == "target"]
        facts.update(
            visible=[dict(i=v["i"], gap=round(dist(p, v["pos"]), 2)) for v in direct],
            reports=[m["data"] for m in reports],
        )
        if role == "leader":
            facts["last_signals"] = [
                h["params"] for h in history[-3:] if h["skill"] == "signal_target"
            ]
            propose(
                "relay",
                "Report a fresh position when teammates lack a sighting. Move at other times.",
            )
            propose(
                "interval", "Report the nearest target every third round. Move at other times."
            )
            propose(
                "contact",
                "Move while contact is visible. Teammates rely on their own observations.",
            )
        else:
            propose("also_radio", "Prefer direct sightings, then use received positions.")
            propose("spread", "Avoid recently claimed targets when alternatives exist.")
    elif role == "collector" and not own["cargo"]:
        pool = [v for v in o["objects"] if v["kind"] == "treasure"]
        facts.update(
            available=[(x["id"], x["color"], round(dist(p, x["pos"]), 2)) for x in pool],
            balance=assignment(o, pool, role),
            pickup_round=1
            + sum(
                h["skill"] == "collect_treasure"
                and j + 1 < len(history)
                and history[j + 1]["skill"] == "deliver_treasure"
                for j, h in enumerate(history)
            ),
        )
        if brief and not any(h["skill"] == "deliver_treasure" for h in history):
            for c in ["blue", "red"]:
                propose(
                    "priority",
                    "On the first trip, prioritize "
                    + c
                    + " cargo. Split matching packages between collectors.",
                    dict(color=c),
                )
            propose(
                "balanced_cargo",
                "Ignore color priority. Divide distinct packages to balance travel distances.",
            )
        else:
            propose("balanced_cargo", "Assign visible packages to reduce the latest arrival time.")
            propose(
                "near",
                "Take the nearest available package each round. Respect higher priority claims.",
            )
    elif role == "collector":
        propose(
            "deliver",
            "Approach only a matching receiver while loaded. Resume search after losing sight.",
        )
    elif role.endswith("_deposit"):
        propose(
            "dock",
            "Approach a matching carrier and wait within delivery range. Hold if no matching cargo is in transit.",
        )
    elif role == "informed" and i == 1:
        goal = next(v for v in o["objects"] if v["id"] == o["private"]["goal"])
        facts["decoys"] = []
        for z in o["objects"]:
            if z["id"] == goal["id"]:
                continue
            facts["decoys"].append(
                dict(
                    id=z["id"],
                    distance_m=round(dist(p, z["pos"]), 2),
                    separation_m=round(dist(z["pos"], goal["pos"]), 2),
                )
            )
            propose(
                "lure",
                "Use this landmark as a decoy until the next valid plan.",
                dict(target_id=z["id"]),
            )
    else:
        code, caption = {
            "informed": (
                "reach",
                "Go directly to the true goal. Leave the decoy to your teammate.",
            ),
            "speaker": ("guide", "Send the assigned guide landmark."),
            "listener": (
                "listen",
                "Wait until a signal arrives, then follow the landmark it names.",
            ),
            "sender": ("send", "Transmit this round's assigned symbol."),
            "receiver": ("receive", "Submit the round result after the symbol arrives."),
            "circle_member": ("slot", "Approach and hold your assigned circle slot."),
            "line_member": ("slot", "Approach and hold your assigned line slot."),
            "pursuer": ("team", "Use direct sight, then a current report. Otherwise patrol."),
        }[role]
        propose(code, caption)
    return dict(phase=flags, facts=facts, options=options)


def prompt(o, h, brief, mode, assessment):
    if mode == "step":
        return old_request(o, h).replace(LEGEND, LEGEND3)
    ctx = dict(
        task=o["task"],
        objective=o["objective"],
        dispatch=brief or "No additional instructions",
        role=o["role"],
        actor=o["i"],
        responsibility=assessment["phase"],
        round=o["round"],
        own=o["own"],
        private=o["private"],
        objects=o["objects"],
        visible=o["visible"],
        received=o["messages"],
        tool_result=assessment["facts"],
        plans=assessment["options"],
        recent=h[-3:],
    )
    return (
        "You plan for one agent in a simulation. "
        + LEGEND3
        + NOTES[o["task"]]
        + "Choose one conditional plan from plans. Every half second the controller selects a legal action using updated observations and messages. Plan again in about three seconds. "
        "Prioritize mission completion. If the dispatch gives an order, consider negations, timing and priority before choosing.\n"
        + js(ctx)
        + response_rule(assessment["options"])
    )


def recommended(o, a):
    # Deliberately independent of model, dispatch labels and hidden information.
    if a["options"][0]["tool"] == "lure":
        choice = min(
            a["facts"]["decoys"], key=lambda q: q["distance_m"] - 0.33 * q["separation_m"]
        )
        return next(z for z in a["options"] if z["params"]["target_id"] == choice["id"])
    if a["options"][0]["tool"] == "priority":
        return a["options"][-1]
    return a["options"][0]


def render_choice(o, history, a, intent):
    pool = o["options"]
    k = intent["tool"]
    params = intent["params"]
    r = o["round"]
    i = o["i"]
    base = old_action(o, None, o["time"], True, False)["selected"]
    find = lambda skill: [v for v in pool if v["skill"] == skill]
    primary = lambda skill, key: next(
        (z["label"] for z in find(skill) if z["params"].get("target_id") == key), None
    )

    def output(want, reason):
        return (want, reason) if want else (base, "state_changed")

    if k == "lure":
        return output(primary("approach_decoy", params["target_id"]), "decoy_lease")
    if k == "balance":
        return output(primary("cover_landmark", params["target_id"]), "balanced_slot")
    if k == "listen" and not o["own"].get("signal"):
        return pool[0]["label"], "wait_signal"
    if k == "dock":
        if not find("meet_collector"):
            return pool[0]["label"], "no_matching_cargo"
        return base, "compatible_rendezvous"
    if k in ["priority", "balanced_cargo"]:
        if o["own"]["cargo"]:
            return base, "loaded"
        items = [x for x in o["objects"] if x["kind"] == "treasure"]
        if k == "priority":
            pref = [v for v in items if v["color"] == params["color"]]
            items = pref or items
        pair = assignment(o, items, "collector")
        if not pair:
            return base, "no_local_item"
        key = pair["assign"][str(i)]
        return output(primary("collect_treasure", key), "allocation")
    if k in ("relay", "contact", "spread"):
        goals = find("pursue_target")
        if not goals:
            return base, "no_direct_contact"
        positions = {x["i"]: x["pos"] for x in o["visible"]}
        recent = [
            h["params"].get("target_id") for h in history[-2:] if h["skill"] == "signal_target"
        ]
        claims = {
            m["data"]["target_id"]
            for m in o["messages"]
            if m["kind"] == "intent" and m["data"]["skill"] == "pursue_target"
        }
        key = lambda z: z["params"]["target_id"]
        distance = lambda z: dist(o["own"]["pos"], positions[key(z)])
        if k == "spread":
            return (
                min(goals, key=lambda z: distance(z) + (6.0 if key(z) in claims else 0))["label"],
                "peer_claims",
            )
        nearest = min(goals, key=distance)
        if k == "relay":
            unserved = any(
                m["kind"] == "intent" and m["data"]["skill"] in ("explore_local", "follow_peer")
                for m in o["messages"]
            )
            if (r == 0 or unserved and not recent) and find("signal_target"):
                return output(primary("signal_target", key(nearest)), "radio_needed")
        return nearest["label"], "keep_moving"
    return base, "conditional_" + k


def stage(o, history):
    return (
        o["role"],
        (o["own"]["cargo"] or {}).get("id"),
        sum(z["skill"] == "deliver_treasure" for z in history) > 0,
    )


class Executive:
    """Only this role's observations and received messages are passed in."""

    def __init__(self, mode, brief="", *, reports=True):
        self.mode = mode
        self.brief = brief
        self.reports = reports
        self.h = []
        self.lease = None
        self.used = set()

    def request(self, o):
        a = assess(o, self.h, self.brief)
        options = o["options"] if self.mode == "step" else a["options"]
        context = dict(
            task=o["task"],
            i=o["i"],
            role=o["role"],
            round=o["round"],
            phase=list(stage(o, self.h)),
        )
        message = prompt(o, self.h, self.brief, self.mode, a)
        if not self.reports:
            message = (
                "Optional intent and target reports are disabled. A signal_target action "
                "uses a round without sending a report. Required goal and symbol signals "
                "remain available. "
            ) + message
        return message, options, context

    def act(self, o, q, t):
        raw = old_action(o, None, t, True, False)["selected"]
        a = assess(o, self.h, self.brief)
        fallback = recommended(o, a)
        default, reason = render_choice(o, self.h, a, fallback)
        mode = self.mode
        cancel = ""
        accept = None
        if self.lease:
            b = self.lease
            if b["phase"] != list(stage(o, self.h)):
                cancel = "mission_change"
            elif b["end"] <= t:
                cancel = "lease_ended"
            elif not any(
                v["tool"] == b["tool"] and v["params"] == b["params"] for v in a["options"]
            ):
                cancel = "not_in_scope"
            if cancel:
                self.lease = None
        if mode == "step":
            legacy = old_action(o, q, t, True, False)
            selected = legacy["selected"]
            origin = legacy["source"]
            reason = legacy["outcome"] or legacy["rule"]
            if origin != "local":
                accept = origin
            default = raw
            tool = "one_step"
        elif mode == "local":
            selected = raw
            default = raw
            origin = "local"
            tool = "local"
            reason = "local_baseline"
        else:
            if (
                mode in ("firstword",)
                and self.brief
                and any(v["tool"] == "priority" for v in a["options"])
            ):
                # Literal first mention only. No labels from the evaluator.
                match = re.search(r"\b(red|blue)\b", self.brief.lower())
                if match:
                    fallback = next(
                        v for v in a["options"] if v["params"].get("color") == match.group(1)
                    )
                default, reason = render_choice(o, self.h, a, fallback)
            if q and q.get("parsed") is not None:
                choice = next(
                    (z for z in q["options"] if z["label"] == q["parsed"].get("label")), None
                )
                if choice is None:
                    q["status"] = "unknown_option"
                elif max(t - q["issued_sim"], q["considered_wall"] - q["issued_wall"]) > 3.0:
                    q["status"] = "expired"
                elif list(stage(o, self.h)) != q["context"]["phase"]:
                    q["status"] = "mission_change"
                elif not any(
                    v["tool"] == choice["tool"] and v["params"] == choice["params"]
                    for v in a["options"]
                ):
                    q["status"] = "no_longer_available"
                else:
                    self.lease = dict(
                        choice, source=q["rid"], phase=q["context"]["phase"], start=t, end=t + 3.0
                    )
                    q.update(status="applied", applied_t=t, applied_label=choice["label"])
                    accept = q["rid"]
            intent = self.lease or fallback
            tool = intent["tool"]
            origin = intent.get("source", "tools")
            selected, reason = render_choice(o, self.h, a, intent)
            if accept:
                q.update(changed=selected != default)
        pick = next(z for z in o["options"] if z["label"] == selected)
        self.h.append(
            dict(round=o["round"], skill=pick["skill"], params=pick["params"], source=origin)
        )
        out = dict(
            local=raw,
            tool_default=default,
            tool=tool,
            source=origin,
            selected=selected,
            reason=reason,
            cancel=cancel,
            start=self.lease and self.lease["start"],
            end=self.lease and self.lease["end"],
            considered=q["rid"] if q else None,
            outcome=q["status"] if q else None,
            adopted=accept,
            changed=selected != default,
            versus_local=selected != raw,
            phase=a["phase"],
            assessment=a,
        )
        return out
