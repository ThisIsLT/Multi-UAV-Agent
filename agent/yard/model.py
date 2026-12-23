"""Optional English Qwen text adapter. The offline runner never creates it."""

from http.client import HTTPSConnection, HTTPException
import json
import os
import re

from .core import js
from .protocol import reasons_for


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate fields")
    return result


def parse_response(text, options):
    """Never archive malformed responses or provider diagnostics."""
    try:
        answer = json.loads(text, object_pairs_hook=_unique_fields)
    except (TypeError, ValueError, RecursionError):
        return None
    if not isinstance(answer, dict) or set(answer) != {"label", "why"}:
        return None
    label = answer["label"]
    if not isinstance(label, str) or answer["why"] not in reasons_for(options).get(label, ()):
        return None
    return answer


def measured_usage(raw):
    """Preserve only complete, internally consistent provider counts."""
    keys = ("prompt_tokens", "completion_tokens", "total_tokens")
    if not isinstance(raw, dict) or any(type(raw.get(k)) is not int or raw[k] < 0 for k in keys):
        return {}
    if raw["prompt_tokens"] + raw["completion_tokens"] != raw["total_tokens"]:
        return {}
    return {k: raw[k] for k in keys}


class Qwen:
    def __init__(self):
        self._key = os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
        self.model = os.getenv("QWEN_MODEL")
        if not self._key or not self.model:
            raise ValueError("Set QWEN_API_KEY and QWEN_MODEL for online planning.")
        if not re.fullmatch(r"qwen[A-Za-z0-9._-]*", self.model):
            raise ValueError("Set QWEN_MODEL to a Qwen model identifier.")

    def __call__(self, prompt, options):
        body = js(
            dict(
                model=self.model,
                messages=[dict(role="user", content=prompt)],
                temperature=0,
                max_tokens=128,
                enable_thinking=False,
                response_format={"type": "json_object"},
            )
        )
        conn = HTTPSConnection("dashscope.aliyuncs.com", timeout=2.8)
        try:
            conn.request(
                "POST",
                "/compatible-mode/v1/chat/completions",
                body,
                {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self._key}",
                },
            )
            response = conn.getresponse()
            if response.status != 200:
                return dict(status=f"http_{response.status}", parsed=None)
            data = json.loads(response.read(1_000_000))
            choice = data["choices"][0]
            tokens = measured_usage(data.get("usage"))
            if choice.get("finish_reason") not in (None, "stop"):
                return dict(status="incomplete_response", parsed=None, usage=tokens)
            raw = choice["message"]["content"]
            answer = parse_response(raw, options)
            if answer and self._key in answer["why"]:
                answer = None
            return dict(
                status="pending" if answer else "invalid_answer", parsed=answer, usage=tokens
            )
        except TimeoutError:
            return dict(status="timeout", parsed=None)
        except (
            OSError,
            HTTPException,
            ValueError,
            TypeError,
            LookupError,
            AttributeError,
            RecursionError,
        ):
            return dict(status="provider_error", parsed=None)
        finally:
            conn.close()
