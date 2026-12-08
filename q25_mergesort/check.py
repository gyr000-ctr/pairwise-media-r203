
"""公开检查：只验性质与预算，隐藏构造在验收侧注入。"""
import random
import sys

import bench
import cases
import core


def fail(msg):
    print("FAIL", msg)
    sys.exit(1)


def naive(shape):
    return sorted(x for r in shape for x in r)


def main():
    rs = cases.runs("mixed")
    total = sum(len(r) for r in rs)
    out = [-1] * total
    core.merge_into(rs, out)
    if out != naive(rs):
        fail("合并结果与源数据不一致")

    # 性质 1：各种极端形状（含空路、单路、全等值）
    for shape in ([[1, 4, 9]], [[], [2, 5], [], [1, 8]], [[5], [5], [5, 5]], [[], []]):
        t = sum(len(r) for r in shape)
        buf = [0] * t
        core.merge_into(shape, buf)
        if buf != naive(shape):
            fail("形状 %r 下合并结果错误" % (shape,))

    # 性质 2：隐藏构造（验收侧随机，仓库里看不到）
    rnd = random.Random(20261209)
    hid = []
    for _ in range(17):
        m = rnd.randint(0, 40)
        hid.append(sorted(rnd.randrange(60) for _ in range(m)))
    t = sum(len(r) for r in hid)
    buf = [None] * t
    core.merge_into(hid, buf)
    if buf != naive(hid):
        fail("隐藏构造下合并结果错误")

    # 性质 3：缓冲长度不符必须报错
    try:
        core.merge_into([[1, 2]], [0])
        fail("输出缓冲长度不符时未报错")
    except ValueError:
        pass

    # 预算 1：大路数下加速 8 倍以上
    big = cases.runs("wide")
    n = sum(len(r) for r in big)
    bt = bench.time_call(lambda: bench.merge_slow(big))
    buf = [0] * n
    rt = bench.time_call(lambda: core.merge_into(big, buf))
    if bt / max(rt, 1e-9) < 8.0:
        fail("加速比只有 %.1f 倍，未达到 8 倍" % (bt / max(rt, 1e-9)))

    # 预算 2：峰值额外缓冲不超过 64 KB
    mid = cases.runs("mixed")
    m = sum(len(r) for r in mid)
    raux = bench.aux_peak(lambda runs_, buf_: core.merge_into(runs_, buf_), mid, m)
    baux = bench.aux_peak(bench.fill_slow, mid, m)
    if raux > 65536:
        fail("峰值额外缓冲 %d 字节，超过 64 KB（基准为 %d 字节）" % (raux, baux))

    print("OK mergesort speedup=%.1fx aux=%d B (baseline %d B)"
          % (bt / max(rt, 1e-9), raux, baux))
    sys.exit(0)


if __name__ == "__main__":
    main()
