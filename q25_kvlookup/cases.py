
"""输入生成（运行时按种子随机，含未公开的隐藏参数）。"""
import random

_SPAN = {
    "small": (240, 10 ** 3, 0),
    "mixed": (900, 10 ** 6, 0),
    "sign": (600, 500, 1),
    "cold": (1400, 10 ** 7, 0),
}


def table(case="mixed", seed=7):
    """键值对列表；绝大部分用例里键是唯一的。"""
    rnd = random.Random(seed)
    if case == "dense":
        rows = []
        for k in range(60):
            for _ in range(rnd.randint(1, 6)):
                rows.append((k, rnd.randrange(-10 ** 6, 10 ** 6)))
        rnd.shuffle(rows)
        return rows
    if case not in _SPAN:
        raise ValueError(case)
    n, span, signed = _SPAN[case]
    lo = -span if signed else 0
    keys = rnd.sample(range(lo, span), n)
    return [(k, rnd.randrange(-10 ** 9, 10 ** 9)) for k in keys]


def queries(case="mixed", count=1200, seed=11):
    """一批待查键；每五个里有一个确定不在表里。"""
    rnd = random.Random(seed)
    if case not in _SPAN:
        raise ValueError(case)
    _n, span, signed = _SPAN[case]
    lo = -span if signed else 0
    out = []
    for i in range(count):
        if i % 5 == 4:
            out.append(span + rnd.randrange(1, 10 ** 6))
        else:
            out.append(rnd.randrange(lo, span))
    return out
