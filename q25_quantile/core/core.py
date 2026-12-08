"""流式分位数估计：单遍、有界内存的 GK 压缩摘要。

对外只暴露 new/push/query 三个入口，具体实现见 core.gk。
"""

from .gk import Estimator, EPSILON, BUFFER_SIZE

__all__ = ["new", "push", "query", "Estimator", "EPSILON", "BUFFER_SIZE"]


def new(**kwargs):
    """新建一个空的估计器。"""
    return Estimator(**kwargs)


def push(state, value):
    """喂入一个数值点，只允许顺序遍历一遍。"""
    state.push(value)


def query(state, qs):
    """返回与 qs 等长的估计值列表。"""
    return state.query(qs)
