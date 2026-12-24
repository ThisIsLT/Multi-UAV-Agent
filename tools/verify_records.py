"""Offline integrity checks for the three published flight records.

Run python tools/verify_records.py from a checkout. No JavaScript is executed.
Checks the public record, including the references to camera files. The original
sensor files are not included and cannot be authenticated by this check.
"""
import base64
import gzip
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


# Pilots, camera ticks, pose samples, requests, adoptions, function entries,
# images sent, token sum, image tokens, SHA-256 of the ordered payload digests.
RUNS = {
    "air": (32, 750, 3001, 469, 406, 406, 1005, 2411257, 1487874,
            "6f936fc0e73ace2628a3ceacc2bc864763de98cdaf45ef0d08369fdd0af0bb2d"),
    "static": (64, 121, 121, 192, 192, 31232, 192, 188532, 49536,
               "c1f0429aa945aa1ac805293e7af1cdb95d62ddece0d94047f0bc40c3c89d845f"),
    "moving": (128, 151, 151, 384, 384, 110178, 624, 417998, 114912,
               "3cc2592aa0f7531598f62a3adc09dabfb7250dfd952911f19e93f03de1a31a4c"),
}
PRIVATE = re.compile(
    rb'sk-[a-z0-9_-]{16,}|gh[pours]_[a-z0-9]{25,}|ltai[a-z0-9]{15}|api[_-]?key|'
    rb'bearer\s+[\w.-]+|private key-----|chatcmpl-|data:image/|https?://|'
    rb'[a-z]:[\\/]|/(?:users|home|tmp)/|\\u[0-9a-f]{4}|'
    rb'"(?:access_token|authorization|request_id|mask|mask_sha256|ground_truth|truth_id)"\s*:'
)
SHA = re.compile("[0-9a-f]{64}")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read_blob(directory, name, hashes):
    wrapper = (directory / (name + ".js")).read_bytes().strip()
    head = ('window.flightBlob("' + name + '","').encode("ascii")
    check(wrapper.startswith(head) and wrapper.endswith(b'")'), name + ": bad wrapper")
    data = gzip.decompress(base64.b64decode(wrapper[len(head):-2], validate=True))
    check(data.isascii() and not PRIVATE.search(data.lower()), name + ": check private fields or paths")
    hashes[name + ".js"] = hashlib.sha256(data).digest()
    return json.loads(data)


