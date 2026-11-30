"""brushmask 核心 API（印章叠加 + 软边累积，仅标准库）。

模型
----
画布是一张 ``h x w`` 的浮点遮罩，取值恒在 ``[0, 1]``。一次印章把中心位于
``(x, y)``、半径 ``radius`` 的圆形笔刷叠加到画布上：

* 笔刷强度只与像素到印章中心的距离 ``d`` 有关，取软边权重
  ``w = falloff(d, radius) * 1.0``；
* 叠加方式由构造时的 ``mode`` 决定：

  - ``"max"``：``out = max(old, w)``；
  - ``"add"``：``out = min(1, old + w)``。

多次印章就是反复调用 :meth:`BrushMask.stamp`，每一步都是对待更新像素的
闭式表达式，因此结果与解析式逐位一致（``<= 1e-12``）。源遮罩值先被钳制到
``[0, 1]``，写入结果后再次钳制，所以遮罩值始终落在 ``[0, 1]``。

软边权重
--------
:meth:`BrushMask.falloff` 使用 smoothstep 剖面::

    u = 1 - d / radius
    w = u * u * (3 - 2u)          (0 <= d <= radius)

于是 ``falloff(0, radius) == 1``、``falloff(radius, radius) == 0``；函数在
``[0, radius]`` 上连续，导数上界为 ``1.5 / radius``，因此相邻像素的权重差
有上界 ``1.5 / radius``（"边缘连续"）。``radius`` 之外权重为 0。

非法参数
--------
所有非法参数都抛出 :class:`ValueError` 的子类，且信息可区分：
:class:`InvalidRadiusError` 专指非法半径（非数值、NaN/Inf、``<= 0``），
:class:`InvalidMaskError` 专指遮罩形状/取值问题。
"""

import math

__all__ = [
    "BrushMask",
    "BrushMaskError",
    "InvalidRadiusError",
    "InvalidMaskError",
]

_MODES = ("max", "add")


class BrushMaskError(ValueError):
    """brushmask 的非法参数基类（``ValueError`` 子类）。"""


class InvalidRadiusError(BrushMaskError):
    """非法笔刷半径（非数值、非有限或 ``<= 0``）。"""


class InvalidMaskError(BrushMaskError):
    """非法遮罩（形状不符或包含非有限值）。"""


def _is_number(value):
    """是否为可参与计算的真实标量（``bool`` 不算）。"""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _finite(name, value):
    if not _is_number(value):
        raise BrushMaskError("%s must be a real number, got %r" % (name, value))
    result = float(value)
    if not math.isfinite(result):
        raise BrushMaskError("%s must be finite, got %r" % (name, value))
    return result


def _radius(value):
    if not _is_number(value):
        raise InvalidRadiusError("radius must be a real number, got %r" % (value,))
    result = float(value)
    if not math.isfinite(result) or result <= 0.0:
        raise InvalidRadiusError(
            "radius must be finite and > 0, got %r" % (value,))
    return result


