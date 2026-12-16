"""Runs the checks on one reply: shape, role limit, duplicates, quote-lock, apology markers, score.

evaluate() never trusts a number or a verdict from the reply. It keeps an attack only when its quote is in the text
that was attacked, and computes the score in risk.py.
"""
from __future__ import annotations

from . import risk
from .draftlock import check_text
from .quotelock import normalize
from .schema import (APOLOGY_MARKERS, MAX_ATTACKS_PER_ROLE, REWRITE_MAX_CHARS, ROLES, SchemaError, parse_reply,
                     validate_attack, validate_marker)

def evaluate(text: str, reply: dict, apology: bool) -> dict:
    """reply comes from schema.parse_reply. Returns a plain dict the report and tests read."""
    accepted, dropped, per_role, seen = [], [], {r: 0 for r in ROLES}, set()
    for raw in reply["attacks"]:
        try:
            a = validate_attack(raw)
        except SchemaError as e:
            dropped.append({"role": raw.get("role", "?") if isinstance(raw, dict) else "?", "quote": _q(raw), "reason": str(e)})
            continue
        per_role[a["role"]] += 1
        if per_role[a["role"]] > MAX_ATTACKS_PER_ROLE:
            dropped.append({"role": a["role"], "quote": a["quote"], "reason": "over_role_limit"})
            continue
        ok, reason = check_text(a["quote"], text)
        if not ok:
            dropped.append({"role": a["role"], "quote": a["quote"], "reason": reason})
            continue
        key = (a["role"], normalize(a["quote"]))
        if key in seen:
            dropped.append({"role": a["role"], "quote": a["quote"], "reason": "duplicate_attack"})
            continue
        seen.add(key)
        accepted.append(a)
    order = list(ROLES)
    accepted.sort(key=lambda a: order.index(a["role"]))  # stable: keeps the reply's order inside a role
    out = {
        "score": risk.score(accepted),
        "score_cap": risk.SCORE_CAP,
        "uncapped_sum": sum(a["severity"] for a in accepted),
        "role_scores": risk.role_scores(accepted, ROLES),
        "accepted": accepted,
        "dropped": dropped,
        "ignored_fields": reply["ignored_fields"],
        "apology": None,
    }
    if apology:
        out["apology"] = evaluate_markers(text, reply["apology_markers"])
    return out


def evaluate_markers(text: str, raw_markers) -> dict:
    """Every marker ends up present (with a quote that passed quote-lock) or absent. Code decides, not the reply."""
    markers = {m: {"present": False, "quote": "", "answered": False} for m in APOLOGY_MARKERS}
    drops = []
    for raw in raw_markers:
        try:
            m = validate_marker(raw)
        except SchemaError as e:
            drops.append({"marker": raw.get("marker", "?") if isinstance(raw, dict) else "?", "reason": str(e)})
            continue
        slot = markers[m["marker"]]
        if slot["answered"]:
            drops.append({"marker": m["marker"], "reason": "duplicate_marker"})
            continue
        slot["answered"] = True
        if not m["present"]:
            continue
        ok, reason = check_text(m["quote"], text)
        if not ok:
            drops.append({"marker": m["marker"], "reason": "present_but_" + reason})
            continue
        slot["present"], slot["quote"] = True, m["quote"]
    good = [k for k, v in APOLOGY_MARKERS.items() if v[0] == "good"]
    flags = [k for k, v in APOLOGY_MARKERS.items() if v[0] == "red_flag"]
    return {
        "markers": markers,
        "drops": drops,
        "good_present": sum(markers[k]["present"] for k in good),
        "good_total": len(good),
        "red_flags_present": [k for k in flags if markers[k]["present"]],
        "unanswered": [k for k, v in markers.items() if not v["answered"]],
    }


def check_rewrite(draft: str, rewrite: str) -> str:
    """Return "" when the rewrite can be panelled, else a short reason."""
    if not normalize(rewrite):
        return "no_rewrite_given"
    if len(rewrite) > REWRITE_MAX_CHARS:
        return "rewrite_too_long"
    if normalize(rewrite) == normalize(draft):
        return "rewrite_same_as_draft"
    return ""


def combine(draft: str, reply1_text: str, reply2_text, apology: bool) -> dict:
    """Score the draft from reply 1, take its one rewrite, score the rewrite from reply 2.
    A rewrite inside reply 2 is never used: the panel stops after one rewrite."""
    r1 = parse_reply(reply1_text)
    result = {"apology_mode": apology, "draft": evaluate(draft, r1, apology), "rewrite": "", "rewrite_status": "",
              "rewrite_run": None, "second_rewrite_ignored": False}
    status = check_rewrite(draft, r1["rewrite"])
    result["rewrite_status"] = status or "ok"
    if status:
        return result
    result["rewrite"] = r1["rewrite"].strip()
    if reply2_text is None:
        result["rewrite_status"] = "rewrite_not_panelled"
        return result
    r2 = parse_reply(reply2_text)
    result["second_rewrite_ignored"] = bool(normalize(r2["rewrite"]))
    result["rewrite_run"] = evaluate(result["rewrite"], r2, apology)
    return result


def _q(raw):
    q = raw.get("quote") if isinstance(raw, dict) else None
    return q if isinstance(q, str) else ""
