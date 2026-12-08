
//! 批量键值查询：给定一张键值对表与一批待查键，逐个返回命中的值。
//!
//! 实现思路：`load` 取得源表的所有权后原地按 key 做稳定排序——相同 key 的
//! 行保持源表中的相对次序，因此每个同键分组的最后一行正是“最后一次写入”
//! 的值；随后原地压缩，每个 key 只保留这一条记录，得到一张紧凑、有序的
//! 表（只占一份 `Vec<(i64, i64)>`，不再额外维护哈希记忆表）。
//! `lookup` 对每个查询键做二分查找，命中取对应值，未命中返回 -1。

pub mod metrics {
    //! 进程级计数：堆内存峰值增量与元素比较次数。
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering};

    static LIVE: AtomicUsize = AtomicUsize::new(0);
    static PEAK: AtomicUsize = AtomicUsize::new(0);
    static BASE: AtomicUsize = AtomicUsize::new(0);
    static COMPARES: AtomicU64 = AtomicU64::new(0);

    struct Counting;

    unsafe impl GlobalAlloc for Counting {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            let p = System.alloc(layout);
            if !p.is_null() {
                let live = LIVE.fetch_add(layout.size(), Ordering::Relaxed) + layout.size();
                PEAK.fetch_max(live, Ordering::Relaxed);
            }
            p
        }

        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            LIVE.fetch_sub(layout.size(), Ordering::Relaxed);
            System.dealloc(ptr, layout);
        }
    }

    #[global_allocator]
    static ALLOC: Counting = Counting;

    /// 清零元素比较计数，并把内存峰值水位对齐到当前已用字节数。
    pub fn reset() {
        let live = LIVE.load(Ordering::Relaxed);
        BASE.store(live, Ordering::Relaxed);
        PEAK.store(live, Ordering::Relaxed);
        COMPARES.store(0, Ordering::Relaxed);
    }

    /// 自上次 reset 以来的堆内存峰值增量（字节）。
    pub fn peak_bytes() -> usize {
        PEAK.load(Ordering::Relaxed)
            .saturating_sub(BASE.load(Ordering::Relaxed))
    }

    /// 自上次 reset 以来的堆内存常驻增量（字节）。
    pub fn live_bytes() -> usize {
        LIVE.load(Ordering::Relaxed)
            .saturating_sub(BASE.load(Ordering::Relaxed))
    }

    /// 自上次 reset 以来的元素比较次数累计。
    pub fn compares() -> u64 {
        COMPARES.load(Ordering::Relaxed)
    }

    /// 记入 n 次元素比较。实现里每做一次元素之间的比较就记一次。
    pub fn count(n: u64) {
        COMPARES.fetch_add(n, Ordering::Relaxed);
    }
}

/// 装载后的索引句柄；同一批查询都复用它。
///
/// `table` 按 key 升序排列，每个 key 恰好出现一次，其值为源表中该 key
/// 最后一次写入的值。
pub struct Index {
    table: Vec<(i64, i64)>,
}

/// 把键值对表装载成便于批量查询的索引；同一个键多次出现时以最后一次写入为准。
///
/// 复杂度：排序 O(n log n)，压缩 O(n)；装载期间只在排序内部使用临时缓冲，
/// 返回后索引本身只持有源表这一份紧凑数组（容量沿用输入 `Vec` 的分配）。
pub fn load(rows: Vec<(i64, i64)>) -> Index {
    let mut rows = rows;

    // 稳定排序：仅按 key 比较，相等 key 的相对顺序与源表一致。
    // 于是每个同键分组的末尾元素就是源表中最后一次写入的那一行。
    rows.sort_by_key(|(key, _value)| *key);

    // 原地压缩：把每个同键分组的最后一个元素搬到分组代表位置。
    // write 始终不超过当前分组起点 i，覆写不会破坏尚未扫描的元素。
    let mut write = 0usize;
    let mut i = 0usize;
    let n = rows.len();
    while i < n {
        let key = rows[i].0;
        let mut j = i + 1;
        while j < n && rows[j].0 == key {
            j += 1;
        }
        // 分组区间为 [i, j)，rows[j - 1] 保留了最后一次写入的值。
        rows[write] = rows[j - 1];
        write += 1;
        i = j;
    }
    rows.truncate(write);

    Index { table: rows }
}

/// 按顺序返回每个查询键对应的值；查不到的键返回 -1。
///
/// 每次查询 O(log u)，u 为去重后的键数；结果顺序与 `keys` 一一对应。
pub fn lookup(index: &Index, keys: &[i64]) -> Vec<i64> {
    let table = &index.table;
    let mut out = Vec::with_capacity(keys.len());
    for &key in keys {
        match table.binary_search_by_key(&key, |(k, _v)| *k) {
            Ok(pos) => out.push(table[pos].1),
            Err(_) => out.push(-1),
        }
    }
    out
}
