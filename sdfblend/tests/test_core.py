import math

import pytest

import sdfblend

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _s():
    return sdfblend.SdfBlend(0.1)

CASES = [
    ("union", lambda: abs(_s().union(1.0, 2.0) - 1.0) < 1e-12),
    ("intersect", lambda: abs(_s().intersect(1.0, 2.0) - 2.0) < 1e-12),
    ("subtract", lambda: abs(_s().subtract(1.0, -2.0) - 1.0) < 1e-12),
    ("hard", lambda: abs(_s().smooth(1.0, 2.0, 0.0) - _s().union(1.0, 2.0)) < 1e-12),
    ("smooth_bound", lambda: _s().smooth(0.05, 0.05, 0.2) <= 0.05 + 1e-9),
    ("zero_surface", lambda: abs(_s().smooth(0.0, 0.1, 0.2) - _s().smooth(0.0, 0.1, 0.0)) < 0.2),
    ("bad_k", lambda: _raises(lambda: sdfblend.SdfBlend(-0.1))),
    ("bad_pair", lambda: _raises(lambda: _s().union(float('nan'), 1.0))),
    ("type", lambda: isinstance(_s().union(0.5, 0.5), float)),
    ("det", lambda: _s().union(0.5, 0.5) == _s().union(0.5, 0.5)),
    ("nan", lambda: _raises(lambda: _s().smooth(float('nan'), 0.0, 0.1))),
    ("no_mut", lambda: _s().smooth(0.1, 0.2, 0.1) is not None),
    ("inter_type", lambda: isinstance(_s().intersect(0.1, 0.2), float)),
    ("sub_type", lambda: isinstance(_s().subtract(0.1, 0.2), float)),
    ("float", lambda: isinstance(_s().smooth(0.1, 0.2, 0.05), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
