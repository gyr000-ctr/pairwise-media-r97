"""glyphcache 核心 API（初始未实现，仅标准库）。"""


class GlyphCache:
    def __init__(self, budget):
        """构造"""
        raise NotImplementedError

    def get(self, ch, area):
        """请求"""
        raise NotImplementedError

    def usage(self):
        """已用面积"""
        raise NotImplementedError

    def allocations(self):
        """分配次数"""
        raise NotImplementedError
