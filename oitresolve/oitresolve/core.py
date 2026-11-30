"""oitresolve 核心 API（初始未实现，仅标准库）。"""


class OitResolve:
    def __init__(self, w):
        """构造"""
        raise NotImplementedError

    def resolve(self, fragments):
        """合成"""
        raise NotImplementedError

    def weight(self, depth):
        """深度权重"""
        raise NotImplementedError
