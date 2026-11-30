import math
import random
import time

import pytest

import oitresolve

RNG = random.Random(2024)


def _frags(n):
    return [
        (
            RNG.uniform(-1.0, 1.0),
            RNG.uniform(-1.0, 1.0),
            RNG.uniform(-1.0, 1.0),
            RNG.random(),
            RNG.uniform(0.0, 50.0),
        )
        for _ in range(n)
    ]


def test_order_independence_is_bit_exact():
    frags = _frags(1000)
    base = oitresolve.OitResolve(0.5).resolve(frags)
    for _ in range(5):
        shuffled = list(frags)
        RNG.shuffle(shuffled)
        assert oitresolve.OitResolve(0.5).resolve(shuffled) == base


def test_order_independence_within_tolerance():
    frags = _frags(1000)
    o = oitresolve.OitResolve(0.3)
    a = o.resolve(frags)
    b = o.resolve(list(reversed(frags)))
    assert max(abs(x - y) for x, y in zip(a, b)) <= 1e-12


def test_normalized_depth_weights_sum_to_one_and_are_monotone():
    o = oitresolve.OitResolve(0.0)
    depths = [i * 0.5 for i in range(64)]
    w = o.normalized_weights(depths)
    assert abs(math.fsum(w) - 1.0) <= 1e-9
    assert all(w[i] >= w[i + 1] for i in range(len(w) - 1))
    assert all(x > 0.0 for x in w)


def test_weight_monotone_in_depth():
    o = oitresolve.OitResolve(1.0)
    w = [o.weight(d) for d in range(50)]
    assert all(w[i] > w[i + 1] for i in range(len(w) - 1))


def test_single_layer_matches_alpha_blend():
    o = oitresolve.OitResolve(0.0)
    for _ in range(20):
        r, g, b = RNG.uniform(-1, 1), RNG.uniform(-1, 1), RNG.uniform(-1, 1)
        a = RNG.random()
        d = RNG.uniform(0.0, 100.0)
        out = o.resolve([(r, g, b, a, d)])
        expected = (a * r, a * g, a * b)
        assert max(abs(x - y) for x, y in zip(out, expected)) <= 1e-12


def test_all_zero_alpha_gives_zero():
    o = oitresolve.OitResolve(0.0)
    frags = [(1.0, 1.0, 1.0, 0.0, d) for d in (0.0, 1.0, 100.0)]
    assert o.resolve(frags) == [0.0, 0.0, 0.0]


def test_output_in_range_and_float():
    out = oitresolve.OitResolve(0.0).resolve([(0.5, 0.5, 0.5, 0.5, 1.0)])
    assert isinstance(out, list)
    assert all(isinstance(v, float) and 0.0 <= v <= 1.0 for v in out)


def test_input_not_mutated():
    frags = _frags(5)
    snapshot = list(frags)
    oitresolve.OitResolve(0.0).resolve(frags)
    assert frags == snapshot


def test_errors_are_distinguishable():
    o = oitresolve.OitResolve(0.0)
    cases = [
        (lambda: oitresolve.OitResolve(float("nan")), oitresolve.InvalidWeight),
        (lambda: oitresolve.OitResolve(float("inf")), oitresolve.InvalidWeight),
        (lambda: o.resolve([]), oitresolve.InvalidFragment),
        (lambda: o.resolve([(0.0, 0.0, 0.0)]), oitresolve.InvalidFragment),
        (lambda: o.resolve([(0.0, 0.0, 0.0, 1.5, 1.0)]), oitresolve.InvalidAlpha),
        (lambda: o.resolve([(0.0, 0.0, 0.0, -0.1, 1.0)]), oitresolve.InvalidAlpha),
        (lambda: o.resolve([(0.0, 0.0, 0.0, float("nan"), 1.0)]), oitresolve.InvalidAlpha),
        (lambda: o.resolve([(float("nan"), 0.0, 0.0, 0.5, 1.0)]), oitresolve.InvalidColor),
        (lambda: o.resolve([(0.0, 0.0, 0.0, 0.5, float("inf"))]), oitresolve.InvalidDepth),
    ]
    seen = set()
    for fn, exc_type in cases:
        with pytest.raises(exc_type):
            fn()
        seen.add(exc_type)
    # 每种错误都是 ValueError 的子类（兼容只捕获 ValueError 的调用方）。
    assert all(issubclass(t, ValueError) for t in seen)
    # 非法 alpha 的错误类型/编码与其它错误不同，可区分。
    assert issubclass(oitresolve.InvalidAlpha, oitresolve.OitError)
    alpha_err = oitresolve.InvalidAlpha("x")
    assert alpha_err.code == "bad_alpha"
    assert not isinstance(alpha_err, oitresolve.InvalidColor)
