"""Isolated multimodal planning requests and redacted, replayable receipts."""
from concurrent.futures import ThreadPoolExecutor
import base64
import hashlib
import json
import os
import time

import cv2
import httpx
import numpy as np

from coordination import clean, horiz
from vision import REQUESTED

ENDPOINT = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
MODEL = "qwen3.7-flash"


def credentials():
    slots = [os.getenv(f"UAV{i}_VLM_API_KEY", "").strip() for i in range(8)]
    return tuple(k for k in slots if k) or tuple(filter(None, [os.getenv("DASHSCOPE_API_KEY")]))


def pack(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def make_packet(pilot, frame, offer, others, t, out):
    q = pilot.target or offer
    ref = f"u{pilot.i:03d}-t{round(t*1000):06d}"
    context = dict(
        aircraft=pilot.i,
        seconds=t,
        state=pilot.skill,
        position=frame["pos"],
        home=clean(pilot.home),
        last_decision=pilot.active_decision,
        seen=[
            dict(key=o["key"], location=clean(o["pos"]), confidence=o["confidence"])
            for o in sorted(frame["observations"], key=lambda o: -o["confidence"])[:12]
        ],
    )
    result = []
    for point in pilot.route:
        x, z = int(point[0] + 500), int(point[2] + 700)
        crop = np.s_[max(0, z - 42) : z + 42, max(0, x - 42) : x + 42]
        street = (pilot.survey.road[crop] | pilot.survey.walk[crop]).mean()
        result.append(
            dict(
                x=x - 500,
                z=z - 700,
                street_fraction=round(float(street), 3),
                distance=round(horiz(point, pilot.pos), 1),
            )
        )
    context["patrol_corners"] = result
    images = []

    def save_image(img, name):
        path = "requests/" + ref + name + ".jpg"
        ok, image = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 94])
        assert ok
        data = image.tobytes()
        (out / path).write_bytes(data)
        images.append((path, data))

    own = cv2.imread(str(out / frame["jpeg"]))
    save_image(cv2.resize(own, (512, 512), interpolation=cv2.INTER_AREA), "-camera")
    if q:
        context["contact"] = q.payload()
        context["contact"]["range_m"] = round(horiz(q.pos, pilot.pos), 1)
        context["contact"]["relation"] = "my follow" if pilot.target else "unassigned exclusive offer"
        if q.last == t and q.proof:
            camera, contact = q.proof
            view = own if camera == pilot.i else cv2.imread(str(out / others[camera]["jpeg"]))
            l, a, r, b = contact["box"]
            span = max(r - l, b - a, 10)
            cx, cy = (l + r) // 2, (a + b) // 2
            patch = view[max(0, cy - span) : cy + span, max(0, cx - span) : cx + span]
            save_image(cv2.resize(patch, (224, 224), interpolation=cv2.INTER_CUBIC), "-contact")
            context["contact"]["source_aircraft"] = camera
    if pilot.moving:
        task = (
            "In this Tokyo simulation each approved moving contact must be followed by one "
            "aircraft alone. Requested visual classes are "
            + ", ".join(REQUESTED)
            + ". A hat is a wide brim matching the shirt. Choose how to search while free. "
            "A preferred kind prioritizes the next unassigned match. Nearest permits either. "
        )
    else:
        task = (
            "Locate all stationary vehicles and pedestrians in your assigned Tokyo simulation "
            "sector. Consider blind spots, roads, sidewalks, occlusion and travel. Choose the next "
            "corner and circuit direction for closer independent observations. "
        )
    actions = ["patrol"]
    if pilot.target:
        actions = ["maintain", "release"]
        task += "Maintain a valid lock through temporary occlusion. Release a mistaken match. "
    elif q:
        actions = ["accept", "decline"]
        task += "Accept an eligible offer and approach it, or decline if evidence contradicts it. "
    if not q and pilot.moving:
        task += "Patrol authorizes automatic approach and follow of the next validated exclusive match. "
    prompt = (
        task + "First image is your camera. Second, when available, is the contact crop from "
        "the reporting aircraft. No ground-truth data. Frame axes: right east, down south. "
        "Patrol corners in order are NW, NE, SE, SW. Return one JSON object. "
        "Choose action from " + pack(actions) + ". Select corner integer 0,1,2,3, turn cw or ccw, "
        "policy nearest or person or vehicle. Use one of the exact English reasons 'cover streets', 'check blind spot', 'close distance', 'keep lock', 'weak evidence', 'inspect sidewalk'. "
        "Use keys action, corner, turn, policy, reason. Flight data " + pack(context)
    )
    if pilot.moving:
        prompt += (
            " Your JSON must follow this example schema exactly. The turn field is a string, "
            'even while maintaining a lock. Use "cw" for clockwise and "ccw" for counterclockwise. '
            "If a numeric turn is returned, 0 means cw and 1 means ccw. "
            + pack(
                dict(action=actions[0], corner=1, turn="cw", policy="nearest", reason="cover streets")
            )
        )
    return (
        dict(
            ref=ref,
            i=pilot.i,
            t=t,
            context=context,
            prompt=prompt,
            choices=actions,
            images=[dict(path=path, sha256=hashlib.sha256(data).hexdigest()) for path, data in images],
        ),
        images,
    )


