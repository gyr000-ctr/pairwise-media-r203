
"""公开检查：只验性质与预算，隐藏构造在验收侧注入。"""
import bisect
import random
import sys
import tracemalloc

import cases
import core

TOL = 0.02
PEAK_LIMIT = 32768


def fail(msg):
    print("FAIL", msg)
    sys.exit(1)


def rank_err(sv, est, q):
    """允许重值：估计值对应的秩区间只要盖住目标秩就算命中。"""
    lo = bisect.bisect_left(sv, est)
    hi = bisect.bisect_right(sv, est)
    target = q * len(sv)
    return max(0.0, lo - target, target - hi) / len(sv)


def check_case(name, values):
    qs = cases.quantiles()
    sv = sorted(values)
    s = core.new()
    for x in values:
        core.push(s, x)
    got = core.query(s, qs)
    if len(got) != len(qs):
        fail("%s 返回条数与分位点数不一致" % name)
    if got != sorted(got):
        fail("%s 的估计值不随分位比例单调" % name)
    if got[0] < sv[0] - 1e-12 or got[-1] > sv[-1] + 1e-12:
        fail("%s 的估计值落在数据范围之外" % name)
    worst = 0.0
    for e, q in zip(got, qs):
        err = rank_err(sv, e, q)
        if err > worst:
            worst = err
    if worst > TOL:
        fail("%s 的秩误差 %.4f，超过 %.3f" % (name, worst, TOL))
    return worst


def main():
    worst = 0.0
    for case in ("uniform", "skewed", "tiny"):
        worst = max(worst, check_case(case, cases.values(case)))

    # 隐藏构造：只是换随机种子与规模，验收侧才有
    rnd = random.Random(20261209)
    hid = [rnd.gauss(0.0, 1.0) for _ in range(2500)]
    worst = max(worst, check_case("hidden-a", hid))
    rnd = random.Random(20261210)
    hid2 = [rnd.expovariate(1.0) for _ in range(1600)]
    worst = max(worst, check_case("hidden-b", hid2))

    # 预算 1：单遍（每个点只喂一次）与峰值常驻不超过 32 KB
    vals = cases.values("uniform")
    data = list(vals)
    seen = [0]

    def stream():
        for x in data:
            seen[0] += 1
            yield x

    tracemalloc.start()
    tracemalloc.reset_peak()
    s = core.new()
    for x in stream():
        core.push(s, x)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    if seen[0] != len(data):
        fail("点数没有恰好消费一遍：%d / %d" % (seen[0], len(data)))
    if peak > PEAK_LIMIT:
        fail("峰值常驻 %d 字节，超过 32 KB" % peak)

    # 预算 2：同一份数据换个种子重放，估计位置不能跳
    alt = cases.values("uniform", seed=4242)
    sv = sorted(alt)
    s2 = core.new()
    for x in alt:
        core.push(s2, x)
    got = core.query(s2, cases.quantiles())
    replay = max(rank_err(sv, e, q) for e, q in zip(got, cases.quantiles()))
    if replay > TOL:
        fail("换种子后秩误差 %.4f，超过 %.3f" % (replay, TOL))
    worst = max(worst, replay)

    print("OK quantile rank_err=%.4f peak=%d B" % (worst, peak))
    sys.exit(0)


if __name__ == "__main__":
    main()
