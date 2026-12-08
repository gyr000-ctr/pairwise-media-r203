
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

fn main() {
    for (rows_n, q, span, seed) in [
        (4000usize, 4000usize, 1_000_000u64, 0x5eedu64),
        (1500, 1200, 50_000, 0x11),
    ] {
        let (rows, keys) = shape(rows_n, q, span, seed);

        metrics::reset();
        let mut slow = slow_load(rows.clone(), &keys);
        let base_live = metrics::live_bytes();
        let base_peak = metrics::peak_bytes();
        let want = slow_lookup(&mut slow, &keys);
        let base_compares = metrics::compares();

        metrics::reset();
        let idx = load(rows.clone());
        let my_live = metrics::live_bytes();
        let my_peak = metrics::peak_bytes();
        let my_load_compares = metrics::compares();
        metrics::reset();
        let got = lookup(&idx, &keys);
        let my_compares = metrics::compares();

        let base_ms = best_ms(3, || {
            let mut s = slow_load(rows.clone(), &keys);
            let v = slow_lookup(&mut s, &keys);
            std::hint::black_box(&v);
        });
        let my_ms = best_ms(3, || {
            let v = lookup(&idx, &keys);
            std::hint::black_box(&v);
        });

        println!(
            "rows={} queries={} agree={} base={:.3}ms mine={:.3}ms speedup={:.1}x \
             resident={}B/{}B ratio={:.0}% peak={}B/{}B compares={}({}+{})/{}",
            rows_n,
            q,
            got == want,
            base_ms,
            my_ms,
            base_ms / my_ms,
            my_live,
            base_live,
            100.0 * my_live as f64 / base_live as f64,
            my_peak,
            base_peak,
            my_compares + my_load_compares,
            my_load_compares,
            my_compares,
            base_compares
        );
    }
}