class Planner:
    def __init__(self, out, workers, keys=None):
        self.keys = keys or credentials()
        if not self.keys:
            raise RuntimeError("Set DASHSCOPE_API_KEY or per-slot environment keys.")
        self.client = httpx.Client(
            trust_env=False, follow_redirects=False, timeout=httpx.Timeout(45.0, connect=8.0)
        )
        self.out = out
        self.pool = ThreadPoolExecutor(max_workers=workers)
        self.requests = (out / "requests.jsonl").open("x", encoding="utf8")
        self.receipts = (out / "receipts.jsonl").open("x", encoding="utf8")
        self.applied = (out / "applied.jsonl").open("x", encoding="utf8")

    def _send(self, packet, images):
        parts = [dict(type="text", text=packet["prompt"])]
        for _, data in images:
            parts.append(
                dict(
                    type="image_url",
                    image_url=dict(
                        url="data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
                    ),
                )
            )
        payload = dict(
            model=MODEL,
            messages=[dict(role="user", content=parts)],
            enable_thinking=False,
            temperature=0,
            max_tokens=192,
            response_format={"type": "json_object"},
        )
        slot = packet["i"] % len(self.keys)
        history = []
        for attempt in range(4):
            row = dict(
                ref=packet["ref"],
                i=packet["i"],
                t=packet["t"],
                attempt=attempt,
                slot=slot,
                model=MODEL,
                ok=False,
                wall_start=time.time(),
            )
            start = time.perf_counter()
            decision = None
            try:
                response = self.client.post(
                    ENDPOINT, json=payload, headers={"Authorization": "Bearer " + self.keys[slot]}
                )
                row["status"] = response.status_code
                if response.status_code != 200:
                    raise RuntimeError()
                body = response.json()
                reply = body["choices"][0]
                row.update(
                    id=body["id"],
                    model=body["model"],
                    usage=body.get("usage", {}),
                    finish=reply["finish_reason"],
                    text=reply["message"]["content"],
                )
                parsed = json.loads(row["text"])
                if str(parsed.get("turn")) in ("0", "1") and "numeric turn" in packet["prompt"]:
                    parsed["turn"] = ("cw", "ccw")[int(parsed["turn"])]
                if not (
                    row["text"].isascii()
                    and row["id"]
                    and row["finish"] == "stop"
                    and row["usage"]
                    and parsed["action"] in packet["choices"]
                    and parsed["turn"] in ("cw", "ccw")
                    and parsed["policy"] in ("nearest", "person", "vehicle")
                    and str(parsed["corner"]) in ("0", "1", "2", "3")
                ):
                    raise ValueError()
                decision = dict(
                    ref=packet["ref"],
                    action=parsed["action"],
                    policy=parsed["policy"],
                    turn=parsed["turn"],
                    corner=int(parsed["corner"]),
                )
                row["ok"] = True
            except Exception as exc:
                row["error"] = type(exc).__name__
            row["latency_s"] = round(time.perf_counter() - start, 4)
            history.append(row)
            if decision or row.get("status") in (401, 403):
                break
            if attempt < 3:
                time.sleep((attempt + 1) * 1.3)
        return history, decision

    def decide(self, planes, frames, proposals, t):
        jobs = []
        for plane, frame in zip(planes, frames):
            packet, images = make_packet(plane, frame, proposals.get(plane.i), frames, t, self.out)
            self.requests.write(pack(packet) + "\n")
            jobs.append(self.pool.submit(self._send, packet, images))
        self.requests.flush()
        result = {}
        for plane, job in zip(planes, jobs):
            history, decision = job.result()
            for row in history:
                self.receipts.write(pack(row) + "\n")
            self.receipts.flush()
            if decision:
                result[plane.i] = decision
        return result

    def close(self):
        self.pool.shutdown()
        self.client.close()
        self.keys = ()
        for log in (self.requests, self.receipts, self.applied):
            log.close()