class BrushMask:
    """画布上的圆形软边笔刷，支持 ``max`` / ``add`` 两种累积模式。"""

    def __init__(self, w, h, mode):
        """构造一张 ``h x w`` 的画布描述。

        ``mode`` 只能是 ``"max"`` 或 ``"add"``；尺寸必须为正整数。
        """
        if isinstance(w, bool) or not isinstance(w, int) or w <= 0:
            raise BrushMaskError("width must be a positive integer, got %r" % (w,))
        if isinstance(h, bool) or not isinstance(h, int) or h <= 0:
            raise BrushMaskError("height must be a positive integer, got %r" % (h,))
        if not isinstance(mode, str) or mode not in _MODES:
            raise BrushMaskError(
                "mode must be one of %s, got %r" % (list(_MODES), mode))
        self.w = w
        self.h = h
        self.mode = mode

    # ------------------------------------------------------------------ 基础
    def empty(self):
        """返回一张全 0 的空遮罩（``h`` 行 ``w`` 列，元素均为 ``float``）。"""
        return [[0.0] * self.w for _ in range(self.h)]

    def falloff(self, r, radius):
        """返回距离 ``r`` 处的软边权重，取值 ``[0, 1]`` 且随 ``r`` 单调不增。

        ``falloff(0, radius) == 1.0``，``falloff(radius, radius) == 0.0``；
        在 ``[0, radius]`` 上连续（smoothstep），之外为 0。
        """
        radius = _radius(radius)
        distance = _finite("r", r)
        if distance < 0.0:
            raise BrushMaskError("r must be >= 0, got %r" % (r,))
        if distance == 0.0:
            return 1.0
        if distance >= radius:
            return 0.0
        u = 1.0 - distance / radius
        return u * u * (3.0 - 2.0 * u)

    # ------------------------------------------------------------------ 印章
    def _check_mask(self, mask):
        if not isinstance(mask, (list, tuple)):
            raise InvalidMaskError("mask must be a sequence of rows")
        if len(mask) != self.h:
            raise InvalidMaskError(
                "mask must have %d rows, got %d" % (self.h, len(mask)))
        for row in mask:
            if not isinstance(row, (list, tuple)):
                raise InvalidMaskError("each mask row must be a sequence")
            if len(row) != self.w:
                raise InvalidMaskError(
                    "mask rows must have %d columns, got %d" % (self.w, len(row)))

    @staticmethod
    def _copy_row(row):
        """复制一行并校验：所有值须为有限实数，结果统一转成 ``float``。"""
        try:
            new_row = list(map(float, row))
        except (TypeError, ValueError, OverflowError):
            raise InvalidMaskError("mask values must be real numbers")
        if not all(map(math.isfinite, new_row)):
            raise InvalidMaskError("mask values must be finite")
        return new_row

    def stamp(self, mask, x, y, radius):
        """把一次圆形软边印章叠加到 ``mask`` 上并返回新的遮罩（不修改入参）。

        笔刷中心为 ``(x, y)``，半径为 ``radius``（像素中心按整数坐标计）。
        半径非法（非数值、NaN/Inf、``<= 0``）时抛出
        :class:`InvalidRadiusError`。
        """
        self._check_mask(mask)
        radius = _radius(radius)
        cx = _finite("x", x)
        cy = _finite("y", y)

        # 逐行复制（顺便校验取值），避免改动调用方传入的遮罩。
        out = list(map(self._copy_row, mask))

        r2 = radius * radius
        inv_r = 1.0 / radius
        add_mode = self.mode == "add"

        # 印章包围盒（像素中心在整数坐标上）。
        x0 = max(0, int(math.floor(cx - radius)))
        x1 = min(self.w, int(math.ceil(cx + radius)) + 1)
        # 只有与圆相交的行才需要处理；小半径时不必扫整段包围盒。
        y0 = max(0, int(math.ceil(cy - radius)))
        y1 = min(self.h, int(math.floor(cy + radius)) + 1)
        if x0 >= x1 or y0 >= y1:
            return out

        # 预先算好每一列到中心的 x 偏移平方，内层循环只做加法和开方。
        dx2 = [(xx - cx) * (xx - cx) for xx in range(x0, x1)]

        for yy in range(y0, y1):
            dy = yy - cy
            dy2 = dy * dy
            if dy2 >= r2:
                continue

            # 该行与圆的精确交叠区间，避免在包围盒四角做无用功。
            half = math.sqrt(r2 - dy2)
            lo = max(x0, int(math.ceil(cx - half)))
            hi = min(x1, int(math.floor(cx + half)) + 1)
            if lo >= hi:
                continue

            row = out[yy]
            base = lo - x0
            for xx in range(lo, hi):
                d2 = dx2[base] + dy2
                base += 1
                if d2 >= r2:
                    continue  # 圆外权重为 0：max 保持原值，add 原样保留
                u = 1.0 - math.sqrt(d2) * inv_r
                weight = u * u * (3.0 - 2.0 * u)

                if add_mode:
                    value = row[xx] + weight
                    # row[xx] 可能来自未钳制的调用方输入，因此两个方向都要夹。
                    if value > 1.0:
                        value = 1.0
                    elif value < 0.0:
                        value = 0.0
                    row[xx] = value
                else:
                    old = row[xx]
                    if weight > old:
                        row[xx] = 1.0 if weight > 1.0 else weight
                    elif old > 1.0:
                        row[xx] = 1.0
                    elif old < 0.0:
                        row[xx] = 0.0

        return out