def check_requests(mode, i, pilot, counts):
    air = mode == "air"
    index = defaultdict(list)
    for rid, q in pilot["plans"].items():
        t = q["t"]
        k = round(t * (5 if air else 2.5))
        check(rid == q["id"] and k / (5 if air else 2.5) == t and 0 <= k < len(pilot["rows"]),
              "request time or identifier")
        row = pilot["rows"][k]
        index[t, "issued"].append(rid)
        counts["requests"] += 1
        if air:
            check(re.fullmatch(f"U{i:02}-Q[0-9]{{3}}", rid) and q["system"] and
                  f"You are U{i:02}." in q["prompt"] and ("Orange search team." in q["prompt"]) == (i < 8),
                  "aircraft role")
            check(q["options"] == [tr["key"] for tr in row["memory"]["tracks"][:16]],
                  "request options differ from onboard memory")
            check(q["frames"] == [v["frame"] for v in row["sense"]["views"]], "request exposure")
            paths = ["frames/" + f + ".jpg" for f in q["frames"]]
            if len(q["images"]) == 3:
                paths.append("requests/" + rid + "-crop.jpg")
                check(q["images"][2]["source"] in q["frames"], "crop source")
            end = q["end"]
            check(t <= end < 150 and round(end * 5) / 5 == end, "return time")
            index[end, "returned"].append(rid)
            adopted = q["outcome"] == "adopted"
            check(q["applied"] == (end if adopted else None), "activation time")
            receipts = [q["receipts"]]
            check(receipts[0]["ok"] == (adopted or q["outcome"] == "track_expired"), "receipt outcome")
            counts[q["outcome"]] += 1
        else:
            c = q["context"]
            cmd = q["command"]
            check(rid.startswith(f"u{i:03}-t") and q["system"] is None and q["prompt"] and
                  c["aircraft"] == cmd["i"] == i and c["seconds"] == cmd["t"] == q["applied"] == t,
                  "ground aircraft or command time")
            check(cmd["ref"] == rid and cmd["action"] in q["choices"] and
                  c["position"] == row["sense"]["pos"] and c["state"] == row["exec"]["skill"],
                  "planner context or choice")
            paths = ["requests/" + rid + "-camera.jpg"]
            if len(q["images"]) == 2:
                paths.append("requests/" + rid + "-contact.jpg")
            receipts = q["receipts"]
            check(receipts[-1]["ok"] and sum(r["ok"] for r in receipts) == 1, "retry history")
        check([v["path"] for v in q["images"]] == paths and
              all(SHA.fullmatch(v["sha256"]) for v in q["images"]), "image references")
        counts["images"] += len(paths)
        for r in receipts:
            check(r["model"] == "qwen3.7-flash" and r["latency" if air else "latency_s"] >= 0,
                  "model or latency")
            if r.get("usage"):
                u = r["usage"]
                check(u["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"], "token sum")
                counts["tokens"] += u["total_tokens"]
                counts["image_tokens"] += u["prompt_tokens_details"]["image_tokens"]
            counts["receipts"] += 1
        if q["applied"] is not None:
            check(q["answer"] and receipts[-1]["ok"], "adoption without a valid response")
            index[q["applied"], "applied"].append(rid)
            counts["adopted_count"] += 1
    check(any(key[1] == "applied" for key in index), "no adopted decision for aircraft")
    return index


def radio_index(wire):
    sent, received = defaultdict(list), defaultdict(list)
    counts = Counter()
    for seq in range(1, len(wire) + 1):
        packet = wire[str(seq)]
        t, i = packet["t"], packet["i"]
        targets = packet["targets"]
        check(seq == packet["seq"] and i in range(32) and 0 <= t < 150 and t == round(t * 5) / 5,
              "radio packet identity or time")
        check(targets and len(set(targets)) == len(targets) and
              all(0 <= j < 32 and (i < 8) == (j < 8) and i != j for j in targets), "radio boundary")
        sent[i, t].append(seq)
        arrival = packet["delivered"]
        if t == 149.8:
            check(arrival is None and not packet["recipients"], "pending radio packet")
        else:
            check(arrival == round(t + 0.2, 1) and t < packet["at"] <= arrival and
                  targets == packet["recipients"], "delivery time or recipients")
            for j in targets:
                received[j, arrival].append(seq)
        counts[packet["kind"]] += 1
        if packet["kind"] == "reply":
            origin = wire[str(packet["data"]["query"])]
            check(origin["kind"] == "query" and targets == [origin["i"]] and
                  i in origin["recipients"] and origin["delivered"] == t, "reply without a query")
            ref = packet["data"]["ref"]
            if ref:
                report = wire[str(ref)]
                check(report["kind"] in ("report", "alert") and report["i"] == i and
                      report["t"] == t, "invalid reply reference")
    check(len(wire) == 29581 and counts["query"] == 764 and counts["reply"] == 1483 and
          sum(map(len, received.values())) == 488716, "radio totals")
    return sent, received


