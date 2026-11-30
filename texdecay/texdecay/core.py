"""texdecay 核心 API（仅标准库）。

纹理老化模型：
- 磨损权重由「使用频次」与「暴露量」两个分量共同决定，二者各占一半，
  因此所有权重之和恒为 1（数值误差远小于 1e-12）。
- 分区衰减遵循解析式 ``decay(t) = exp(-rate * t)``，单调不增。
- 频次为 0 的像素衰减因子恰为 1.0，逐像素保持不变。
- 衰减到阈值（含）即标记为淘汰。
"""

import math

__all__ = [
    "TexDecay",
    "TexDecayError",
    "InvalidFrequencyError",
    "EmptyFrequencyError",
    "NegativeFrequencyError",
    "NonFiniteFrequencyError",
]

_TOL = 1e-12


class TexDecayError(ValueError):
    """texdecay 的输入非法错误基类。"""


class InvalidFrequencyError(TexDecayError, TypeError):
    """频次不是数值。"""


class EmptyFrequencyError(TexDecayError):
    """频次序列为空。"""


class NegativeFrequencyError(TexDecayError):
    """频次为负数。"""


class NonFiniteFrequencyError(TexDecayError):
    """频次为 NaN 或无穷大。"""


def _validate_rate(rate):
    if isinstance(rate, bool) or not isinstance(rate, (int, float)):
        raise TexDecayError("rate 必须是数值")
    rate = float(rate)
    if not math.isfinite(rate):
        raise TexDecayError("rate 必须有限")
    if not (0.0 < rate <= 1.0):
        raise TexDecayError("rate 必须位于 (0, 1] 区间")
    return rate


def _validate_threshold(threshold):
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise TexDecayError("threshold 必须是数值")
    threshold = float(threshold)
    if not math.isfinite(threshold):
        raise TexDecayError("threshold 必须有限")
    if not (0.0 <= threshold < 1.0):
        raise TexDecayError("threshold 必须位于 [0, 1) 区间")
    return threshold


def _as_float(value):
    """把频次/像素值转成 float，非法值按类别抛错。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidFrequencyError("频次必须是数值")
    value = float(value)
    if math.isnan(value):
        raise NonFiniteFrequencyError("频次不能是 NaN")
    if math.isinf(value):
        raise NonFiniteFrequencyError("频次不能是无穷大")
    if value < 0.0:
        raise NegativeFrequencyError("频次不能为负数")
    return value


class TexDecay:
    def __init__(self, rate, threshold):
        """构造。rate 为衰减速率，threshold 为淘汰阈值。"""
        self._rate = _validate_rate(rate)
        self._threshold = _validate_threshold(threshold)

    @property
    def rate(self):
        return self._rate

    @property
    def threshold(self):
        return self._threshold

    def decay(self, t):
        """解析衰减曲线：t >= 0 时返回 exp(-rate * t)，单调不增。"""
        if isinstance(t, bool) or not isinstance(t, (int, float)):
            raise TexDecayError("t 必须是数值")
        t = float(t)
        if not math.isfinite(t):
            raise TexDecayError("t 必须有限")
        if t < 0.0:
            raise TexDecayError("t 不能为负数")
        return float(math.exp(-self._rate * t))

    def weights(self, freq):
        """磨损权重：使用频次分量与暴露量分量各占 1/2，总和为 1。

        freq 为全体区块的使用频次序列（也可传入二维网格，按行优先展平）。
        暴露量按区块数均分，即每个区块 1/n。
        """
        values = _flatten_freq(freq)
        n = len(values)

        total = 0.0
        for v in values:
            total += v
        if total > 0.0:
            # 频次分量 + 暴露量分量，两者之和恒为 1。
            out = [0.5 * (v / total) + 0.5 / n for v in values]
        else:
            # 全部区块均未使用：仅暴露量分量。
            out = [1.0 / n for _ in range(n)]

        # 浮点求和误差在 1e-16 量级；若需要，把残差并入最大分量以保证精确和为 1。
        residual = 1.0 - math.fsum(out)
        if residual != 0.0 and abs(residual) <= _TOL:
            idx = max(range(n), key=out.__getitem__)
            out[idx] += residual
        return out

    def apply(self, image, freq):
        """按分区频次对像素做老化，返回新的二维列表，不修改入参。"""
        image, freq = _validate_grids(image, freq)
        rate = self._rate
        exp = math.exp
        cache = {0.0: 1.0}
        cache_get = cache.get
        result = []
        append_row = result.append
        for row, frow in zip(image, freq):
            orow = []
            append = orow.append
            for value, f in zip(row, frow):
                factor = cache_get(f)
                if factor is None:
                    factor = exp(-rate * f)
                    cache[f] = factor
                out = value * factor
                if out > 1.0:
                    out = 1.0
                elif out < 0.0:
                    out = 0.0
                append(out)
            append_row(orow)
        return result

    def retired(self, image, freq):
        """返回与 image 同形的布尔网格，True 表示该区块已衰减到淘汰阈值。"""
        image, freq = _validate_grids(image, freq)
        threshold = self._threshold
        rate = self._rate
        exp = math.exp
        cache = {0.0: 1.0}
        cache_get = cache.get
        result = []
        append_row = result.append
        for frow in freq:
            orow = []
            append = orow.append
            for f in frow:
                factor = cache_get(f)
                if factor is None:
                    factor = exp(-rate * f)
                    cache[f] = factor
                append(factor <= threshold)
            append_row(orow)
        return result


def _flatten_freq(freq):
    if isinstance(freq, (str, bytes)) or not isinstance(freq, (list, tuple)):
        raise InvalidFrequencyError("频次必须是序列")
    values = []
    for item in freq:
        if isinstance(item, (list, tuple)):
            for sub in item:
                values.append(_as_float(sub))
        else:
            values.append(_as_float(item))
    if not values:
        raise EmptyFrequencyError("频次序列不能为空")
    return values


def _validate_grids(image, freq):
    """校验像素网格与频次网格同形且数值合法，返回 float 化的副本。"""
    if isinstance(image, (str, bytes)) or not isinstance(image, (list, tuple)):
        raise TexDecayError("image 必须是二维序列")
    if isinstance(freq, (str, bytes)) or not isinstance(freq, (list, tuple)):
        raise InvalidFrequencyError("频次必须是二维序列")
    if not image or not freq:
        raise TexDecayError("image 与 freq 不能为空")
    if len(image) != len(freq):
        raise TexDecayError("image 与 freq 行数不一致")

    img_rows = []
    f_rows = []
    for row, frow in zip(image, freq):
        if isinstance(row, (str, bytes)) or not isinstance(row, (list, tuple)):
            raise TexDecayError("image 的每一行必须是序列")
        if isinstance(frow, (str, bytes)) or not isinstance(frow, (list, tuple)):
            raise InvalidFrequencyError("freq 的每一行必须是序列")
        if len(row) != len(frow):
            raise TexDecayError("image 与 freq 的第 %d 行长度不一致" % len(img_rows))
        if not frow:
            raise TexDecayError("image 与 freq 的行不能为空")
        iv = []
        for value in row:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TexDecayError("像素值必须是数值")
            value = float(value)
            if not math.isfinite(value):
                raise TexDecayError("像素值必须有限")
            iv.append(value)
        fv = [_as_float(f) for f in frow]
        img_rows.append(iv)
        f_rows.append(fv)
    return img_rows, f_rows
