"""CI gate for the smoke load test. Run it after Locust, while the API is still up.

Usage: python ci_gate.py results_stats.csv http://127.0.0.1:8000 5

Prints the numbers (always), then fails the job when
  1. /admin/report shows any seat sold more than once   (primary gate), or
  2. the failure rate in the Locust CSV is above the limit in percent (second gate).
RPS and p95 are printed for the trend, not gated: one run on a shared machine is too noisy.
Standard library only, so it runs without installing anything.
"""
import csv
import json
import sys
import urllib.request

stats_file, host, max_failure_pct = sys.argv[1], sys.argv[2], float(sys.argv[3])

with open(stats_file, newline="") as f:
    total = next(row for row in csv.DictReader(f) if row["Name"] == "Aggregated")
requests_total = int(total["Request Count"])
failures = int(total["Failure Count"])
failure_pct = 100 * failures / requests_total if requests_total else 100.0

with urllib.request.urlopen(f"{host}/admin/report", timeout=10) as response:
    report = json.load(response)
oversold_seats = sum(len(e["oversold_seats"]) for e in report["events"])
duplicate_sales = report["duplicate_sales_total"]

print(f"requests={requests_total} failures={failures} failure_rate={failure_pct:.2f}% (limit {max_failure_pct:g}%)")
print(f"rps={float(total['Requests/s']):.1f} p50={total['50%']}ms p95={total['95%']}ms")
print(f"oversold_seats={oversold_seats} duplicate_sales={duplicate_sales}")

problems = []
if duplicate_sales > 0:
    problems.append(f"OVERSOLD: {oversold_seats} seats sold more than once ({duplicate_sales} duplicate sales)")
if failure_pct > max_failure_pct:
    problems.append(f"FAILURE RATE: {failure_pct:.2f}% is above the {max_failure_pct:g}% limit")
if problems:
    sys.exit("GATE FAILED: " + "; ".join(problems))
print("GATE PASSED")