def check_air(load, scene, counts):
    wire = load("wire")
    sent, received = radio_index(wire)
    found = {f["i"]: f["t"] for f in scene["found"]}
    check(len(found) == 2 and all(abs(f["t"] - f["start"] - 5) < 1e-6 and
          f["i"] in range(8, 32) and f["first"] in range(8) and f["observers"]
          for f in scene["found"]), "retirement events")
    evidence, references = set(), set()
    for i in range(32):
        pilot = load(i)
        index = check_requests("air", i, pilot, counts)
        check(len(pilot["rows"]) == 750, "aircraft row count")
        peers = {}
        active = None
        roles = ({"search", "approach", "follow", "locate", "reacquire", "handoff"} if i < 8
                 else {"patrol", "watch", "evade", "conceal", "stop"})
        for k, row in enumerate(pilot["rows"]):
            t = k / 5
            p = scene["p"][4 * k][i]
            m, c, a = row["memory"], row["comm"], row["exec"]
            frozen = found.get(i, 151) <= t
            check(a["i"] == i and a["t"] == t and a["skill"] in roles and a["text"], "action or role")
            check(m["source"] == "reconstructed" and m["frozen"] == bool(p[7]) == frozen and
                  (a["skill"] == "stop") == frozen, "retirement state")
            views = row["sense"]["views"]
            check(len(views) == 2, "missing air view")
            for v, cam, lens in zip(views, ("front", "down"), "FD"):
                check(v["i"] == i and v["t"] == t and v["cam"] == cam and
                      v["frame"] == f"U{i:02}-{lens}{k:05}" and math.dist(v["pos"], p[:3]) < 0.4,
                      "camera frame, clock or pose")
                counts["detections"] += len(v["detections"])
                evidence.update((i, v["frame"], tuple(o["xyz"])) for o in v["detections"])
            for o in row["sense"]["own"]:
                check((i, o["frame"], tuple(o["xyz"])) in evidence, "unobserved onboard point")
            check(c["sent"] == sent[i, t] and c["received"] == received[i, t], "radio inbox or outbox")
            for seq in c["received"]:
                packet = wire[str(seq)]
                if packet["kind"] == "state":
                    peers[str(packet["i"])] = seq
            check(peers == m["peers"], "peer state differs from inbox")
            check(all(s in c["received"] and wire[str(s)]["kind"] == "query"
                      for s in c.get("queries", [])), "query without delivery")
            for tr in m["tracks"]:
                references.add((tr["source"], tr["frame"], tuple(tr["p"])))
                check(tr["t"] == int(tr["frame"][5:]) / 5 <= t, "track exposure time")
                if tr["seq"]:
                    report = wire[str(tr["seq"])]
                    check(report["i"] == tr["source"] and i in report["recipients"] and
                          report["delivered"] <= t and any(it["frame"] == tr["frame"] and
                          it["xyz"] == tr["p"] for it in report["data"]["items"]), "unreceived observation")
                    counts["remote"] += 1
                else:
                    check(tr["source"] == i, "local observation source")
                if not frozen:
                    pred = [x + min(tr["age"], 2.25) * v for x, v in zip(tr["p"], tr["v"])]
                    check(abs(tr["age"] - t + tr["t"]) < 1e-6 and math.dist(pred, tr["x"]) < .0004 and
                          abs(math.dist(tr["x"], p[:3]) - tr["d"]) < .0003, "track extrapolation")
            plan = row["plan"]
            check(all(plan[key] == index[t, key] for key in ("issued", "returned", "applied")),
                  "request lifecycle")
            if plan["applied"]:
                active = plan["applied"][0]
            check(plan["active"] == a["rid"] == (None if frozen else active), "active decision")
            check(plan["applied"] == [call["rid"] for call in row["calls"]], "tool adoption")
            for call in row["calls"]:
                check(call["i"] == i and call["t"] == t and call["args"] and call["result"] and
                      call["tool"] and call["skill"], "air tool record")
            counts["calls"] += len(row["calls"])
    check(references <= evidence and counts["remote"] == 42596 and counts["detections"] == 4681,
          "air evidence coverage")
    check((counts["track_expired"], counts["invalid_english_contract"], counts["transport_error"])
          == (2, 55, 6), "unapplied decisions")


