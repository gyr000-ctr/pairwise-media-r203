
"""基准脚本：打印耗时、查询计数、峰值常驻内存。"""
import gc
import time
import tracemalloc

import cases
import core

_MISS = object()


def build_slow(rows, keys):
    """现状：整张源表常驻，另外给这一批查询建一张答案记忆表。"""
    memo = {}
    for k in keys:
        memo[k] = _MISS
    return {"rows": rows, "memo": memo}


def lookup_slow(state, keys):
    rows = state["rows"]
    memo = state["memo"]
    out = []
    for k in keys:
        v = memo.get(k, _MISS)
        if v is not _MISS:
            out.append(v)
            continue
        v = -1
        for kk, vv in rows:
            if kk == k:
                v = vv
        memo[k] = v
        out.append(v)
    return out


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


def retained(loader, case="mixed"):
    """只计常驻：源表在统计区间内建好后立刻丢弃调用方引用。"""
    tracemalloc.start()
    rows = cases.table(case)
    keys = cases.queries(case)
    handle = loader(rows, keys)
    del rows, keys
    gc.collect()
    cur = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    handle = None
    return cur


def main():
    rows = cases.table("mixed")
    keys = cases.queries("mixed")
    bt = time_call(lambda: lookup_slow(build_slow(rows, keys), keys))
    rt = time_call(lambda: core.lookup(core.load(rows), keys))
    bm = retained(build_slow)
    rm = retained(lambda rows_, keys_: core.load(rows_))
    print("rows=%d  queries=%d" % (len(rows), len(keys)))
    print("baseline ms=%.3f   index ms=%.3f   speedup=%.1fx"
          % (bt * 1e3, rt * 1e3, bt / max(rt, 1e-9)))
    print("peak baseline=%d B   index=%d B   resident=%.1f%%"
          % (bm, rm, 100.0 * rm / max(bm, 1)))


if __name__ == "__main__":
    main()
