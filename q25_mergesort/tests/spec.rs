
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

#[test]
fn spec() {
    // 性质 1：多种路数与规模下与「逐路累积」的结果完全一致（含并列值、单路）
    for (k, total, span, seed) in [
        (2usize, 9_000usize, 5_000u64, 0x31u64),
        (8, 24_000, 20_000, 0x5),
        (17, 3_000, 900, 0xb),
        (1, 4_000, 900, 0x13),
        (300, 60_000, 600_000, 0x77),
    ] {
        let runs = shape(k, total, span, seed);
        let got = merge_runs(&runs);
        assert_eq!(
            got,
            slow_merge(&runs),
            "k={} total={} 合并结果与逐路累积不一致",
            k,
            total
        );
        assert_eq!(got.len(), total, "k={} 元素总数不对", k);
        assert!(
            got.windows(2).all(|w| w[0] <= w[1]),
            "k={} 结果不是升序",
            k
        );
    }

    // 性质 2：空集合、全空路、单元素、全等值、极值
    assert_eq!(merge_runs(&[]), Vec::<i64>::new());
    assert_eq!(merge_runs(&[vec![], vec![]]), Vec::<i64>::new());
    assert_eq!(
        merge_runs(&[vec![], vec![2, 5], vec![], vec![1, 8]]),
        vec![1, 2, 5, 8]
    );
    assert_eq!(
        merge_runs(&[vec![5], vec![5], vec![5, 5]]),
        vec![5, 5, 5, 5]
    );
    assert_eq!(
        merge_runs(&[vec![i64::MIN, 7], vec![i64::MAX - 1], vec![-1, 0]]),
        vec![i64::MIN, -1, 0, 7, i64::MAX - 1]
    );

    // 预算 1：除结果之外的峰值缓冲不超过累积结果长度的 1/4
    let (k, total) = (1024usize, 200_000usize);
    let runs = shape(k, total, 600_000, 0x21);
    metrics::reset();
    let want = slow_merge(&runs);
    let base_copied = metrics::allocated_bytes();
    metrics::reset();
    let got = merge_runs(&runs);
    let my_peak = metrics::peak_bytes();
    let my_copied = metrics::allocated_bytes();
    assert_eq!(got, want, "预算用例的结果不对");
    let out_bytes = got.len() * std::mem::size_of::<i64>();
    let extra = my_peak.saturating_sub(out_bytes);
    let cap = (total / 4) * std::mem::size_of::<i64>();
    assert!(
        extra <= cap,
        "除结果之外的峰值缓冲 {} 字节，超过累积结果长度 {} 的四分之一（{} 字节）",
        extra,
        total,
        cap
    );

    // 预算 2：在同一份数据上比现状快 8 倍以上
    let base_ms = best_ms(3, || {
        let v = slow_merge(&runs);
        std::hint::black_box(&v);
    });
    let my_ms = best_ms(5, || {
        let v = merge_runs(&runs);
        std::hint::black_box(&v);
    });
    assert!(
        my_ms * 8.0 <= base_ms,
        "合并耗时 {:.3}ms 未比现状 {:.3}ms 快 8 倍",
        my_ms,
        base_ms
    );

    println!(
        "OK mergesort runs={} elems={} base={:.1}ms mine={:.2}ms speedup={:.1}x \
         copied={}B/{}B peak_extra={}B/{}B",
        k,
        total,
        base_ms,
        my_ms,
        base_ms / my_ms,
        my_copied,
        base_copied,
        extra,
        cap
    );
}
