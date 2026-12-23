"""Stable JSON encoding for prompts and evidence records."""
import json


def js(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
