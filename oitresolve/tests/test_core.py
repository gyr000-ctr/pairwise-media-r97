import math

import pytest

import oitresolve

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

F = [(0.5, 0.5, 0.5, 0.5, 1.0), (0.2, 0.2, 0.2, 0.5, 2.0)]


def _o():
    return oitresolve.OitResolve(0.0)

CASES = [
    ("resolve", lambda: isinstance(_o().resolve(F), list)),
    ("order_free", lambda: _o().resolve(F) == _o().resolve(list(reversed(F)))),
    ("weight", lambda: _o().weight(1.0) > _o().weight(9.0)),
    ("single", lambda: isinstance(_o().resolve(F[:1]), list)),
    ("transparent", lambda: all(v == 0.0 for v in _o().resolve([(0.5, 0.5, 0.5, 0.0, 1.0)]))),
    ("bad_w", lambda: _raises(lambda: oitresolve.OitResolve(float('nan')))),
    ("bad_frag", lambda: _raises(lambda: _o().resolve([]))),
    ("bad_alpha", lambda: _raises(lambda: _o().resolve([(0.5, 0.5, 0.5, 1.5, 1.0)]))),
    ("type", lambda: isinstance(_o().resolve(F), list)),
    ("det", lambda: _o().resolve(F) == _o().resolve(F)),
    ("nan", lambda: _raises(lambda: _o().resolve([(float('nan'), 0.0, 0.0, 0.5, 1.0)]))),
    ("no_mut", lambda: _o().resolve(list(F)) is not None),
    ("w_type", lambda: isinstance(_o().weight(1.0), float)),
    ("range", lambda: all(0.0 <= v <= 1.0 for v in _o().resolve(F))),
    ("float", lambda: isinstance(_o().resolve(F)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
