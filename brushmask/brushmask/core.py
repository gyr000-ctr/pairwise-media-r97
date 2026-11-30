"""brushmask 核心 API（初始未实现，仅标准库）。"""


class BrushMask:
    def __init__(self, w, h, mode):
        """构造"""
        raise NotImplementedError

    def stamp(self, mask, x, y, radius):
        """印章"""
        raise NotImplementedError

    def falloff(self, r, radius):
        """软边"""
        raise NotImplementedError
