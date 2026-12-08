
"""公开检查：只验性质与预算，隐藏构造在验收侧注入。"""
import random
import sys
import tracemalloc

import bench
import cases
import core


def fail(msg):
    print("FAIL", msg)
    sys.exit(1)


def one_shot(data):
    s = core.Splitter()
    recs = s.feed(data)
    recs.extend(s.flush())
    return recs, s.stats()


def main():
    # 性质 1：任意切分与一次性喂入完全等价（含 1 字节切分与随机切分）
    for case in ("tiny", "mixed"):
        data = cases.log(case)
        ref, _st = one_shot(data)
        for chunks in (cases.chunks(data, 1), cases.chunks(data, 7),
                       cases.chunks(data, 97), cases.random_chunks(data),
                       cases.random_chunks(data, 9, 1, 4096)):
            s = core.Splitter()
            got = []
            for ch in chunks:
                got.extend(s.feed(ch))
            got.extend(s.flush())
            if got != ref:
                fail("case=%s 切块后结果与一次性喂入不一致（%d 条 vs %d 条）"
                     % (case, len(got), len(ref)))
            if len(chunks) != 1 and s.stats()["lines"] != len(got):
                fail("case=%s 统计里的行数与实际产出一致性不成立" % case)

    # 性质 2：隐藏构造（两种换行、多字节字符被切开、结尾无换行、空行）
    hid = (b"2026-12-09T00:00:01Z h=web-3 s=200 c=7 p=/a/b u=\xe7\x94\xa8\xe6\x88\xb71\r\n"
           b"\r\n"
           b"2026-12-09T00:00:02Z h=db-11 s=503 c=1 p=/api/v2/items u=\xe8\xbe\xb9\xe7\xbc\x9801\n"
           b"2026-12-09T00:00:03Z h=gw-2 s=304 c=42 p=/health u=root")
    want = [
        {"ts": "2026-12-09T00:00:01Z", "h": "web-3", "s": 200, "c": 7, "p": "/a/b", "u": "用户1"},
        {"ts": "2026-12-09T00:00:02Z", "h": "db-11", "s": 503, "c": 1,
         "p": "/api/v2/items", "u": "边缘01"},
        {"ts": "2026-12-09T00:00:03Z", "h": "gw-2", "s": 304, "c": 42, "p": "/health", "u": "root"},
    ]
    s = core.Splitter()
    got = []
    for i in range(len(hid)):
        got.extend(s.feed(hid[i:i + 1]))
    got.extend(s.flush())
    if got != want:
        fail("逐字节喂入的隐藏样本解析结果不对：%r" % (got,))

    # 预算 1：每字节扫描次数不超过 1.5 次
    data = cases.log("wide")
    chunks = cases.random_chunks(data)
    s = core.Splitter()
    got = []
    for ch in chunks:
        got.extend(s.feed(ch))
    got.extend(s.flush())
    st = s.stats()
    if st["bytes"] != len(data):
        fail("统计里的字节数与输入不等")
    ratio = st["scan"] / max(st["bytes"], 1)
    if ratio > 1.5:
        fail("每字节扫描 %.2f 次，超过 1.5 次" % ratio)
    if st["pending_peak"] > 4096:
        fail("峰值挂起缓冲 %d 字节，超过 4096 字节" % st["pending_peak"])

    # 预算 2：真实峰值常驻不超过 96 KB（整条流缓存下来会直接超标）
    buf = list(cases.random_chunks(cases.log("wide")))
    tracemalloc.start()
    tracemalloc.reset_peak()
    bench.drain_fast(buf)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    if peak > 98304:
        fail("峰值常驻 %d 字节，超过 96 KB" % peak)

    print("OK streamlog scan/byte=%.2f pending=%d peak=%d" % (ratio, st["pending_peak"], peak))
    sys.exit(0)


if __name__ == "__main__":
    main()
