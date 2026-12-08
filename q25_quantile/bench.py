
"""基准脚本：打印秩误差、元素计数、峰值常驻、耗时。"""
import bisect
import time
import tracemalloc

import cases
import core


def truth(values):
    sv = sorted(values)
    return sv, len(sv)


def rank_err(sv, est, q):
    """允许重值：估计值对应的秩区间只要盖住目标秩就算命中。"""
    lo = bisect.bisect_left(sv, est)
    hi = bisect.bisect_right(sv, est)
    target = q * len(sv)
    return max(0.0, lo - target, target - hi) / len(sv)


def sort_slow(values):
    """现状：整条流缓下来再排序取位。"""
    sv = sorted(values)
    n = len(sv)
    return [sv[min(n - 1, int(q * n))] for q in cases.quantiles()]


def time_call(fn, *args):
    best = None
    reps = 1
    for _ in range(3):
        t0 = time.perf_counter()
        for _ in range(reps):
            fn(*args)
        dt = (time.perf_counter() - t0) / reps
        best = dt if best is None else min(best, dt)
        if best >= 0.05:
            return best
        reps = max(1, int(0.05 / max(best, 1e-6)) + 1)
    return best


def peak_of(call, values):
    data = list(values)

    def run():
        call(data)

    tracemalloc.start()
    tracemalloc.reset_peak()
    run()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak


def sweep(values):
    s = core.new()
    for x in values:
        core.push(s, x)
    return core.query(s, cases.quantiles())


def main():
    vals = cases.values("uniform")
    sv, n = truth(vals)
    qs = cases.quantiles()
    base = sort_slow(vals)
    got = sweep(vals)
    berr = max(rank_err(sv, e, q) for e, q in zip(base, qs))
    rerr = max(rank_err(sv, e, q) for e, q in zip(got, qs))
    bms = time_call(sort_slow, vals)
    rms = time_call(sweep, vals)
    bpeak = peak_of(sort_slow, vals)
    rpeak = peak_of(sweep, vals)
    print("n=%d  quantiles=%d" % (n, len(qs)))
    print("baseline rank_err=%.4f  ms=%.3f  peak=%d B" % (berr, bms * 1e3, bpeak))
    print("index    rank_err=%.4f  ms=%.3f  peak=%d B" % (rerr, rms * 1e3, rpeak))


if __name__ == "__main__":
    main()
