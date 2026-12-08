
"""公开检查：只验性质与预算，隐藏构造在验收侧注入。"""
import random
import sys

import bench
import cases
import core


def fail(msg):
    print("FAIL", msg)
    sys.exit(1)


def main():
    rows = cases.table("mixed")
    keys = cases.queries("mixed")
    idx = core.load(rows)
    got = core.lookup(idx, keys)
    if len(got) != len(keys):
        fail("返回条数与查询条数不一致")

    # 性质 1：批量查询与逐条查询一致
    part = keys[:80]
    if [core.lookup(idx, [k])[0] for k in part] != core.lookup(idx, part):
        fail("批量查询与逐条查询结果不一致")

    # 性质 2：批次任意拆分不改变结果
    h = len(keys) // 3
    if (core.lookup(idx, keys[:h]) + core.lookup(idx, keys[h:2 * h])
            + core.lookup(idx, keys[2 * h:])) != got:
        fail("批次拆分后结果发生变化")

    # 性质 3：同一个键多次出现以最后一次写入为准；缺失键哨兵
    hid = [(3, 10), (1, 20), (3, 30), (-7, 40), (0, 0), (3, 50), (-7, 41)]
    i2 = core.load(hid)
    if core.lookup(i2, [3, 1, -7, 0, 8, 3]) != [50, 20, 41, 0, -1, 50]:
        fail("重复键未按最后一次写入生效，或缺失键哨兵不是 -1")
    if core.lookup(i2, []) != []:
        fail("空查询列表应返回空")

    # 性质 4：源表行序不影响结果
    sh = list(rows)
    random.Random(99).shuffle(sh)
    if core.lookup(core.load(sh), keys) != got:
        fail("打乱源表行序后结果变化")

    # 性质 5：空表
    if core.lookup(core.load([]), [1, 2, 3]) != [-1, -1, -1]:
        fail("空表查询应全部返回 -1")

    # 预算 1：同一批查询加速 8 倍以上
    bt = bench.time_call(lambda: bench.lookup_slow(bench.build_slow(rows, keys), keys))
    rt = bench.time_call(lambda: core.lookup(core.load(rows), keys))
    if bt / max(rt, 1e-9) < 8.0:
        fail("加速比只有 %.1f 倍，未达到 8 倍" % (bt / max(rt, 1e-9)))

    # 预算 2：常驻内存不超过基准的 60%
    bm = bench.retained(bench.build_slow)
    rm = bench.retained(lambda rows_, keys_: core.load(rows_))
    if rm > 0.6 * bm:
        fail("常驻内存 %d 字节，超过基准 %d 字节的 60%%" % (rm, bm))

    print("OK kvlookup speedup=%.1fx resident=%.1f%%"
          % (bt / max(rt, 1e-9), 100.0 * rm / max(bm, 1)))
    sys.exit(0)


if __name__ == "__main__":
    main()
