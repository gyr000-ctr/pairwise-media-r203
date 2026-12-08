
//! 多路归并：把若干条已各自升序排好的序列合成一条升序序列。

pub mod metrics {
    //! 进程级计数：堆内存峰值/常驻增量与累计申请字节数（整份重拷会直接体现在后者）。
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering};

    static LIVE: AtomicUsize = AtomicUsize::new(0);
    static PEAK: AtomicUsize = AtomicUsize::new(0);
    static BASE: AtomicUsize = AtomicUsize::new(0);
    static ALLOCATED: AtomicU64 = AtomicU64::new(0);

    struct Counting;

    unsafe impl GlobalAlloc for Counting {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            let p = System.alloc(layout);
            if !p.is_null() {
                let live = LIVE.fetch_add(layout.size(), Ordering::Relaxed) + layout.size();
                PEAK.fetch_max(live, Ordering::Relaxed);
                ALLOCATED.fetch_add(layout.size() as u64, Ordering::Relaxed);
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

    /// 清零累计申请字节数，并把内存峰值水位对齐到当前已用字节数。
    pub fn reset() {
        let live = LIVE.load(Ordering::Relaxed);
        BASE.store(live, Ordering::Relaxed);
        PEAK.store(live, Ordering::Relaxed);
        ALLOCATED.store(0, Ordering::Relaxed);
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

    /// 自上次 reset 以来累计申请到的堆字节数。
    pub fn allocated_bytes() -> u64 {
        ALLOCATED.load(Ordering::Relaxed)
    }
}

/// 把若干条已升序排好的序列合并成一条升序序列。
/// 返回值的长度等于各条序列长度之和；相等元素保持各条序列原有的先后；
/// 空序列集合、空序列、单条序列都要正确处理。
pub fn merge_runs(_runs: &[Vec<i64>]) -> Vec<i64> {
    todo!("实现多路归并")
}
