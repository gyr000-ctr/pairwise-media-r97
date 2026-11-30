"""sdfblend 核心 API（仅使用 Python 标准库）。

距离约定：SDF 距离在形状外部为正、内部为负。
- 并集 union    : min(a, b)
- 交集 intersect: max(a, b)
- 差集 subtract : min(a, -b)
- 平滑并 smooth : 保零等值面的多项式 smin。

平滑公式在 IQ 多项式 smin 基础上为修正项乘以 min(a,b)/k 包络：
    h = clamp(0.5 + 0.5*(b-a)/k, 0, 1)
    smooth = min(a,b) * (1 - h*(1-h))        （|a-b| < k 时）
    smooth = min(a,b)                        （带外）
性质：
1. 修正项在 min(a,b)=0 时恰为 0，且不引入新的零点，
   因此零等值面与硬并集逐位相同（位移为 0）；
2. 过渡带 |a-b| < k，宽度恰为 2k，随 k 单调变宽；
3. 带外与硬并集逐位相等；k=0 精确退化为硬并集；
4. 符号始终与 min(a,b) 一致（因子 1-h(1-h) 属于 [3/4, 1]）。
"""

import math


def _check_radius(k):
    if isinstance(k, bool) or not isinstance(k, (int, float)):
        raise TypeError("blend radius must be a real number, got %r" % (k,))
    if not math.isfinite(k) or k < 0:
        raise ValueError("invalid blend radius k: %r" % (k,))
    return float(k)


def _check_pair(a, b):
    # NaN/Inf 均为非法距离（bool 不是合法距离值）
    if isinstance(a, bool) or isinstance(b, bool) \
            or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        raise TypeError("sdf distances must be real numbers, got %r, %r" % (a, b))
    if not (math.isfinite(a) and math.isfinite(b)):
        raise ValueError("sdf distances must be finite, got %r, %r" % (a, b))
    return float(a), float(b)


class SdfBlend:
    def __init__(self, k):
        """构造，k 为默认平滑混合半径，必须为非负有限实数。"""
        self._k = _check_radius(k)

    def union(self, a, b):
        """硬并集：取最小距离。"""
        a, b = _check_pair(a, b)
        return a if a < b else b

    def intersect(self, a, b):
        """硬交集：取最大距离。"""
        a, b = _check_pair(a, b)
        return a if a > b else b

    def subtract(self, a, b):
        """硬差集（a 减去 b）：min(a, -b)。"""
        a, b = _check_pair(a, b)
        nb = -b
        return a if a < nb else nb

    def smooth(self, a, b, k=None):
        """平滑并集。

        k 为本次混合半径；省略时使用构造函数给定的默认半径。
        k 必须为非负有限实数，k=0 时与硬并集逐位等价。
        修正仅发生在 |a-b| < k 的过渡带内，且修正量在 min(a,b)=0
        时为 0，故零等值面相对硬并集不发生任何移动。
        """
        if k is None:
            k = self._k
        else:
            k = _check_radius(k)
        a, b = _check_pair(a, b)

        # k=0 精确退化为硬并集，同时避免除零
        if k == 0.0:
            return a if a < b else b

        h = 0.5 + 0.5 * (b - a) / k
        if h >= 1.0:
            # 带外，a 为较小者：与硬并集逐位相等
            return a
        if h <= 0.0:
            # 带外，b 为较小者：与硬并集逐位相等
            return b
        m = a if a < b else b
        # 保零等值面：m=0 时结果恰为 0.0，且不产生新的零点
        return m * (1.0 - h * (1.0 - h))
