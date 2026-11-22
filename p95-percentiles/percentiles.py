"""Per-worker p95, naive average, count-weighted average, true pooled p95.
Usage: python percentiles.py RUN_DIR [LOCUST_STATS_CSV]
Percentile method: nearest-rank on the raw latencies (value at ceil(0.95*n)).
Only 2xx/4xx-as-success rows are used; status 0 (failures) are excluded and counted.
"""
import csv, glob, math, os, sys


def pct(sorted_vals, p):
    return sorted_vals[max(0, math.ceil(p / 100 * len(sorted_vals)) - 1)]


def main(run_dir, stats_csv=None):
    rows = []
    for f in sorted(glob.glob(os.path.join(run_dir, "w*.csv"))):
        rows += list(csv.DictReader(open(f)))
    bad = [r for r in rows if r["status"] in ("0", "")]
    rows = [r for r in rows if r["status"] not in ("0", "")]
    workers = sorted({r["worker"] for r in rows})
    per = {w: sorted(float(r["client_ms"]) for r in rows if r["worker"] == w) for w in workers}
    pooled = sorted(v for vs in per.values() for v in vs)
    print(f"run: {run_dir}   requests: {len(pooled)}   transport failures excluded: {len(bad)}")
    print(f"{'worker':8}{'profile':9}{'n':>7}{'p50':>9}{'p95':>9}{'p99':>9}")
    for w in workers:
        prof = next(r["profile"] for r in rows if r["worker"] == w)
        v = per[w]
        print(f"{w:8}{prof:9}{len(v):7}{pct(v,50):9.1f}{pct(v,95):9.1f}{pct(v,99):9.1f}")
    p95s = [pct(v, 95) for v in per.values()]
    naive = sum(p95s) / len(p95s)
    weighted = sum(pct(v, 95) * len(v) for v in per.values()) / len(pooled)
    true = pct(pooled, 95)
    print(f"naive average of worker p95s : {naive:8.1f} ms")
    print(f"count-weighted avg of p95s   : {weighted:8.1f} ms")
    print(f"true pooled p95              : {true:8.1f} ms")
    print(f"gap naive - true             : {naive-true:+8.1f} ms ({(naive-true)/true*100:+.1f}%)")
    print(f"pooled p50 / p95 / p99       : {pct(pooled,50):.1f} / {true:.1f} / {pct(pooled,99):.1f} ms")
    hs = sorted(float(r["handler_ms"]) for r in rows if r["handler_ms"] != "")
    if hs:
        print(f"server-side handler p95      : {pct(hs,95):8.1f} ms  (n={len(hs)}, client p95 {true:.1f})")
    if stats_csv:
        for r in csv.DictReader(open(stats_csv)):
            if r["Name"] == "Aggregated":
                print(f"Locust own aggregated p50/p95/p99: {r['50%']} / {r['95%']} / {r['99%']} ms (requests {r['Request Count']})")


if __name__ == "__main__":
    main(*sys.argv[1:3])
