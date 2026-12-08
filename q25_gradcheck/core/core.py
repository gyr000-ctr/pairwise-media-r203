"""梯度累积：任意微批切分 / 样本顺序下都与一次性逐元素平均等价。

实现要点
--------
* 求和使用标准库 :func:`math.fsum`（Shewchuk 精确部分和算法，返回输入浮点
  精确之和的最近舍入值）。它在遍历过程中只维护少量互不重叠的部分和，
  不需要把整批样本拼成一份，额外缓冲与向量长度同阶（O(L)）。
* ``step_once`` 与 ``step_accum`` 走同一条“逐坐标 fsum + 样本数归一化”
  路径：微批只是遍历的嵌套结构，不改变标量喂入顺序，因此任意切分给出
  同一个结果；fsum 的正确舍入又使结果与样本顺序无关。
* 长度校验在求和前完成；外层空批（或所有微批都为空）返回 ``[]``；
  任一样本向量长度与首个样本不一致时抛 ``ValueError``。
"""

import math

__all__ = ["step_once", "step_accum"]


def _check_lengths(rows_iter, expected=None):
    """遍历样本，校验等长并返回 (样本数, 向量长度)。

    ``rows_iter`` 是一个可重复遍历的样本序列（step_once 的 samples，
    或 step_accum 里展平后的微批嵌套结构）。
    """
    n = 0
    length = expected
    for row in rows_iter:
        try:
            row_len = len(row)
        except TypeError:
            raise ValueError("样本必须是等长的浮点向量，遇到不可求长度的样本: %r" % (row,))
        if length is None:
            length = row_len
        elif row_len != length:
            raise ValueError(
                "样本向量长度不一致: 期望 %d，遇到 %d（第 %d 个样本）"
                % (length, row_len, n)
            )
        n += 1
    return n, length if length is not None else 0


def _means_from_scalars(scalar_iter_factory, n, length):
    """对每个坐标做一次精确求和并除以样本数。

    ``scalar_iter_factory(j)`` 返回第 j 个坐标的标量迭代器；这里每个
    坐标单独跑一遍 fsum，任一时刻只有一个 fsum 的部分和状态存活。
    """
    if n == 0 or length == 0:
        return []
    return [math.fsum(scalar_iter_factory(j)) / n for j in range(length)]


def step_once(samples):
    """samples 是一批样本，每个样本是等长浮点向量，返回逐元素求平均后的向量。"""
    # 直接在原结构上校验与遍历，不复制样本数据；仅对一次性可迭代对象
    # 物化为“行引用”列表（不复制任何浮点标量），保证后续可重复遍历。
    if not isinstance(samples, (list, tuple)):
        samples = list(samples)
    n, length = _check_lengths(samples)
    if n == 0:
        return []
    return _means_from_scalars(lambda j: (row[j] for row in samples), n, length)


def step_accum(micro_batches):
    """micro_batches 是微批列表，每个微批是样本列表，返回与 step_once 等价的结果。

    任意切分方式都必须给出同一个值；样本长度不一致抛 ValueError；空批返回空列表。
    """
    # 外层为空（含 None 之外的空序列）：按约定返回空列表。
    try:
        outer_len = len(micro_batches)
    except TypeError:
        # 兼容一次性可迭代对象：物化为外层列表（只保存微批引用，缓冲极小）。
        micro_batches = list(micro_batches)
        outer_len = len(micro_batches)
    if outer_len == 0:
        return []

    # 展平视角仅用于长度校验（不复制任何浮点数据）。
    def _all_rows():
        for part in micro_batches:
            for row in part:
                yield row

    n, length = _check_lengths(_all_rows())
    if n == 0:
        # 所有微批都是空批：没有任何样本，结果向量无长度可言。
        return []

    # 关键：fsum 的输入直接来自微批嵌套遍历，而不是先把整批拼成一份。
    def _column(j):
        for part in micro_batches:
            for row in part:
                yield row[j]

    return _means_from_scalars(_column, n, length)
