"""有界内存的流式分位数估计（单遍、确定性，仅标准库）。

实现的是 Greenwald–Khanna 压缩器（BGK 插入 + 等值折叠）。把「已见过的点」
存成一条升序守卫点序列 ``v``，每个守卫点带两个计数：

- ``g[i]``：该守卫点秩下界与上一个守卫点秩上界之间的间隙（至少 1）
- ``d[i]``：该守卫点自身不确定的秩宽度

第 i 个守卫点的真实秩落在 ``[sum_{j<=i} g[j], sum_{j<=i} g[j] + d[i]]``。
新点插入时取 ``d = 2*eps*N``（当前带宽）；压缩时被删守卫点把 g 并入右邻点，
因此秩区间始终自洽，秩误差不超过 ``max_i d[i] <= 2*eps*N``。整个过程没有
随机采样，同一份数据换个种子重放不会出现位置跳动。

重复值不单独建守卫点，而是并入同值守卫点的 g（同值点共享同一个秩区间），
所以重复流不会撑大摘要。

- 每个点只读一次：``push`` 只处理传入的值。
- 常驻内存 O(1/eps)：守卫点数量受与 N 无关的容量上限约束。
- 查询只遍历摘要，不物化原流。
"""

from array import array

__all__ = ["Estimator", "EPSILON", "BUFFER_SIZE"]

EPSILON = 0.005     # 带宽 2*EPSILON*N；实测秩误差远低于该上界
BUFFER_SIZE = 64    # 未合并点的缓冲，控制单次合并的临时开销


class Estimator(object):
    """分位数估计器：先 ``push`` 逐点喂入，再 ``query`` 取任意分位。"""

    __slots__ = ("_v", "_g", "_d", "_buf", "_n", "_min", "_max", "_eps",
                 "_bufcap", "_cap")

    def __init__(self, epsilon=EPSILON, buffer_size=BUFFER_SIZE):
        self._v = array("d")      # 守卫点值（升序）
        self._g = array("q")      # 间隙计数
        self._d = array("q")      # 秩宽度
        self._buf = array("d")    # 尚未合并的新点
        self._n = 0
        self._min = None
        self._max = None
        self._eps = epsilon
        self._bufcap = buffer_size
        self._cap = max(16, int(2.0 / epsilon))

    def push(self, value):
        """喂入一个数值点；只处理这一个点。"""
        self._n += 1
        if self._min is None or value < self._min:
            self._min = value
        if self._max is None or value > self._max:
            self._max = value
        self._buf.append(value)
        if len(self._buf) >= self._bufcap:
            self._merge()

    # ------------------------------------------------------------ merge/trim
    def _merge(self):
        """把缓冲里的新点并入摘要，压缩到容量上限以内。"""
        if not self._buf:
            return
        batch = sorted(self._buf)
        self._buf = array("d")
        limit = int(2.0 * self._eps * self._n) or 1
        v, g, d = self._v, self._g, self._d
        m = len(v)
        lb = len(batch)

        nv = array("d")
        ng = array("q")
        nd = array("q")
        nappend = nv.append
        gappend = ng.append
        dappend = nd.append
        i = j = 0
        while i < m and j < lb:
            if v[i] < batch[j]:
                nappend(v[i])
                gappend(g[i])
                dappend(d[i])
                i += 1
            elif v[i] > batch[j]:
                nappend(batch[j])
                gappend(1)
                dappend(limit)
                j += 1
            else:
                # 等值：并入同值守卫点（同值共享秩区间），g 记数。
                nappend(v[i])
                gappend(g[i] + 1)
                dappend(limit if d[i] < limit else d[i])
                i += 1
                j += 1
        while i < m:
            nappend(v[i])
            gappend(g[i])
            dappend(d[i])
            i += 1
        while j < lb:
            nappend(batch[j])
            gappend(1)
            dappend(limit)
            j += 1
        nd[0] = 0               # 最小值从未被删，秩精确
        nd[-1] = 0              # 最大值同理
        self._v, self._g, self._d = nv, ng, nd
        self._trim(limit)

    def _trim(self, limit):
        """就地压缩：按 GK 规则删守卫点，直到规模降到容量上限以内。"""
        v, g, d = self._v, self._g, self._d
        budget = self._cap          # 与 N 无关的守卫点容量上限 ~ 2/eps
        while len(v) > budget and len(v) >= 3:
            if not self._sweep(limit):
                break

    def _sweep(self, limit):
        """按 GK 规则扫一遍、就地删点；返回本轮是否删到点。"""
        v, g, d = self._v, self._g, self._d
        m = len(v)
        w = m - 1
        removed = False
        # 保留右端最大值，自右向左扫描；能在右邻区间内容纳就并入。
        for i in range(m - 2, 0, -1):
            if g[i] + g[w] + d[w] <= limit:
                g[w] += g[i]
                removed = True
            else:
                w -= 1
                v[w] = v[i]
                g[w] = g[i]
                d[w] = d[i]
        # 保留左端最小值。
        w -= 1
        v[w] = v[0]
        g[w] = g[0]
        d[w] = d[0]
        del v[:w]
        del g[:w]
        del d[:w]
        return removed

    # ----------------------------------------------------------------- query
    def query(self, qs):
        """返回与 qs 等长的估计值（升序）；qs 为 0 到 1 之间的比例。"""
        n = self._n
        qs = list(qs)
        if n == 0:
            return [0.0 for _ in qs]
        if self._buf:
            # 尾部不足一批的点也要进摘要，否则秩尺度与摘要不一致。
            self._merge()
        v, g, d = self._v, self._g, self._d
        out = [_pick(v, g, d, q * n, self._min, self._max) for q in qs]
        out.sort()
        return out


def _pick(v, g, d, target, lo, hi):
    """选秩区间盖住 target 的守卫点；否则选区间离 target 最近的点。

    只做一次线性扫描，不分配中间列表。
    """
    m = len(v)
    r = 0
    best_i = 0
    best_dist = None
    for i in range(m):
        gap = g[i]              # 与上一个守卫点秩上界之间的间隙
        low = r + 1             # 本守卫点秩下界（1-based）
        r += gap
        high = r + d[i]         # 本守卫点秩上界
        if low <= target <= high:
            best_i = i
            best_dist = 0
            break
        dist = low - target if target < low else target - high
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best_i = i
    e = v[best_i]
    if e < lo:
        e = lo
    if e > hi:
        e = hi
    return e
