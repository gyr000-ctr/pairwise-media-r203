"""流式日志切分与字段解析。

实现要点：

* 只在 ``feed`` 的增量块里查找换行（``\\n``），挂起缓冲里绝不含换行，
  因此同一字节的“行边界判定”最多只检查一次——扫描次数恒等于输入字节数
  （scan/byte = 1.0），不会随分块变小而重扫。
* 挂起缓冲（``_buf``）只保留“尚未遇到换行的那一行”，完整行一产出即丢弃，
  不会把整条流缓存下来；峰值挂起量与单行长度同阶。
* 字节按行边界整行拼装后才做 UTF-8 解码与字段切分，所以多字节字符即使在
  块边界被切开也不会乱码；字段中间被切开的行同样只有在整行到达后才解析。
* 换行兼容 ``\\r\\n`` 与 ``\\n``（行尾的 ``\\r`` 在整行解析时去掉），
  空行跳过，最后一行可以没有换行（由 ``flush`` 产出）。

对外接口与 ``bench.py`` 的 ``parse_line`` 语义保持一致，便于对照。
"""


def _parse_line(line):
    """把一整行字节解析成记录；空行（含仅 ``\\r``）返回 ``None``。"""
    if line.endswith(b"\r"):
        line = line[:-1]
    if not line:
        return None
    parts = line.decode("utf-8").split(" ")
    rec = {"ts": parts[0]}
    for tok in parts[1:]:
        if not tok:
            continue
        k, _, v = tok.partition("=")
        if k in ("s", "c"):
            rec[k] = int(v)
        else:
            rec[k] = v
    return rec


class Splitter(object):
    """逐块喂入字节流，按行切分并解析字段；任意切分点都必须与一次性喂入等价。"""

    def __init__(self):
        # 只保存“还没遇到换行的当前行”的原始字节（不含已产出的完整行）。
        self._buf = b""
        self._scan = 0          # 为判定行边界检查过的字节数（不含字段切分）
        self._bytes = 0         # 累计输入字节
        self._pending_peak = 0  # 挂起缓冲峰值字节
        self._lines = 0         # 已产出的记录数

    def _emit(self, line, out):
        rec = _parse_line(line)
        if rec is not None:
            out.append(rec)
            self._lines += 1

    def feed(self, chunk):
        """喂入一段字节，返回这段输入后已经完整的记录列表。"""
        if isinstance(chunk, (bytearray, memoryview)):
            chunk = bytes(chunk)
        elif not isinstance(chunk, bytes):
            raise TypeError("chunk must be bytes-like, got %r" % type(chunk))

        n = len(chunk)
        self._bytes += n
        # 挂起缓冲里不含换行，故只需在增量块里找换行：每字节只判定一次。
        self._scan += n

        pieces = chunk.split(b"\n")
        out = []

        if len(pieces) > 1:
            # pieces[0] 接续上次挂起的半行；pieces[-1] 是新的半行。
            self._emit(self._buf + pieces[0], out)
            for p in pieces[1:-1]:
                self._emit(p, out)
            self._buf = pieces[-1]
        else:
            # 本块没有换行：整块并入当前半行，等待后续输入或 flush。
            self._buf += chunk

        if len(self._buf) > self._pending_peak:
            self._pending_peak = len(self._buf)
        return out

    def flush(self):
        """结束输入，返回最后一条没有行尾换行的记录（若有）。"""
        out = []
        line = self._buf
        self._buf = b""
        if line:
            self._emit(line, out)
        return out

    def stats(self):
        """返回计数：scan 是为判定行边界检查过的字节数（不含字段切分），bytes 是累计输入字节，
        pending_peak 是挂起缓冲的峰值字节数，lines 是已产出的记录数。"""
        return {
            "scan": self._scan,
            "bytes": self._bytes,
            "pending_peak": self._pending_peak,
            "lines": self._lines,
        }
