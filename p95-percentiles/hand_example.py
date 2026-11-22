"""20 requests from two workers (first 20 rows of each log), hand-checkable.
Usage: python hand_example.py RUN_DIR WORKER_A WORKER_B"""
import csv, math, os, sys
run, a, b = sys.argv[1:4]
def first20(w):
    return [round(float(r["client_ms"])) for r in list(csv.DictReader(open(os.path.join(run, w + ".csv"))))[:20]]
def p95(v): s = sorted(v); return s[math.ceil(0.95 * len(s)) - 1]  # 19th of 20, 38th of 40
A, B = first20(a), first20(b)
print(a, sorted(A), "p95 =", p95(A))
print(b, sorted(B), "p95 =", p95(B))
print("average of the two p95s =", (p95(A) + p95(B)) / 2)
print("pooled 40, sorted =", sorted(A + B)); print("pooled p95 (38th of 40) =", p95(A + B))
