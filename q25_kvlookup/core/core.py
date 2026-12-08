
"""批量键值查找（现象：一批查询要反复扫全表，源表与答案缓存还同时常驻）。"""


def load(rows):
    """rows 是 (键, 值) 有序对列表，返回承载索引的句柄。

    同一个键出现多次时以最后一次写入为准；rows 为空时返回可以正常查询的空索引。
    """
    raise NotImplementedError


def lookup(index, keys):
    """返回与 keys 等长的值列表，查不到的键填 -1；keys 为空时返回空列表。"""
    raise NotImplementedError
