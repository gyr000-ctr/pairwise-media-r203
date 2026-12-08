
"""基准脚本：打印两种算法的偏差、元素计数、峰值额外缓冲、耗时。"""
import struct
import time
import tracemalloc

import cases
import core


def _f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def once_slow(samples):
    n = len(samples)
    L = len(samples[0])
    return [_f32(sum(s[i] for s in samples) / n) for i in range(L)]


def accum_slow(parts):
    acc = None
    cnt = 0
    for part in parts:
        if not part:
            continue
        m = len(part)
        L = len(part[0])
        mean = [_f32(sum(s[i] for s in part) / m) for i in range(L)]
        if acc is None:
            acc = mean
            cnt = 1
        else:
            acc = [_f32((acc[i] * cnt + mean[i]) / (cnt + 1)) for i in range(L)]
            cnt += 1
    return acc or []


def rel_err(a, b):
    scale = 1.0
    for x in b:
        if abs(x) > scale:
            scale = abs(x)
    worst = 0.0
    for x, y in zip(a, b):
        d = abs(x - y) / scale
        if d > worst:
            worst = d
    return worst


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


def aux_peak(call):
    data = cases.batches("mixed")
    micro = data[0]

    def run():
        call(micro)

    tracemalloc.start()
    tracemalloc.reset_peak()
    run()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak


def main():
    micro, per, L = cases.batches("mixed")
    samples = cases.flat(micro)
    base_err = rel_err(accum_slow(micro), once_slow(samples))
    idx_err = rel_err(core.step_accum(micro), core.step_once(samples))
    bms = time_call(lambda: accum_slow(micro))
    rms = time_call(lambda: core.step_accum(micro))
    bpeak = aux_peak(accum_slow)
    rpeak = aux_peak(core.step_accum)
    print("micro_batches=%d  samples=%d  len=%d" % (len(micro), len(samples), L))
    print("baseline err=%.3e  ms=%.3f  peak=%d B" % (base_err, bms * 1e3, bpeak))
    print("index    err=%.3e  ms=%.3f  peak=%d B" % (idx_err, rms * 1e3, rpeak))


if __name__ == "__main__":
    main()
