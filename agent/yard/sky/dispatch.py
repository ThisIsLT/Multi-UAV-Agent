"""Policy boundary. Decisions receive one local state and its own packet history."""
import math
from ..aero.local import policy
from ..aero.catalog import SKILLS
from ..core import js
from ..protocol import response_rule

ORDER = ("front", "right", "back", "left", "down")
LEGEND = "Coordinates increase east and south. "


def request(o, memory):
    # Deliberately identical text for the text-only and visual arms.
    doc = {z["skill"]: SKILLS[z["skill"]] for z in o["options"]}
    ctx = dict(state=o, skills=doc, last_actions=memory[-3:])
    return (
        "You control one agent in a simulation. "
        + LEGEND
        + "Choose one action from the current options. Respect task constraints and delivered messages. Do not invent targets or edit parameters.\n"
        + js(ctx)
        + response_rule(o["options"])
    )


def recollect(o, item, rid):
    return dict(
        round=o["round"], skill=item["skill"], params=item["params"], source=rid or "local"
    )


def translate(o, q, t):
    if not q or not q.get("parsed"):
        return None
    if max(t - q["issued_sim"], q["considered_wall"] - q["issued_wall"]) > 3.0:
        q["status"] = "expired"
        return None
    label = q["parsed"].get("label")
    original = next((z for z in q["options"] if z["label"] == label), None)
    if original is None:
        q["status"] = "unknown_option"
        return None
    match = next(
        (
            z
            for z in o["options"]
            if z["skill"] == original["skill"] and z["params"] == original["params"]
        ),
        None,
    )
    if match is None:
        q["status"] = "no_longer_available"
    return match


def action(o, q, t, guard=True, repair=False):
    """Map the old skill+parameters back to the current legal set, never reuse a stale letter."""
    choices = o["options"]
    label = policy(o)
    base = next(x for x in choices if x["label"] == label)
    now = translate(o, q, t)
    rule = "default"
    if guard and o["role"].endswith("_deposit"):
        color = o["role"].split("_")[0]
        if any(
            z["cargo"]
            and z["cargo"]["color"] == color
            and math.dist(z["pos"], o["own"]["pos"]) <= 6.5
            for z in o["visible"]
        ):
            base = next(x for x in choices if x["skill"] == "hold_position")
            rule = "wait_for_cargo"
    if guard and now:
        reject = None
        if rule == "wait_for_cargo" and now != base:
            reject = "rendezvous_guard"
        elif now["skill"] == "hold_position" and base["skill"] != "hold_position":
            reject = "idle_guard"
        elif now["skill"] == "cover_landmark" and now != base and o["messages"]:
            reject = "claim_guard"
        elif (
            now["skill"] in ("collect_treasure", "deliver_treasure", "meet_collector")
            and now["skill"] != base["skill"]
        ):
            reject = "cargo_guard"
        if repair and not reject:
            # A collector can see a treasure for which a lower-numbered
            # collector has already delivered a claim. Only use the inbox.
            if now["skill"] == "collect_treasure" and now != base:
                if any(
                    m["kind"] == "intent"
                    and m["sender"] < o["i"]
                    and m["data"]["skill"] == "collect_treasure"
                    and m["data"]["target_id"] == now["params"]["target_id"]
                    for m in o["messages"]
                ):
                    reject = "delivered_claim"
            if (
                now["skill"] == "signal_target"
                and base["skill"] == "pursue_target"
                and o["round"] % 3
            ):
                reject = "report_window"
            if now["skill"] == "explore_local" and base["skill"] in (
                "take_formation_slot",
                "follow_signal",
                "deliver_treasure",
                "collect_treasure",
                "meet_collector",
            ):
                reject = "assigned_task"
        if reject:
            q["status"] = reject
            now = None
    if now:
        q.update(status="applied", applied_t=t, applied_label=now["label"], changed=now != base)
    src = q["rid"] if now else None
    result = now if now else base
    return dict(
        selected=result["label"],
        source=src or "local",
        local=base["label"],
        rule=rule,
        changed=result != base,
        considered=q["rid"] if q else None,
        outcome=q["status"] if q else None,
    )
