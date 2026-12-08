
"""输入生成（运行时按种子随机，含未公开的隐藏参数）。"""
import random

_HOST = ("web-3", "db-11", "cache-7", "gw-2", "边缘-1")
_PATH = ("/a/b", "/api/v2/items", "/health", "/static/logo.png", "/用户/登录")


def log(case="mixed", seed=7):
    """返回一段逐字节日志文本（含多字节字符、两种换行、结尾可能没有换行）。"""
    rnd = random.Random(seed)
    if case == "tiny":
        n, width = 3, 0
    elif case == "mixed":
        n, width = 800, 6
    elif case == "wide":
        n, width = 2000, 9
    elif case == "cold":
        n, width = 1200, 5
    else:
        raise ValueError(case)
    out = bytearray()
    for i in range(n):
        line = "2026-12-09T10:%02d:%02dZ h=%s s=%d c=%d p=%s u=%s" % (
            (i // 60) % 60, i % 60, rnd.choice(_HOST), rnd.choice((200, 200, 304, 404, 503)),
            rnd.randrange(1, 999), rnd.choice(_PATH), "用户%d" % rnd.randrange(1, 99))
        if width and len(line) > 40:
            line = line[: width * 10]
        out += line.encode("utf-8")
        out += b"\r\n" if i % 37 == 0 else b"\n"
        if i % 53 == 0:
            out += b"\n"
    if n % 3 == 0:
        out = out[:-1] if out.endswith(b"\n") else out
    return bytes(out)


def chunks(data, size=97):
    """按固定步长切块。"""
    return [data[i:i + size] for i in range(0, len(data), size)]


def random_chunks(data, seed=3, low=1, high=257):
    """按随机步长切块（切点会落在字段与多字节字符中间）。"""
    rnd = random.Random(seed)
    out = []
    i = 0
    while i < len(data):
        step = rnd.randint(low, high)
        out.append(data[i:i + step])
        i += step
    return out
