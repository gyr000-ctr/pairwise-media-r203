
"""公开检查：只验性质与预算，隐藏构造在验收侧注入。"""
import bisect
import random
import sys
import tracemalloc

import cases
import core


def fail(msg):
    print("FAIL", msg)
    sys.exit(1)


def rank_err(sv, est, q):
    """允许重值：估计值对应的秩区间只要盖住目标秩就算命中。"""
    lo = bisect.bisect_left(sv, est)
    hi = bisect.bisect_right(sv, est)
    target = q * len(sv)
    return max(0.0, lo - target, target - hi) / len(sv)


def check_case(name, values, tol=0.02):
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
    if worst > tol:
        fail("%s 的秩误差 %.4f，超过 %.2f" % (name, worst, tol))
    return worst


def main():
    worst = 0.0
    for case in ("uniform", "skewed", "scaled", "dups", "tiny"):
        worst = max(worst, check_case(case, cases.values(case)))

    # 隐藏构造（验收侧随机，仓库里看不到）
    rnd = random.Random(20261209)
    hid = [rnd.gauss(-50.0, 1.0) if rnd.random() < 0.7 else rnd.gauss(50.0, 3.0)
           for _ in range(9000)]
    worst = max(worst, check_case("hidden-bimodal", hid))
    worst = max(worst, check_case("hidden-constant", [7.0] * 500))
    worst = max(worst, check_case("hidden-tiny", [float(i) * 1.5 for i in range(180)]))

    # 放大不漂移：整条流乘 1e5 后，估计值的秩误差同样达标
    base = cases.values("uniform")
    worst = max(worst, check_case("hidden-scaled", [x * 1e5 for x in base]))

    # 预算 1：单遍（只喂一次，点数必须等于输入点数）与峰值常驻不超过 32 KB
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
    if peak > 32768:
        fail("峰值常驻 %d 字节，超过 32 KB" % peak)

    # 预算 2：同一份数据换个种子重放，估计位置不能跳
    alt = cases.values("uniform", seed=4242)
    sv = sorted(alt)
    s2 = core.new()
    for x in alt:
        core.push(s2, x)
    got = core.query(s2, cases.quantiles())
    for e, q in zip(got, cases.quantiles()):
        if rank_err(sv, e, q) > 0.02:
            fail("换种子后秩误差 %.4f，超过 0.02" % rank_err(sv, e, q))

    print("OK quantile rank_err=%.4f peak=%d B" % (worst, peak))
    sys.exit(0)


if __name__ == "__main__":
    main()
