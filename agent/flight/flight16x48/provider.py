"""Opt-in chat transport for simulation. Credentials stay in process memory."""
import base64
import json
import os
import re
import time

AIR = (
    "No contact in this sector.", "No recent alerts.", "No current observation.",
    "Direct sight", "Fresh peer report", "Lost sight", "Range closing",
    "Handover requested", "Partial cover", "Near boundary", "Route blocked",
    "Sparse return", "Need another view", "Several nearby peers", "Stale track"
)
GROUND = (
    "empty view", "short rear", "separate trunk", "long roof", "open cabin",
    "short hood", "high clearance", "open bed", "enclosed van", "door layout",
    "two decks", "luggage bays", "row of windows", "box body", "cooling unit",
    "flat platform", "raised sides", "tank", "lift", "articulated boom",
    "mixing drum", "ladder", "medical markings", "trailer", "long wheelbase",
    "low roof", "two doors", "roof light", "taxi markings", "brushes",
    "loading ramp", "serving window", "postal markings", "snow blade",
    "partial view", "body shape", "ambiguous outline"
)
AIR_SKILLS = {"search", "locate", "approach", "follow", "reacquire", "handoff",
              "patrol", "watch", "conceal", "evade", "break_contact", "escape_edge"}
AIR_TOOLS = {"scan_sector", "verify_view", "lead_point", "set_offset", "query_track",
             "share_load", "screen_route", "query_threat", "cover_route", "separation",
             "turn_exit", "edge_room"}

def model_name():
    value = os.environ.get("QWEN_MODEL") or "qwen3.7-flash"
    if not re.fullmatch(r"[a-zA-Z0-9_./:-]{1,96}", value):
        raise ValueError("Invalid model name")
    return value

def credentials_present():
    return bool(os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY"))

def prompt_contract(prompt):
    air = prompt.startswith("Closed Tokyo simulation.")
    field, choices = ("reason", AIR) if air else ("why", GROUND)
    return ("Respond with one JSON object in English, using only the requested fields. "
            "The following list overrides any example rationale. For " + field +
            " copy one exact English phrase from " + json.dumps(choices))

def _unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Repeated response field")
    return obj

def checked(text, air):
    # Decode first to catch escaped foreign-language strings and object keys.
    try:
        data = json.loads(text, object_pairs_hook=_unique_fields)
    except (ValueError, TypeError, RecursionError):
        return False
    if not isinstance(data, dict) or not json.dumps(data, ensure_ascii=False).isascii():
        return False
    if air:
        return (set(data) == {"skill", "tool", "turn", "radio", "focus", "reason"}
                and data["reason"] in AIR
                and isinstance(data["skill"], str) and data["skill"] in AIR_SKILLS
                and isinstance(data["tool"], str) and data["tool"] in AIR_TOOLS
                and type(data["turn"]) is int and data["turn"] in (-1, 0, 1)
                and data["radio"] in ("query", "report")
                and isinstance(data["focus"], str)
                and bool(re.fullmatch(r"(?:L\d+(?:,\s*L\d+)*)?", data["focus"])))
    if (set(data) != {"key", "code", "skill", "why"} or data["why"] not in GROUND
            or type(data["key"]) is not int or type(data["code"]) is not int):
        return False
    if data["skill"] == "scan":
        return data["key"] == data["code"] == 0 and data["why"] == "empty view"
    return (data["skill"] in ("verify", "follow") and data["key"] > 0
            and 1 <= data["code"] <= 38 and data["why"] != "empty view")

def measured_usage(raw):
    """Keep provider counts only. Missing metadata must not look like a zero-token call."""
    if not isinstance(raw, dict):
        return {}
    keys = ("prompt_tokens", "completion_tokens", "total_tokens")
    if any(type(raw.get(k)) is not int or raw[k] < 0 for k in keys):
        return {}
    counts = {k: raw[k] for k in keys}
    if counts["prompt_tokens"] + counts["completion_tokens"] != counts["total_tokens"]:
        return {}
    details = raw.get("prompt_tokens_details")
    if isinstance(details, dict):
        image = details.get("image_tokens")
        if type(image) is int and 0 <= image <= counts["prompt_tokens"]:
            counts["prompt_tokens_details"] = {"image_tokens": image}
    return counts

class Provider:
    def __init__(self):
        import httpx
        key = os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
        if not key:
            raise ValueError("Set QWEN_API_KEY or DASHSCOPE_API_KEY for --qwen")
        base = os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
        self.url = base.rstrip("/") + "/chat/completions"
        if not self.url.startswith("https://"):
            raise ValueError("QWEN_BASE_URL requires HTTPS")
        self.client = httpx.AsyncClient(headers={"Authorization": "Bearer " + key},
                                        follow_redirects=False, timeout=11.)
        self.model, self.slots = model_name(), 1

    async def ask(self, i, prompt, images, tokens=160, json_mode=True):
        start = time.perf_counter()
        system = prompt_contract(prompt)
        item = dict(model=self.model, ok=False, id="", text="", usage={}, status=0,
                    slot=0, error="transport_error", system=system)
        content = [{"type":"text", "text":prompt}]
        for jpeg in images:
            url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
            content.append({"type":"image_url", "image_url":{"url":url}})
        body = dict(model=self.model, max_tokens=tokens, temperature=0,
                    response_format={"type":"json_object"}, enable_thinking=False,
                    messages=[{"role":"system","content":system}, {"role":"user","content":content}])
        try:
            response = await self.client.post(self.url, json=body)
            item["status"] = response.status_code
            item["error"] = "http_error"
            if response.status_code == 200:
                item["error"] = "invalid_response"
                data = response.json()
                item["usage"] = measured_usage(data.get("usage"))
                choice = data["choices"][0]
                if choice.get("finish_reason") not in (None, "stop"):
                    item["error"] = "incomplete_response"
                    return dict(item, latency=time.perf_counter() - start)
                text = choice["message"]["content"]
                item["error"] = "invalid_english_contract"
                if (isinstance(text, str) and text.isascii()
                        and checked(text, prompt.startswith("Closed Tokyo simulation."))
                        and re.fullmatch(r"[A-Za-z0-9_.:-]+", data["id"])):
                    item.update(ok=True, text=json.dumps(json.loads(text)), id=data["id"], error=None, finish=choice.get("finish_reason") if choice.get("finish_reason") in ("stop","length") else None)
        except Exception:
            # Body, network errors and free-form responses never reach the trace.
            pass
        item["latency"] = time.perf_counter() - start
        return item

    async def close(self):
        await self.client.aclose()
