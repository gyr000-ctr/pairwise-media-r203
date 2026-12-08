
"""基准脚本：打印耗时、路数/元素计数、峰值额外缓冲。"""
import time
import tracemalloc

import cases
import core


def _pair(a, b):
    out = []
    i = j = 0
    na, nb = len(a), len(b)
    while i < na and j < nb:
        if a[i] <= b[j]:
            out.append(a[i])
            i += 1
        else:
            out.append(b[j])
            j += 1
    if i < na:
        out.extend(a[i:])
    if j < nb:
        out.extend(b[j:])
    return out


def merge_slow(runs):
    """现状：每来一路就并进累积结果，累积结果每轮被整份重拷一遍。"""
    merged = []
    for r in runs:
        merged = _pair(merged, r)
    return merged


def fill_slow(runs, out):
    merged = merge_slow(runs)
    out[:] = merged
    del merged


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


def aux_peak(call, runs, total):
    """只计额外缓冲：输出缓冲在统计区间外预分配。"""
    buf = [0] * total
    tracemalloc.start()
    tracemalloc.reset_peak()
    call(runs, buf)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak


def main():
    big = cases.runs("wide")
    total = sum(len(r) for r in big)
    bt = time_call(lambda: merge_slow(big))
    buf = [0] * total
    rt = time_call(lambda: core.merge_into(big, buf))
    mid = cases.runs("mixed")
    mid_total = sum(len(r) for r in mid)
    baux = aux_peak(fill_slow, mid, mid_total)
    raux = aux_peak(lambda runs_, buf_: core.merge_into(runs_, buf_), mid, mid_total)
    print("runs=%d  elems=%d" % (len(big), total))
    print("baseline ms=%.3f   index ms=%.3f   speedup=%.1fx"
          % (bt * 1e3, rt * 1e3, bt / max(rt, 1e-9)))
    print("aux baseline=%d B   index=%d B   ratio=%.2f"
          % (baux, raux, raux / max(baux, 1)))


if __name__ == "__main__":
    main()