def check_ground(mode, load, scene, counts):
    n, ticks = RUNS[mode][:2]
    events = load("wire")["events"]
    memory = load("memory")
    check(memory["hz"] == 2.5 and memory["columns"] ==
          "k last_k x y z vx vy vz key hits support owner sources vote weight".split(), "ledger fields")
    timeline(memory["wall"], ticks, 2)
    event_ids, by_time, reports, updates = (defaultdict(list) for _ in range(4))
    for seq, ev in enumerate(events):
        t = ev["t"]
        check(ev["seq"] == seq and ev["i"] in range(n) and 0 <= t <= (ticks - 1) / 2.5 and
              round(2.5 * t) / 2.5 == t, "ledger event time or identity")
        event_ids[t, ev["i"]].append(seq)
        by_time[t].append(ev)
    for track, history in memory["tracks"].items():
        previous = -1
        for u in history["updates"]:
            check(len(u) == 15 and previous < u[0] < ticks, "ledger time order")
            previous = u[0]
            updates[u[0]].append((int(track), u))
    totals = {}
    for i in range(n):
        pilot = load(i)
        index = check_requests(mode, i, pilot, counts)
        check(len(pilot["rows"]) == ticks and [q["t"] for q in pilot["plans"].values()] == [0, 20, 40],
              "ground camera or planning cadence")
        active = None
        for k, row in enumerate(pilot["rows"]):
            t = k / 2.5
            s, m, c, a, plan = (row[key] for key in ("sense", "memory", "comm", "exec", "plan"))
            p = scene["p"][k][i]
            stem = f"frames/t{k:04}/u{i:03}"
            check(s["k"] == k == s["frame"] and s["t"] == t and s["pos"] == p[:3] and
                  s["jpeg"] == stem + ".jpg" and s["depth"] == stem + ".depth.zst" and
                  SHA.fullmatch(s["sha256"]) and SHA.fullmatch(s["depth_sha256"]), "ground exposure")
            check(p[4] == a["skill"] and (mode == "moving" or a["skill"] == "search"), "ground role")
            ids = [o["track"] for o in s["observations"]]
            for o in s["observations"]:
                reports[k].append((i, o))
            counts["detections"] += len(ids)
            check(m["reported"] == ids == c["reports"] and m["focus"] == a["track"] and
                  m["next"] == a["next_track"] and m["from_peers"] == c["peer_reports"], "contact logs")
            check(not c["sent"] and not c["received"] and c["events"] == event_ids[t, i], "ledger links")
            sizes = (m["total"], m["updated"])
            check(totals.setdefault(k, sizes) == sizes, "inconsistent fleet totals")
            check(plan["before"] == a["decision"] == active and
                  plan["issued"] == plan["applied"] == index[t, "issued"] == index[t, "applied"],
                  "ground planning timeline")
            if plan["issued"]:
                active = plan["issued"][0]
            check(a["control"] == plan["active"] == active, "ground command")
            calls = row["calls"]
            check(all(f["source"] in ("logged", "replayed", "derived") and "args" in f and
                      "result" in f for f in calls), "function provenance")
            check([f["name"] for f in calls[:2]] == ["vision.detect", "Contacts.update"] and
                  calls[1]["result"]["reported"] == ids, "perception and contact functions")
            for name in ("Planner.decide", "Pilot.plan"):
                check([f["args"]["ref"] for f in calls if f["name"] == name] == plan["applied"],
                      "planning function links")
            counts["calls"] += len(calls)
            if k + 1 < ticks:
                after = pilot["rows"][k + 1]["exec"]
                check(a["next_pos"] == scene["p"][k + 1][i][:3] == calls[-1]["result"]["next"]
                      and a["next_track"] == after["track"] and a["next_skill"] == after["skill"],
                      "next state")
            else:
                check(a["next_pos"] is None and not a["candidates"], "action after last exposure")
    check_ledger(mode, memory, updates, reports, by_time, totals)
    expected = (2384, 68741, 70182, 0) if mode == "static" else (3123, 62566, 74671, 208)
    check((len(memory["tracks"]), sum(map(len, updates.values())), counts["detections"],
           len(events)) == expected, "ground record totals")


