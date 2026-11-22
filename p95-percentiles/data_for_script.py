"""Extra data for the video 8 script: ten sample, plot points, slow-call share.
Usage: python data_for_script.py   (run from this folder)
Seeded: random.Random(8) picks 10 of the POST /orders rows in w4.csv."""
import csv, glob, math, random

def rows(d):
    r = []
    for f in sorted(glob.glob(f"results/{d}/w*.csv")):
        r += list(csv.DictReader(open(f)))
    return r

def pct(s, p):
    return s[max(0, math.ceil(p / 100 * len(s)) - 1)]

d = "uneven-run1"
w4 = list(csv.DictReader(open(f"results/{d}/w4.csv")))
orders = [r for r in w4 if r["endpoint"] == "POST /orders"]
print(f"w4 POST /orders rows: {len(orders)} of {len(w4)}")
pick = random.Random(8).sample(orders, 10)
ten = sorted(pick, key=lambda r: float(r["client_ms"]))
for i, r in enumerate(ten, 1):
    mark = " <- p50 (5th of 10)" if i == 5 else " <- p95 (10th of 10)" if i == 10 else ""
    print(f"{i:2} {float(r['client_ms']):7.1f} ms  ts={r['ts']} status={r['status']}{mark}")
print("p50 of 10 = rank", math.ceil(.5 * 10), "; p95 of 10 = rank", math.ceil(.95 * 10), "; p99 = rank", math.ceil(.99 * 10))
orders_all = sorted(float(r["client_ms"]) for r in orders)
print(f"all {len(orders_all)} w4 POST /orders: p50 {pct(orders_all,50):.1f} p95 {pct(orders_all,95):.1f} p99 {pct(orders_all,99):.1f} min {orders_all[0]:.1f} max {orders_all[-1]:.1f}")

pooled = sorted(float(r["client_ms"]) for r in rows(d))
n = len(pooled)
print(f"\npooled n={n}  p50 {pct(pooled,50):.1f}  p95 {pct(pooled,95):.1f}  p99 {pct(pooled,99):.1f}  min {pooled[0]:.1f} max {pooled[-1]:.1f}")
ps = list(range(0, 101, 5)) + [1, 50, 90, 95, 97, 98, 99, 99.5, 99.9]
ps = sorted(set(ps))
pts = [(p, pooled[0] if p == 0 else pct(pooled, p)) for p in ps]
print("plot points (percentile, ms):")
print(", ".join(f"({p:g}, {v:.1f})" for p, v in pts))
with open(f"results/{d}/plot_points.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["rank", "percentile", "client_ms"])
    step = max(1, n // 200)
    idx = sorted(set(list(range(0, n, step)) + [n - 1]))
    for i in idx:
        w.writerow([i + 1, f"{(i + 1) / n * 100:.3f}", f"{pooled[i]:.1f}"])
print("wrote results/%s/plot_points.csv (%d points, every %d-th rank)" % (d, len(idx), step))

print("\nshare of slow calls per run")
for d2 in ["control-run1", "control", "uneven-run1", "uneven"]:
    r = rows(d2); N = len(r)
    o = [x for x in r if x["endpoint"] == "POST /orders"]
    v = [float(x["client_ms"]) for x in r]
    s150 = sum(1 for x in v if x >= 150)
    o150 = sum(1 for x in o if float(x["client_ms"]) >= 150)
    print(f"{d2:13} n={N} POST /orders={len(o)} ({len(o)/N*100:.2f}%)  >=150ms={s150} ({s150/N*100:.2f}%)  orders>=150ms={o150}/{len(o)}")
