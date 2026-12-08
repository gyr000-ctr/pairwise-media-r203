
"""公开检查：只验性质与预算，隐藏构造在验收侧注入。"""
import math
import sys
from fractions import Fraction

import bench
import cases
import core


def fail(msg):
    print("FAIL", msg)
    sys.exit(1)


def scale_of(vec):
    big = 1.0
    for x in vec:
        if abs(x) > big:
            big = abs(x)
    return big


def worst(a, b):
    s = scale_of(b)
    w = 0.0
    for x, y in zip(a, b):
        d = abs(x - y) / s
        if d > w:
            w = d
    return w


def main():
    micro, per, L = cases.batches("mixed")
    samples = cases.flat(micro)
    once = core.step_once(samples)
    if len(once) != L:
        fail("结果向量长度不对")

    # 性质 1：任意切分与一次性计算一致
    full = core.step_accum(micro)
    if worst(full, once) > 1e-12:
        fail("40 个微批的累积结果与一次性计算偏差 %.3e" % worst(full, once))
    for parts in (1, 3, 7):
        cut = [samples[i * len(samples) // parts:(i + 1) * len(samples) // parts]
               for i in range(parts)]
        if worst(core.step_accum(cut), once) > 1e-12:
            fail("%d 个微批的累积结果与一次性计算偏差 %.3e" % (parts, worst(core.step_accum(cut), once)))

    # 性质 2：样本顺序不影响一次性计算的结果
    rev = list(reversed(samples))
    if worst(core.step_once(rev), once) > 1e-15:
        fail("打乱样本顺序后一次性计算结果变化: %.3e" % worst(core.step_once(rev), once))

    # 性质 3：隐藏构造（小规模，用精确有理数求真值）
    rnd = __import__("random").Random(20261209)
    hid = []
    for i in range(120):
        row = []
        for j in range(8):
            big = 1e8 if (i + j) % 2 else -1e8
            row.append(big + rnd.uniform(-1e-3, 1e-3))
        hid.append(row)
    truth = [float(sum(Fraction(s[i]) for s in hid) / len(hid)) for i in range(8)]
    if worst(core.step_accum([hid[:40], hid[40:90], hid[90:]]), truth) > 1e-12:
        fail("隐藏构造下累积结果与精确真值偏差 %.3e"
             % worst(core.step_accum([hid[:40], hid[40:90], hid[90:]]), truth))

    # 性质 4：异常与空批
    try:
        core.step_accum([[[1.0, 2.0]], [[1.0]]])
        fail("样本长度不一致时未报错")
    except ValueError:
        pass
    if core.step_accum([]) != []:
        fail("空批应返回空列表")

    # 预算 1：额外缓冲不超过 32 KB（一次性计算与累积都算）
    micro2, _per, _L = cases.batches("mixed")
    peak_a = bench.aux_peak(core.step_accum)
    peak_b = bench.aux_peak(lambda m: core.step_once(cases.flat(m)))
    if peak_a > 32768 or peak_b > 32768:
        fail("额外缓冲 %d / %d 字节，超过 32 KB" % (peak_a, peak_b))

    # 预算 2：与一次性计算的相对误差不超过 1e-12（复用 bench 的两条口径）
    err = bench.rel_err(core.step_accum(micro2), core.step_once(cases.flat(micro2)))
    if err > 1e-12:
        fail("累积与一次性计算的相对误差 %.3e，超过 1e-12" % err)

    print("OK gradcheck err=%.1e aux=%d B" % (err, max(peak_a, peak_b)))
    sys.exit(0)


if __name__ == "__main__":
    main()
