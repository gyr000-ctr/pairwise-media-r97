"""texdecay 核心 API（初始未实现，仅标准库）。"""


class TexDecay:
    def __init__(self, rate, threshold):
        """构造"""
        raise NotImplementedError

    def weights(self, freq):
        """磨损权重"""
        raise NotImplementedError

    def apply(self, image, freq):
        """老化"""
        raise NotImplementedError
