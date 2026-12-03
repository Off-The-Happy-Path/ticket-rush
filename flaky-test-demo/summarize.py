"""Build-level result vs attempt-level result, per suite.  python flaky-test-demo/summarize.py"""
import csv
from collections import Counter
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"


def read(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


for suite in ["baseline", "retry", "halffix", "fixed"]:
    if not (RESULTS / suite / "attempts.csv").exists():
        continue
    builds = read(RESULTS / suite / "builds.csv")
    attempts = read(RESULTS / suite / "attempts.csv")
    fails = [a for a in attempts if a["result"] == "FAIL"]
    green = {b["run"] for b in builds if b["build"] == "GREEN"}
    dirty = {a["run"] for a in fails}
    seat_runs = {a["run"] for a in fails if a["test"].startswith(("SharedSeed", "OwnSeat"))}
    hold_runs = {a["run"] for a in fails if "Hold" in a["test"].split(".")[0]}

    print(f"== {suite}: {len(builds)} builds")
    print(f"   builds green {len(green)}, red {len(builds) - len(green)}")
    print(f"   test attempts {len(attempts)}, failed {len(fails)}")
    print(f"   builds with at least one failed attempt: {len(dirty)}")
    print(f"   builds GREEN but with a failed attempt:  {len(green & dirty)}")
    print(f"   failed attempts inside GREEN builds:     {sum(a['run'] in green for a in fails)}")
    print(f"   Maven wall time, sum of builds:          {sum(float(b['wall_seconds']) for b in builds):.0f} s")
    print(f"   attempt times (UTC):                     {min(a['started_utc'] for a in attempts)[11:19]} to "
          f"{max(a['started_utc'] for a in attempts)[11:19]}")
    print(f"   builds with a failed seat-test attempt: {len(seat_runs)} (of those green: {len(seat_runs & green)})")
    print(f"   builds with a failed hold-test attempt:  {len(hold_runs)} (of those green: {len(hold_runs & green)})")
    print(f"   builds where both failed:                {len(seat_runs & hold_runs)}")
    for (test, error), n in sorted(Counter((a["test"], a["error"]) for a in fails).items()):
        print(f"   {n:3} x {test}: {error}")
    first = [a for a in attempts if a["attempt"] == "1"]
    for test in dict.fromkeys(a["test"] for a in first):
        mine = [a for a in first if a["test"] == test]
        print(f"   first attempt only: {sum(a['result'] == 'FAIL' for a in mine):2} of {len(mine)} failed  {test}")
    held_off = {a["run"] for a in first if a["test"] == "SharedSeedTest.fanCanHoldASeat" and a["result"] == "FAIL"}
    wiped = {a["run"] for a in fails if a["error"].endswith("<404>.")}
    if held_off:
        print(f"   runs where fanCanHoldASeat failed first: {len(held_off)}; runs with a 404 on pay: {len(wiped)}; "
              f"in both: {len(held_off & wiped)}")
    deepest = Counter((a["test"], a["attempt"], a["result"]) for a in attempts if a["attempt"] != "1")
    for (test, attempt, result), n in sorted(deepest.items()):
        print(f"   retry: {n:3} x {test} attempt {attempt} {result}")
