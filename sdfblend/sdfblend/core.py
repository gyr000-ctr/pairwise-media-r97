"""sdfblend 核心 API（初始未实现，仅标准库）。"""


class SdfBlend:
    def __init__(self, k):
        """构造"""
        raise NotImplementedError

    def union(self, a, b):
        """并"""
        raise NotImplementedError

    def smooth(self, a, b, k):
        """平滑并"""
        raise NotImplementedError
