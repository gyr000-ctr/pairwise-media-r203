
"""基准脚本：打印扫描次数比、行数、峰值挂起缓冲、耗时。"""
import time
import tracemalloc

import cases
import core


def parse_line(line):
    if line[-1:] == b"\r":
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


def sweep_all_slow(chunks):
    """现状：整条流先拼成一份再切行（缓存全量）。"""
    buf = b"".join(chunks)
    recs = []
    for line in buf.split(b"\n"):
        rec = parse_line(line)
        if rec is not None:
            recs.append(rec)
    return recs


def drain_slow(chunks):
    """只保留未完成的那一行，产出即丢。"""
    buf = b""
    for ch in chunks:
        buf += ch
        parts = buf.split(b"\n")
        buf = parts.pop()
        for line in parts:
            parse_line(line)
    if buf:
        parse_line(buf)


def drain_fast(chunks):
    s = core.Splitter()
    for ch in chunks:
        s.feed(ch)
    s.flush()


def sweep_slow(chunks):
    """现状：每次喂入都把累积到现在的全部内容重扫一遍。"""
    buf = b""
    recs = []
    scan = 0
    total = 0
    for ch in chunks:
        total += len(ch)
        buf += ch
        scan += len(buf)
        parts = buf.split(b"\n")
        buf = parts.pop()
        for line in parts:
            rec = parse_line(line)
            if rec is not None:
                recs.append(rec)
    if buf:
        rec = parse_line(buf)
        if rec is not None:
            recs.append(rec)
    return recs, scan, total


def sweep_fast(chunks):
    s = core.Splitter()
    recs = []
    for ch in chunks:
        recs.extend(s.feed(ch))
    recs.extend(s.flush())
    st = s.stats()
    return recs, st["scan"], st["bytes"], st["pending_peak"]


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


def peak_bytes(fn, data):
    chunks = cases.random_chunks(data)
    buf = list(chunks)
    del chunks
    tracemalloc.start()
    tracemalloc.reset_peak()
    fn(buf)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak


def main():
    data = cases.log("wide")
    chunks = cases.random_chunks(data)
    bms = time_call(sweep_slow, cases.random_chunks(data, 3, 64, 512))
    rms = time_call(sweep_fast, chunks)
    _r, bscan, btotal = sweep_slow(cases.random_chunks(data, 3, 64, 512))
    _r, rscan, rtotal, pending = sweep_fast(chunks)
    bpeak = peak_bytes(sweep_all_slow, cases.log("wide"))
    rpeak = peak_bytes(drain_fast, cases.log("wide"))
    print("bytes=%d  chunks=%d  lines=%d" % (len(data), len(chunks), len(_r)))
    print("baseline scan/byte=%.2f  ms=%.3f  peak(全量缓存)=%d B"
          % (bscan / max(btotal, 1), bms * 1e3, bpeak))
    print("index    scan/byte=%.2f  ms=%.3f  peak=%d B  pending=%d B"
          % (rscan / max(rtotal, 1), rms * 1e3, rpeak, pending))


if __name__ == "__main__":
    main()
