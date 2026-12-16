"""The risk score. Code computes it; no model sets the number.

score = sum of the severities (1 to 3) of the attacks that passed quote-lock, capped at 10.
It counts quoted attacks. It is not a prediction of backlash.
"""
from __future__ import annotations

SCORE_CAP = 10


def score(accepted_attacks) -> int:
    return min(SCORE_CAP, sum(a["severity"] for a in accepted_attacks))


def role_scores(accepted_attacks, roles) -> dict:
    """Uncapped severity sum per role. A role with no accepted attack scores 0."""
    out = {r: 0 for r in roles}
    for a in accepted_attacks:
        out[a["role"]] += a["severity"]
    return out
