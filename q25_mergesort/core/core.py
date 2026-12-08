
"""多路归并（现象：逐层两两合并，每层把全部元素重拷一遍）。"""


def merge_into(runs, out):
    """runs 是若干条已升序排好的序列，out 是预分配的输出缓冲（长度等于元素总数）。

    要求原地填满 out，相等元素保持各条序列原有的先后；缓冲长度与元素总数不一致时
    抛 ValueError；元素总数为 0 时不做任何事。
    """
    raise NotImplementedError
