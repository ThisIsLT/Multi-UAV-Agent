"""Versioned response contract and optional recheck of now-obsolete actions."""
from .sky.dispatch import request as v1_request, action as v1_action


def request(o, memory):
    return v1_request(o, memory)


def action(o, q, t, guard=True, repair=False):
    m = v1_action(o, q, t, guard, repair)
    if not (guard and repair and m["changed"]):
        return m
    skill = {z["label"]: z["skill"] for z in o["options"]}
    contact = {"pursue_target", "follow_peer"}
    if (
        skill[m["selected"]] == "explore_local"
        and skill[m["local"]] in contact
        and not any(z["skill"] in contact for z in q["options"])
    ):
        for key in ("applied_t", "applied_label", "changed"):
            q.pop(key, None)
        q["status"] = "new_contact"
        m = v1_action(o, None, t, guard, repair)
        m.update(considered=q["rid"], outcome=q["status"])
    return m
