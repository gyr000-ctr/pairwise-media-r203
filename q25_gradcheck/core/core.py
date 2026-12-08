
"""梯度累积（现象：按微批累积出来的梯度与一次性算出来的对不上）。"""


def step_once(samples):
    """samples 是一批样本，每个样本是等长浮点向量，返回逐元素求平均后的向量。"""
    raise NotImplementedError


def step_accum(micro_batches):
    """micro_batches 是微批列表，每个微批是样本列表，返回与 step_once 完全等价的结果。

    任意切分方式都必须给出同一个值；样本长度不一致抛 ValueError；空批返回空列表。
    """
    raise NotImplementedError
