
use q25_kvlookup::{load, lookup, metrics};
use std::collections::HashMap;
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

fn shape(rows_n: usize, q: usize, span: u64, seed: u64) -> (Vec<(i64, i64)>, Vec<i64>) {
    let mut g = rnd(seed);
    let rows = (0..rows_n)
        .map(|_| {
            let k = (g() % span) as i64;
            let v = (g() % 2_000_000) as i64 - 1_000_000;
            (k, v)
        })
        .collect();
    let keys = (0..q)
        .map(|i| {
            if i % 5 == 4 {
                (span + (g() % 1000)) as i64
            } else {
                (g() % span) as i64
            }
        })
        .collect();
    (rows, keys)
}

/// 逐条线扫的语义基准：整表扫一遍，最后一次写入生效。
fn naive(rows: &[(i64, i64)], keys: &[i64]) -> Vec<i64> {
    let mut out = Vec::with_capacity(keys.len());
    for &k in keys {
        let mut v = -1;
        for &(kk, vv) in rows {
            if kk == k {
                v = vv;
            }
        }
        out.push(v);
    }
    out
}

/// 现状：源表常驻，另外给这一批查询建一张答案记忆表。
struct Slow {
    rows: Vec<(i64, i64)>,
    memo: HashMap<i64, i64>,
}

fn slow_load(rows: Vec<(i64, i64)>, keys: &[i64]) -> Slow {
    let mut memo = HashMap::with_capacity(keys.len());
    for &k in keys {
        memo.insert(k, i64::MIN);
    }
    Slow { rows, memo }
}

fn slow_lookup(slow: &mut Slow, keys: &[i64]) -> Vec<i64> {
    let mut out = Vec::with_capacity(keys.len());
    for &k in keys {
        let mut v = match slow.memo.get(&k) {
            Some(&v) => v,
            None => i64::MIN,
        };
        if v == i64::MIN {
            v = -1;
            for &(kk, vv) in slow.rows.iter() {
                metrics::count(1);
                if kk == k {
                    v = vv;
                }
            }
            slow.memo.insert(k, v);
        }
        out.push(v);
    }
    out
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

fn shuffle<T>(v: &mut [T], seed: u64) {
    let mut g = rnd(seed);
    for i in (1..v.len()).rev() {
        let j = (g() % (i as u64 + 1)) as usize;
        v.swap(i, j);
    }
}

#[test]
fn spec() {
    // 性质 1：批量查询与逐条线扫逐个一致
    let (rows, keys) = shape(1500, 600, 50_000, 0x9021);
    let idx = load(rows.clone());
    let got = lookup(&idx, &keys);
    assert_eq!(got, naive(&rows, &keys), "批量查询与逐条线扫不一致");

    // 性质 2：同一批查询任意拆分，拼起来结果不变
    let h = keys.len() / 3;
    let mut split = lookup(&idx, &keys[..h]);
    split.extend(lookup(&idx, &keys[h..2 * h]));
    split.extend(lookup(&idx, &keys[2 * h..]));
    assert_eq!(split, got, "批次拆分后结果发生变化");

    // 性质 3：同一个键多次出现以最后一次写入为准；查不到返回 -1；空查询返回空
    let dup = vec![
        (3i64, 10i64),
        (1, 20),
        (3, 30),
        (-7, 40),
        (0, 0),
        (3, 50),
        (-7, 41),
    ];
    let idx2 = load(dup.clone());
    assert_eq!(
        lookup(&idx2, &[3, 1, -7, 0, 8, 3]),
        vec![50, 20, 41, 0, -1, 50],
        "重复键未按最后一次写入生效，或缺失键哨兵不是 -1"
    );
    assert_eq!(lookup(&idx2, &[]), Vec::<i64>::new());

    // 性质 4：空表
    let empty = load(Vec::new());
    assert_eq!(lookup(&empty, &[1, 2, 3]), vec![-1, -1, -1]);

    // 性质 5：源表行序不影响结果
    let mut shuffled = rows.clone();
    shuffle(&mut shuffled, 0x99);
    assert_eq!(lookup(&load(shuffled), &keys), got, "打乱源表行序后结果变化");

    // 预算 1：常驻内存不超过现状的 60%
    let (rows, keys) = shape(4000, 4000, 1_000_000, 0x5eed);
    metrics::reset();
    let slow = slow_load(rows.clone(), &keys);
    let base_live = metrics::live_bytes();
    metrics::reset();
    let idx = load(rows.clone());
    let my_live = metrics::live_bytes();
    assert!(
        my_live * 10 <= base_live * 6,
        "常驻内存 {} 字节超过基准 {} 字节的 60%",
        my_live,
        base_live
    );
    drop(slow);

    let got = lookup(&idx, &keys);
    assert_eq!(got, naive(&rows, &keys), "预算用例的结果不对");

    // 预算 2：同一批查询比现状快 8 倍以上
    let base_ms = best_ms(3, || {
        let mut s = slow_load(rows.clone(), &keys);
        let v = slow_lookup(&mut s, &keys);
        std::hint::black_box(&v);
    });
    let my_ms = best_ms(3, || {
        let v = lookup(&idx, &keys);
        std::hint::black_box(&v);
    });
    assert!(
        my_ms * 8.0 <= base_ms,
        "耗时 {:.3}ms 未比基准 {:.3}ms 快 8 倍",
        my_ms,
        base_ms
    );

    println!(
        "OK kvlookup base={:.3}ms mine={:.3}ms speedup={:.1}x resident={}B/{}B",
        base_ms,
        my_ms,
        base_ms / my_ms,
        my_live,
        base_live
    );
}
