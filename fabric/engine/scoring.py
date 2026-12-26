"""scoring.py - visit score, health index and tier: the one rule the app, the generator and the gold notebook all follow.

Visit score (0 to 100) = 35% centre readiness + 35% teacher capability + 15% learning environment + 15% compliance.
  readiness and capability are 1 to 5, scaled (x - 1) / 4 * 100; environment Good 100, Needs work 50, Poor 0;
  compliance = items passed / 3 * 100.  Every score is a multiple of 1.25, so it is exact in binary floating point.
Health index = average of the centre's last three visit scores (fewer if it has fewer), rounded half up to 1 dp for display.
Tier from the unrounded index: Champion 70 and over, Developing 50 to under 70, Critical under 50, Not rated with no visit.

    python scoring.py            checks every vector in score_vectors.json; exit 0 when all match
"""
import json
import os
import sys
from decimal import Decimal, ROUND_HALF_UP

ENV = {"Good": 100.0, "Needs work": 50.0, "Poor": 0.0}
WEIGHTS = {"readiness": 0.35, "capability": 0.35, "environment": 0.15, "compliance": 0.15}
TIERS = (("Champion", 70.0), ("Developing", 50.0), ("Critical", -1.0))
FREQ_WEEKS = {"Champion": 8, "Developing": 4, "Critical": 2, "Not rated": 4}


def visit_score(readiness, capability, environment, passes):
    """Exact: 8.75*(r-1) + 8.75*(c-1) + 15/7.5/0 + 5*passes."""
    if readiness not in (1, 2, 3, 4, 5) or capability not in (1, 2, 3, 4, 5) or environment not in ENV or passes not in (0, 1, 2, 3):
        raise ValueError("bad input %r" % ((readiness, capability, environment, passes),))
    return 8.75 * (readiness - 1) + 8.75 * (capability - 1) + 0.15 * ENV[environment] + 5.0 * passes


def health_index(scores_newest_first):
    last = list(scores_newest_first)[:3]
    return (sum(last) / len(last)) if last else None


def tier(hi):
    if hi is None:
        return "Not rated"
    for name, lo in TIERS:
        if hi >= lo:
            return name
    return "Critical"


def r1(x):
    return None if x is None else float(Decimal(repr(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def check(path):
    vec = json.load(open(path, encoding="utf-8"))
    bad = 0
    for v in vec["visit_score"]:
        got = visit_score(v["readiness"], v["capability"], v["environment"], v["passes"])
        if abs(got - v["expected"]) > 1e-9:
            bad += 1
            print("MISMATCH visit_score", v, got)
    for v in vec["health_index"]:
        hi = health_index(v["scores_newest_first"])
        got = (r1(hi), tier(hi))
        if got != (v["expected_index_1dp"], v["expected_tier"]):
            bad += 1
            print("MISMATCH health_index", v, got)
    n = len(vec["visit_score"]) + len(vec["health_index"])
    print("[scan] %d vector(s) read, %d mismatch(es)" % (n, bad))
    return bad == 0 and n > 0


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    ok = check(os.path.join(here, "score_vectors.json"))
    print("VERDICT", "VECTORS_OK" if ok else "VECTORS_FAIL")
    sys.exit(0 if ok else 3)
