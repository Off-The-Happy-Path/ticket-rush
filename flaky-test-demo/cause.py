"""What do the failing attempts share?  python flaky-test-demo/cause.py results.csv [more.csv ...]

For the hold test: where inside the wall-clock second each attempt started (the .mmm part
of started_utc), passes against failures. The server stores expiry times in whole seconds.
"""
import csv
import sys

rows = [r for path in sys.argv[1:] for r in csv.DictReader(open(path))]
hold = [r for r in rows if r["test"] == "FlakyHoldTest.expiredHoldFreesTheSeat"]

for verdict in ["FAIL", "PASS"]:
    ms = sorted(int(r["started_utc"][-4:-1]) for r in hold if r["result"] == verdict)
    print(f"hold test {verdict}: {len(ms):3} attempts, started at .{ms[0]:03} to .{ms[-1]:03} within the second")

print("\nretried hold test runs (attempt: start within the second, result):")
for path in sys.argv[1:]:
    mine = [r for r in csv.DictReader(open(path)) if r["test"] == "FlakyHoldTest.expiredHoldFreesTheSeat"]
    for run in sorted({r["run"] for r in mine if r["attempt"] != "1"}, key=int):
        print(f"  run {run:>2}  " + "   ".join(
            f"{r['attempt']}: {r['started_utc'][-5:-1]} {r['result']}" for r in mine if r["run"] == run))

print("\nhold test, attempts by start time within the second:")
for low in range(0, 1000, 100):
    bucket = [r for r in hold if low <= int(r["started_utc"][-4:-1]) < low + 100]
    failed = sum(r["result"] == "FAIL" for r in bucket)
    print(f"  .{low:03}-.{low + 99:03}  {len(bucket):3} attempts  {failed:3} failed")
