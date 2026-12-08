
use q25_mergesort::{merge_runs, metrics};
use std::time::Instant;

fn rnd(seed: u64) -> impl FnMut() -> u64 {
    let mut s = seed | 1;
    move || {
        s ^= s << 13;
        s ^= s >> 7;
        s ^= s << 17;
        s
    }
}

/// 若干条各自升序排好的序列，元素会跨路重复。
fn shape(k: usize, total: usize, span: u64, seed: u64) -> Vec<Vec<i64>> {
    let mut g = rnd(seed);
    let mut runs = Vec::with_capacity(k);
    for i in 0..k {
        let m = total / k + usize::from(i < total % k);
        let mut part: Vec<i64> = (0..m).map(|_| (g() % span) as i64).collect();
        part.sort_unstable();
        runs.push(part);
    }
    runs
}

/// 现状：每来一路就并进累积结果，累积结果每轮整份重拷一遍。
fn slow_merge(runs: &[Vec<i64>]) -> Vec<i64> {
    let mut merged: Vec<i64> = Vec::new();
    for r in runs {
        let mut next: Vec<i64> = Vec::with_capacity(merged.len() + r.len());
        let (mut i, mut j) = (0usize, 0usize);
        while i < merged.len() && j < r.len() {
            if merged[i] <= r[j] {
                next.push(merged[i]);
                i += 1;
            } else {
                next.push(r[j]);
                j += 1;
            }
        }
        next.extend_from_slice(&merged[i..]);
        next.extend_from_slice(&r[j..]);
        merged = next;
    }
    merged
}

fn best_ms(reps: u32, mut f: impl FnMut()) -> f64 {
    let mut best = f64::MAX;
    for _ in 0..reps {
        let t0 = Instant::now();
        f();
        let ms = t0.elapsed().as_secs_f64() * 1e3;
        if ms < best {
            best = ms;
        }
    }
    best
}

fn main() {
    println!(
        "目标：1024 路、20 万元素那一组要比现状快 8 倍以上，\
         除结果之外的峰值缓冲不超过累积结果长度的 1/4"
    );
    for (k, total, span, seed) in [
        (1024usize, 200_000usize, 600_000u64, 0x21u64),
        (64, 24_000, 20_000, 0x5),
    ] {
        let runs = shape(k, total, span, seed);
        let n: usize = runs.iter().map(|r| r.len()).sum();

        metrics::reset();
        let want = slow_merge(&runs);
        let base_copied = metrics::allocated_bytes();
        let base_peak = metrics::peak_bytes();

        metrics::reset();
        let got = merge_runs(&runs);
        let my_copied = metrics::allocated_bytes();
        let my_peak = metrics::peak_bytes();
        let out_bytes = got.len() * std::mem::size_of::<i64>();
        let extra = my_peak.saturating_sub(out_bytes);

        let base_ms = best_ms(3, || {
            let v = slow_merge(&runs);
            std::hint::black_box(&v);
        });
        let my_ms = best_ms(5, || {
            let v = merge_runs(&runs);
            std::hint::black_box(&v);
        });

        println!(
            "runs={} elems={} agree={} base={:.1}ms mine={:.2}ms speedup={:.1}x \
             copied={}B/{}B peak_extra={}B/{}B baseline_peak={}B",
            k,
            total,
            got == want,
            base_ms,
            my_ms,
            base_ms / my_ms,
            my_copied,
            base_copied,
            extra,
            (n / 4) * std::mem::size_of::<i64>(),
            base_peak
        );
    }
}
