
"""流式日志切分与字段解析（现象：切点落在字段中间或字符中间就会丢行、串行）。"""


class Splitter(object):
    """逐块喂入字节流，按行切分并解析字段；任意切分点都必须与一次性喂入等价。"""

    def __init__(self):
        raise NotImplementedError

    def feed(self, chunk):
        """喂入一段字节，返回这段输入后已经完整的记录列表。"""
        raise NotImplementedError

    def flush(self):
        """结束输入，返回最后一条没有行尾换行的记录（若有）。"""
        raise NotImplementedError

    def stats(self):
        """返回计数：scan 是为判定行边界检查过的字节数（不含字段切分），bytes 是累计输入字节，
        pending_peak 是挂起缓冲的峰值字节数，lines 是已产出的记录数。"""
        raise NotImplementedError
