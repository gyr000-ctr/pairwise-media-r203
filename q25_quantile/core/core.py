
"""流式分位数估计（现象：小样本上高分位位置不稳，现有做法把整条流缓存下来再排序）。"""


def new():
    """新建一个空的估计器，后续由 push 逐点喂入。"""
    raise NotImplementedError


def push(state, value):
    """喂入一个数值点，只允许顺序遍历一遍。"""
    raise NotImplementedError


def query(state, qs):
    """返回与 qs 等长的估计值列表（qs 是 0 到 1 之间的比例）。"""
    raise NotImplementedError
