"""The historical percentile is index int(round(p * (n - 1))) on sorted values (Python round)."""
import math
import random

from offline_repro import core


def reference(values, p):
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p * (len(s) - 1))))]


def test_matches_documented_formula():
    rng = random.Random(7)
    for n in (1, 2, 5, 58, 81, 100):
        vals = [rng.uniform(100, 5000) for _ in range(n)]
        for p in (0.5, 0.95):
            assert core.percentile(vals, p) == reference(vals, p)


def test_bankers_rounding_case_n58():
    vals = list(range(58))
    # 0.5 * 57 = 28.5 -> round() gives 28 (round half to even): the lower of the two middle values
    assert core.percentile(vals, 0.5) == 28


def test_not_classic_nearest_rank():
    vals = list(range(58))
    classic = sorted(vals)[math.ceil(0.95 * len(vals)) - 1]  # ceil(p*n)-th value
    assert core.percentile(vals, 0.95) == 54
    assert classic == 55
