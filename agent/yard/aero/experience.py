"""Optional skill experience. Provides no model scores and never sees future rewards."""
from collections import defaultdict
from statistics import mean
from math import isfinite
import json, re


def _tokenize(observation):
    # Local observation only. Do not feed a shared audit row to this function.
    s = json.dumps(observation, sort_keys=True, ensure_ascii=False, separators=(",", ":")).lower()
    return frozenset(re.findall(r"[a-z0-9_]+", s))


def _similar(a, b):
    return len(a & b) / max(1, len(a | b))


def corrected_choice(options, base_label, advantages, token_logprobs=None, beta=0.8, enabled=True):
    """Optional reranking given provider first-token top alternatives or None.

    token_logprobs must be the raw first-token top_logprobs array. Do not pass
    JSON object completion logs, a local score prior, or generated label text.
    """
    labels = {x["label"]: x["skill"] for x in options}
    if base_label not in labels:
        raise ValueError("illegal input action")
    result = dict(label=base_label, base_label=base_label, mode="unaltered", changed=False)
    if not enabled:
        return dict(result, reason="disabled")
    if not token_logprobs:
        return dict(result, reason="no_first_token_logprobs")
    if not isinstance(token_logprobs, list) or len(token_logprobs) > 20:
        raise ValueError("expected top-20 or fewer")
    raw = {}
    for row in token_logprobs:
        k = row["token"]
        v = row["logprob"]
        if (
            not isinstance(k, str)
            or k in raw
            or type(v) not in (float, int)
            or not isfinite(v)
            or v > 0.0
        ):
            raise ValueError("invalid provider alternatives")
        raw[k] = v
    known = {k: raw[k] for k in labels if k in raw}
    if not known:
        return dict(result, reason="no_label_scores")
    top = max(known, key=known.get)
    result.update(label=top, base_label=top)
    if not any(advantages.values()):
        return dict(result, reason="no_advantage")
    delta = {k: beta * advantages.get(skill, 0.0) for k, skill in labels.items()}
    if not all(isfinite(v) for v in delta.values()):
        raise ValueError("non-finite correction")
    adjusted = {k: v + delta[k] for k, v in known.items()}
    winner = max(adjusted, key=adjusted.get)
    missing = labels.keys() - known.keys()
    if missing:
        if len(raw) != 20:
            return dict(result, reason="missing_bound")
        bound = min(raw.values()) + max(delta[k] for k in missing)
        if adjusted[winner] <= bound:
            return dict(result, reason="ambiguous_bound")
    return dict(
        result,
        label=winner,
        mode="provider_corrected",
        changed=winner != top,
        reason="bounded" if missing else "all_observed",
    )


class RoleMemory:
    """Call record() once after *all* bodies chose and the shared step finished."""

    def __init__(self, enabled=True, gamma=0.95, beta=0.8, limit=32):
        if not (0.0 <= gamma <= 1 and isfinite(beta) and 1 <= limit <= 32):
            raise ValueError("bad memory config")
        self.enabled = enabled
        self.gamma = gamma
        self.beta = beta
        self.limit = limit
        self.records = defaultdict(list)
        self.active = {}
        self.serial = 0
        self.expected = 0
        self.task = None

    def feedback(self, obs):
        if not self.enabled:
            return dict(retrieved=0, advantages={}, mean_return=None)
        key = obs["task"], obs["role"]
        tokens = _tokenize(obs)
        rows = self.records.get(key, ())
        batch = sorted(
            rows, key=lambda r: (_similar(tokens, r["tokens"]), r["serial"]), reverse=True
        )[: self.limit]
        if not batch:
            return dict(retrieved=0, advantages={}, mean_return=None)
        overall = mean(q["value"] for q in batch)
        scores = defaultdict(list)
        for q in batch:
            scores[q["skill"]].append(q["value"])
        return dict(
            retrieved=len(batch),
            advantages={k: mean(v) - overall for k, v in scores.items()},
            mean_return=overall,
        )

    def choose(self, obs, base_label, token_logprobs=None):
        hints = self.feedback(obs)
        picked = corrected_choice(
            obs["options"],
            base_label,
            hints["advantages"],
            token_logprobs,
            self.beta,
            self.enabled,
        )
        return dict(picked, **hints)

    def record(self, local, step):
        if not self.enabled:
            return
        if not local:
            raise ValueError("no local bodies")
        if step["round"] != self.expected + 1:
            raise ValueError("non-consecutive feedback")
        task = next(iter(local.values()))["task"]
        if self.task not in (None, task):
            raise ValueError("mixed task")
        if set(local) != {v["i"] for v in step["decisions"] if not v["fixed"]}:
            raise ValueError("bad body scope")
        for i, obs in local.items():
            a = step["decisions"][i]
            if (obs["task"], obs["round"], obs["role"], obs["i"]) != (
                task,
                self.expected,
                a["role"],
                a["i"],
            ):
                raise ValueError("feedback misaligned")
            if not isfinite(step["rewards"][i]):
                raise ValueError("invalid reward")
        self.task = task
        for i, obs in local.items():
            a = step["decisions"][i]
            value = step["rewards"][i]
            live = self.active.setdefault(i, [])
            for row in live:
                row["factor"] *= self.gamma
                row["value"] += row["factor"] * value
            if a["valid"]:
                self.serial += 1
                row = dict(
                    tokens=_tokenize(obs),
                    skill=a["skill"],
                    serial=self.serial,
                    factor=1.0,
                    value=value,
                )
                self.records[(task, obs["role"])].append(row)
                live.append(row)
        self.expected += 1
        if step["done"]:
            self.finish()

    def finish(self):
        """Explicit segment end for cancellation. Accumulated records remain retrievable."""
        self.active = {}
        self.expected = 0
        self.task = None
