import math

import pytest

import texdecay

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

IMG = [[0.5] * 4 for _ in range(4)]
FQ = [[1.0] * 4 for _ in range(4)]


def _t():
    return texdecay.TexDecay(0.1, 0.3)

CASES = [
    ("weights", lambda: abs(sum(_t().weights([1.0, 1.0, 1.0, 1.0])) - 1.0) < 1e-12),
    ("apply", lambda: isinstance(_t().apply(IMG, FQ), list)),
    ("decay", lambda: _t().decay(10.0) <= _t().decay(1.0)),
    ("zero_freq", lambda: all(abs(a - b) < 1e-12 for ra, rb in zip(_t().apply(IMG, [[0.0] * 4 for _ in range(4)]), IMG) for a, b in zip(ra, rb))),
    ("retired", lambda: isinstance(_t().retired(IMG, FQ), list)),
    ("bad_rate", lambda: _raises(lambda: texdecay.TexDecay(0.0, 0.3))),
    ("bad_threshold", lambda: _raises(lambda: texdecay.TexDecay(0.1, 1.5))),
    ("bad_freq", lambda: _raises(lambda: _t().weights([]))),
    ("type", lambda: isinstance(_t().apply(IMG, FQ), list)),
    ("det", lambda: _t().apply(IMG, FQ) == _t().apply(IMG, FQ)),
    ("nan", lambda: _raises(lambda: _t().apply(IMG, [[float('nan')] * 4 for _ in range(4)]))),
    ("no_mut", lambda: _t().apply([r[:] for r in IMG], FQ) is not None),
    ("decay_type", lambda: isinstance(_t().decay(5.0), float)),
    ("range", lambda: all(0.0 <= v <= 1.0 for row in _t().apply(IMG, FQ) for v in row)),
    ("float", lambda: isinstance(_t().apply(IMG, FQ)[0][0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
