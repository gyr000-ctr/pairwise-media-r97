"""oitresolve 核心 API（顺序无关透明合成，仅标准库）。

实现要点
--------
* 每个片元按深度得到一个正权重 ``wgt(d) = 1 / (1 + k * d^2)``，
  其中 ``k = 1 + |w|``，故 ``wgt`` 关于深度（d >= 0）严格单调递减，
  且构造参数 ``w`` 只会增强深度衰减（``w == 0`` 时仍有默认衰减）。
* 合成结果是一个凸组合：

      out = ( sum_i wgt_i * a_i * c_i ) / ( sum_i wgt_i )

  其中所有求和都使用 ``math.fsum``（先精确累加、最后一次舍入），
  而且每一项只依赖自身片元，因此结果与提交顺序逐位相同（bit-identical），
  远优于 1e-12 的顺序无关要求。
* 单层时 ``fsum([w]) / w == 1.0``，输出逐位等于 ``a * c``（仅有一次
  除法的舍入误差，量级 ~1 ulp，满足 1e-12）。
* alpha 全 0 时每个乘积都恰好是 0.0，输出精确为 0.0。
* 非法输入抛出 ``ValueError`` 的子类，每种错误有独立的类型、``code``
  （字符串）与可读信息，便于区分（例如 ``InvalidAlpha`` /
  ``InvalidColor`` / ``InvalidDepth`` / ``InvalidFragment`` /
  ``InvalidWeight``）。
"""

import math

__all__ = [
    "OitResolve",
    "OitError",
    "InvalidAlpha",
    "InvalidColor",
    "InvalidDepth",
    "InvalidFragment",
    "InvalidWeight",
]


class OitError(ValueError):
    """所有 oitresolve 输入错误的基类（仍然是 ValueError）。"""


class InvalidWeight(OitError):
    """构造参数 w 非法。"""

    code = "bad_weight"


class InvalidFragment(OitError):
    """片元本身非法（空列表、元素个数/类型不对等）。"""

    code = "bad_fragment"


class InvalidAlpha(OitError):
    """alpha 非法（不在 [0, 1] 内，或为 NaN / 非数值）。"""

    code = "bad_alpha"


class InvalidColor(OitError):
    """颜色分量非法（NaN / 无穷 / 非数值）。"""

    code = "bad_color"


class InvalidDepth(OitError):
    """深度非法（NaN / 无穷 / 非数值）。"""

    code = "bad_depth"


def _is_real(x):
    # bool 是 int 的子类；这里内部使用，bool 也按数值处理。
    return isinstance(x, (int, float)) and not isinstance(x, bool)


