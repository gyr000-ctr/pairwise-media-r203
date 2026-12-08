
//! 批量键值查询：给定一张键值对表与一批待查键，逐个返回命中的值。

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
pub struct Index {
    _private: (),
}

/// 把键值对表装载成便于批量查询的索引；同一个键多次出现时以最后一次写入为准。
pub fn load(_rows: Vec<(i64, i64)>) -> Index {
    todo!("装载索引")
}

/// 按顺序返回每个查询键对应的值；查不到的键返回 -1。
pub fn lookup(_index: &Index, _keys: &[i64]) -> Vec<i64> {
    todo!("批量查询")
}
