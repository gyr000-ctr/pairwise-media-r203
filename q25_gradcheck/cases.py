
"""输入生成（运行时按种子随机，含未公开的隐藏参数）。"""
import random

_SHAPE = {
    "tiny": (6, 3, 8),
    "mixed": (40, 9, 48),
    "wide": (17, 23, 96),
    "cold": (80, 5, 32),
}


def batches(case="mixed", seed=7):
    """返回 (微批列表, 每微批样本数, 向量长度)。

    取值量级混合：同号的极大分量成对出现，真值落在很小的一侧。
    """
    if case not in _SHAPE:
        raise ValueError(case)
    parts, per, L = _SHAPE[case]
    rnd = random.Random(seed)
    total = parts * per
    if total % 2:
        total += 1
    half = total // 2
    mag = [rnd.uniform(5e8, 1e9) for _ in range(L)]
    samples = []
    for i in range(total):
        sign = 1.0 if i < half else -1.0
        row = []
        for j in range(L):
            row.append(sign * mag[j] + rnd.uniform(-1e-3, 1e-3))
        samples.append(row)
    micro = [samples[i * total // parts:(i + 1) * total // parts] for i in range(parts)]
    return micro, per, L


def flat(micro):
    return [s for part in micro for s in part]