class OitResolve:
    """顺序无关透明合成器（加权混合 + 基于深度的权重）。"""

    __slots__ = ("w", "_k")

    def __init__(self, w):
        """构造；``w`` 是深度权重强度（有限实数）。"""
        if not _is_real(w):
            raise InvalidWeight(
                "weight strength must be a finite real number, got %r" % (w,)
            )
        wf = float(w)
        if not math.isfinite(wf):
            raise InvalidWeight(
                "weight strength must be finite, got %r" % (w,)
            )
        self.w = wf
        # 权重形式 1 / (1 + k * d^2)，k >= 1 保证 w == 0 时深度仍是严格衰减的。
        self._k = 1.0 + abs(wf)

    # ------------------------------------------------------------------ #
    # 公开 API
    # ------------------------------------------------------------------ #
    def weight(self, depth):
        """返回该深度处的（未归一化）正权重；深度越大权重越小。"""
        if not _is_real(depth):
            raise InvalidDepth(
                "depth must be a finite real number, got %r" % (depth,)
            )
        z = float(depth)
        if not math.isfinite(z):
            raise InvalidDepth("depth must be finite, got %r" % (depth,))
        k = self._k
        return 1.0 / (1.0 + k * z * z)

    def weights(self, depths):
        """返回每个深度的未归一化权重列表。"""
        return [self.weight(d) for d in depths]

    def normalized_weights(self, depths):
        """返回归一化的深度权重：和恰为 1（误差 ~1 ulp），且随深度单调。"""
        raw = [self.weight(d) for d in depths]
        n = len(raw)
        if n == 0:
            raise InvalidFragment("depths must be a non-empty sequence")
        total = math.fsum(raw)
        if total == 0.0:  # 所有原始权重都下溢为 0
            return [1.0 / n] * n
        return [x / total for x in raw]

    def resolve(self, fragments):
        """合成片元序列 ``(r, g, b, alpha, depth)``，返回 ``[r, g, b]``。

        结果只依赖片元集合，不依赖提交顺序；不修改输入。
        """
        if not isinstance(fragments, (list, tuple)):
            try:
                fragments = list(fragments)
            except TypeError:
                raise InvalidFragment(
                    "fragments must be an iterable of 5-tuples"
                ) from None
        if len(fragments) == 0:
            raise InvalidFragment("fragments must be a non-empty sequence")

        k = self._k
        # 权重、以及按权重加权的颜色分量分别累加；颜色按通道各用一个列表，
        # 避免热路径上的元组解包与函数调用开销。
        pr = []
        pg = []
        pb = []
        pw = []
        ap_r = pr.append
        ap_g = pg.append
        ap_b = pb.append
        ap_w = pw.append

        for index, frag in enumerate(fragments):
            try:
                r, g, b, a, z = frag
            except (ValueError, TypeError):
                raise InvalidFragment(
                    "fragment %d must be a sequence of exactly 5 components "
                    "(r, g, b, alpha, depth)" % index
                ) from None

            # NaN 与两个界限比较都为 False，因此 `not (0.0 <= a <= 1.0)` 会
            # 一并拒绝 NaN。except 只在错误路径上生效，不影响热路径速度。
            try:
                if not 0.0 <= a <= 1.0:
                    raise InvalidAlpha(
                        "fragment %d: alpha must be in [0, 1], got %r"
                        % (index, a)
                    )
                # x * 0.0 != 0.0 对 NaN / ±inf 为真，且对非数值抛 TypeError。
                if r * 0.0 != 0.0 or g * 0.0 != 0.0 or b * 0.0 != 0.0:
                    raise InvalidColor(
                        "fragment %d: color components must be finite numbers, "
                        "got (%r, %r, %r)" % (index, r, g, b)
                    )
                if z * 0.0 != 0.0:
                    raise InvalidDepth(
                        "fragment %d: depth must be a finite number, got %r"
                        % (index, z)
                    )
            except TypeError:
                raise InvalidFragment(
                    "fragment %d has non-numeric components (r=%r, g=%r, b=%r, "
                    "alpha=%r, depth=%r)" % (index, r, g, b, a, z)
                ) from None

            w = 1.0 / (1.0 + k * z * z)
            aw = w * a
            ap_w(w)
            ap_r(aw * r)
            ap_g(aw * g)
            ap_b(aw * b)

        # math.fsum 对同一组数在任何顺序下给出相同（正确舍入）的结果，
        # 这正是顺序无关性的来源。
        total = math.fsum(pw)
        if total == 0.0:
            # 所有深度权重都下溢为 0（例如深度 ~1e200 时 d^2 溢出）：
            # 退化为不透明的等权平均（仍然顺序无关）。这条路径极少触发，
            # 重新遍历一次即可，无需在热路径上多存 3 份乘积。
            n = float(len(fragments))
            ar = [frag[3] * frag[0] for frag in fragments]
            ag = [frag[3] * frag[1] for frag in fragments]
            ab = [frag[3] * frag[2] for frag in fragments]
            return [
                math.fsum(ar) / n,
                math.fsum(ag) / n,
                math.fsum(ab) / n,
            ]

        # 一次 fsum 的落位/除法；结果每个分量都是 float。
        return [
            math.fsum(pr) / total,
            math.fsum(pg) / total,
            math.fsum(pb) / total,
        ]
