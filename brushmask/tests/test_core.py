import math

import pytest

import brushmask

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _b():
    return brushmask.BrushMask(8, 8, "max")

CASES = [
    ("stamp", lambda: isinstance(_b().stamp([[0.0] * 8 for _ in range(8)], 4, 4, 2.0), list)),
    ("center", lambda: _b().stamp([[0.0] * 8 for _ in range(8)], 4, 4, 2.0)[4][4] > 0.0),
    ("falloff_sum", lambda: abs(_b().falloff(0.0, 2.0) - 1.0) < 1e-9),
    ("falloff_edge", lambda: abs(_b().falloff(2.0, 2.0)) < 1e-12),
    ("empty", lambda: isinstance(_b().empty(), list)),
    ("bad_mode", lambda: _raises(lambda: brushmask.BrushMask(8, 8, 'bogus'))),
    ("bad_size", lambda: _raises(lambda: brushmask.BrushMask(0, 8, 'max'))),
    ("bad_radius", lambda: _raises(lambda: _b().stamp([[0.0] * 8 for _ in range(8)], 0, 0, 0.0))),
    ("type", lambda: isinstance(_b().stamp([[0.0] * 8 for _ in range(8)], 1, 1, 1.0), list)),
    ("det", lambda: _b().stamp([[0.0] * 8 for _ in range(8)], 2, 2, 1.0) == _b().stamp([[0.0] * 8 for _ in range(8)], 2, 2, 1.0)),
    ("nan", lambda: _raises(lambda: _b().stamp([[0.0] * 8 for _ in range(8)], 2, 2, float('nan')))),
    ("no_mut", lambda: _b().empty() is not None),
    ("fall_type", lambda: isinstance(_b().falloff(0.5, 2.0), float)),
    ("range", lambda: all(0.0 <= v <= 1.0 for row in _b().stamp([[0.0] * 8 for _ in range(8)], 4, 4, 3.0) for v in row)),
    ("float", lambda: isinstance(_b().stamp([[0.0] * 8 for _ in range(8)], 4, 4, 2.0)[4][4], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
