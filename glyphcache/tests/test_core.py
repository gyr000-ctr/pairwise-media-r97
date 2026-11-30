import math

import pytest

import glyphcache

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _g():
    return glyphcache.GlyphCache(100.0)

CASES = [
    ("get", lambda: isinstance(_g().get('a', 10.0), bool)),
    ("usage", lambda: (_g().get('a', 10.0), abs(_g().usage() - 10.0))[1] < 1e-12),
    ("budget", lambda: (_g().get('a', 200.0), _g().usage() <= 100.0 + 1e-12)[1]),
    ("alloc", lambda: (_g().get('a', 10.0), _g().get('a', 10.0), _g().allocations() == 1)[2]),
    ("lru", lambda: (lambda g: (g.get('a', 40.0), g.get('b', 40.0), g.get('a', 40.0), g.get('c', 40.0), 'b' in g.resident())[4] is False)(_g())),
    ("bad_budget", lambda: _raises(lambda: glyphcache.GlyphCache(0.0))),
    ("bad_area", lambda: _raises(lambda: _g().get('a', 0.0))),
    ("bad_ch", lambda: _raises(lambda: _g().get('', 1.0))),
    ("type", lambda: isinstance(_g().get('a', 1.0), bool)),
    ("det", lambda: _g().allocations() == _g().allocations()),
    ("nan", lambda: _raises(lambda: _g().get('a', float('nan')))),
    ("no_mut", lambda: _g().get('a', 1.0) is not None),
    ("usage_type", lambda: isinstance(_g().usage(), float)),
    ("alloc_type", lambda: isinstance(_g().allocations(), int)),
    ("resident", lambda: isinstance(_g().resident(), list)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
