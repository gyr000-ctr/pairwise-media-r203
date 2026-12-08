
"""输入生成（运行时按种子随机）。"""
import random

_SIZE = {"uniform": 3000, "skewed": 3000, "tiny": 200}


def values(case="uniform", seed=7):
    """一条只能顺序读一遍的数值流（这里先物化成列表，由调用方决定怎么喂）。"""
    if case not in _SIZE:
        raise ValueError(case)
    n = _SIZE[case]
    rnd = random.Random(seed)
    if case == "uniform":
        return [rnd.uniform(-1.0, 1.0) for _ in range(n)]
    if case == "skewed":
        return [rnd.expovariate(1.0) ** 3 for _ in range(n)]
    return [float(rnd.randrange(1000)) for _ in range(n)]


def quantiles():
    return [0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99]
