"""One policy per local observation, also used for the fixed game opponents."""
from math import dist


def policy(o):
    k = o["role"]
    i = o["i"]
    p = o["own"]["pos"]
    t = o["round"]
    pts = {v["id"]: v["pos"] for v in o["objects"]}
    peers = {v["i"]: v["pos"] for v in o["visible"]}
    options = o["options"]
    if not options:
        raise ValueError("terminal observation")

    def take(skill):
        return [q for q in options if q["skill"] == skill]

    def key(q):
        return q["params"].get("target_id")

    def location(q):
        if q["skill"] == "follow_peer":
            return next(
                m["data"]["pos"]
                for m in o["messages"]
                if m["kind"] == "target" and m["data"]["target_id"] == key(q)
            )
        return pts[key(q)] if key(q) in pts else peers[key(q)]

    def near(q):
        return dist(p, location(q))

    def choose(qs, cost=near):
        return min(qs, key=cost)["label"] if qs else "A"

    def direct(*skills):
        return next((x["label"] for s in skills for x in take(s)), "A")

    if k == "searcher":
        claims = {
            m["data"]["target_id"]
            for m in o["messages"]
            if m["kind"] == "intent" and m["sender"] < i and m["data"]["skill"] == "cover_landmark"
        }
        pool = [q for q in take("cover_landmark") if key(q) not in claims]
        return choose(pool)
    if k in ("leader", "pursuer"):
        if k == "leader" and t % 3 == 0 and take("signal_target"):
            return choose(take("signal_target"))
        if take("pursue_target"):
            return choose(take("pursue_target"))
        if take("follow_peer"):
            return choose(take("follow_peer"))
        return direct("return_in_bounds", "explore_local")
    if k in ("evader", "forager"):
        if take("return_in_bounds"):
            return direct("return_in_bounds")
        threats = take("evade_peer")
        if threats and (k == "evader" or min(map(near, threats)) < 14.0):
            return choose(threats)
        if k == "forager":
            return choose(
                take("seek_cover" if threats and min(map(near, threats)) < 27.0 else "seek_food")
            )
        return direct("explore_local")
    if k == "collector":
        if o["own"]["cargo"]:
            return (
                choose(take("deliver_treasure"))
                if take("deliver_treasure")
                else direct("explore_local")
            )
        rivals = {
            m["data"]["target_id"]
            for m in o["messages"]
            if m["kind"] == "intent"
            and m["sender"] < i
            and m["data"]["skill"] == "collect_treasure"
        }
        items = [q for q in take("collect_treasure") if key(q) not in rivals]
        return choose(items) if items else direct("explore_local")
    if k.endswith("_deposit"):
        return choose(take("meet_collector"))
    if k == "informed":
        if i == 0:
            return direct("approach_goal")
        return choose(take("approach_decoy"))
    if k == "adversary":
        if peers:
            return choose(
                take("infer_goal"), lambda q: min(dist(x, location(q)) for x in peers.values())
            )
        return direct("explore_local")
    return direct(
        "take_formation_slot",
        "signal_goal",
        "follow_signal",
        "encode_message",
        "decode_message",
        "guess_message",
    )