def check_ledger(mode, memory, updates, reports, by_time, totals):
    votes = defaultdict(Counter)
    owners, previous = {}, {}
    for k in range(RUNS[mode][1]):
        sources = defaultdict(dict)
        for i, o in reports[k]:
            sources[o["track"]][i] = o
        changed = set(sources)
        entries = dict(updates[k])
        for event in by_time[k / 2.5]:
            j = event["track"]
            changed.add(j)
            if event["event"] == "claim":
                check(owners.get(j) is None and event["source"] == entries[j][12][0], "invalid claim")
                owners[j] = event["i"]
            else:
                check(event["event"] == "release" and owners.get(j) == event["i"], "invalid release")
                del owners[j]
        check(changed == entries.keys(), "ledger change without observation or event")
        for j, u in entries.items():
            check(owners.get(j) == u[11], "ledger ownership")
            if j in sources:
                check(u[1] == k and sorted(sources[j]) == sorted(u[12]), "observation sources")
                ordered = [sources[j][i] for i in u[12]]
                strongest = max(o["confidence"] for o in ordered)
                check(ordered[0]["confidence"] == strongest and ordered[0]["key"] == u[13] and
                      max(.08, strongest) == u[14], "strongest observation vote")
                votes[j][u[13]] += u[14]
                top, weight = votes[j].most_common(1)[0]
                check(top == u[8] and round(weight / sum(votes[j].values()), 3) == u[10] and
                      u[9] == (previous[j][9] + 1 if j in previous else 1), "class votes or hit count")
                for axis in range(3):
                    mean = sum(o["pos"][axis] for o in ordered) / len(ordered)
                    check(abs(mean - u[2 + axis]) < .000051, "fused contact position")
            else:
                check(u[1:11] == previous[j][1:11] and u[12:] == [[], None, 0], "ownership-only update")
            previous[j] = u
        check(totals[k] == (len(previous), len(sources)), "ledger totals")


def timeline(samples, count, width):
    check(len(samples) == count and all(len(z) == width and min(z) >= 0 for z in samples)
          and all(a[-1] < b[-1] for a, b in zip(samples, samples[1:])), "wall clock")


def main(root: Path):
    directory = root / "data" / "records"
    expected = set()
    for mode, spec in RUNS.items():
        n, ticks, samples = spec[:3]
        keys = ["map", "wire"] + list(map(str, range(n)))
        if mode != "air":
            keys.append("memory")
        expected.update(f"{mode}-{key}.js" for key in keys)
        hashes = {}

        def load(key):
            return read_blob(directory, f"{mode}-{key}", hashes)

        counts = Counter()
        scene = load("map")
        check(len(scene["p"]) == samples and all(len(row) == n for row in scene["p"]),
              mode + ": map dimensions")
        check(all(len(p) == (8 if mode == "air" else 5) and all(map(math.isfinite, p[:4]))
                  for row in scene["p"] for p in row), mode + ": pose format")
        if mode == "air":
            timeline(scene["wall"], ticks, 3)
            check_air(load, scene, counts)
        else:
            check_ground(mode, load, scene, counts)
        check(tuple(counts[k] for k in ("requests", "adopted_count", "calls", "images", "tokens",
              "image_tokens")) == spec[3:-1], mode + ": request, tool or token counts")
        check(counts["receipts"] == counts["requests"] + (0 if mode == "air" else 2),
              mode + ": receipt count")
        digest = hashlib.sha256(b"".join(hashes[name] for name in sorted(hashes))).hexdigest()
        check(digest == spec[-1], mode + ": decoded record differs from published release")
        print(f"{mode}: {n} aircraft, {n * ticks} pilot rows, {counts['requests']} requests, "
              f"{counts['adopted_count']} applied, {counts['calls']} function entries verified")
    check({p.name for p in directory.glob("*.js")} == expected, "unexpected record file set")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
