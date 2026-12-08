
"""输入生成（运行时按种子随机，含未公开的隐藏参数）。"""
import random

_SHAPE = {
    "two": (2, 9000, 5000, 3),
    "mixed": (8, 24000, 20000, 5),
    "wide": (128, 120000, 600000, 7),
    "ragged": (5, 3000, 900, 11),
    "tiny": (4, 40, 12, 13),
}


def runs(case="mixed", seed=None):
    """若干条各自已升序排好的序列，元素会跨路重复。"""
    if case not in _SHAPE:
        raise ValueError(case)
    k, total, span, sd = _SHAPE[case]
    rnd = random.Random(sd if seed is None else seed)
    base = total // k
    out = []
    for i in range(k):
        m = base + (1 if i < total % k else 0)
        if case == "ragged" and i % 2:
            m = max(0, m // 7)
        part = [rnd.randrange(span) for _ in range(m)]
        part.sort()
        out.append(part)
    return out
