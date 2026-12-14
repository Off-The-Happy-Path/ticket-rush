"""Median (min-max) of each cell's repeats, from results/<cell>-<rep>.json."""
import json
from pathlib import Path

from run import CELLS

RESULTS = Path(__file__).parent / "results"


def spread(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return "-"
    mid = values[len(values) // 2]
    return str(mid) if values[0] == values[-1] else f"{mid} ({values[0]}-{values[-1]})"


print("| cell | fair tickets | fair p95 ms | fair fans with 429 | shared tickets /20 | shared with 429 "
      "| bot tickets | server requests | 429s sent | server CPU s |")
print("|---" * 10 + "|")
for cell in CELLS:
    runs = [json.loads(p.read_text()) for p in sorted(RESULTS.glob(f"{cell}-[0-9].json"))]
    if not runs:
        continue
    columns = [
        lambda r: r["fair"]["tickets"], lambda r: r["fair"]["p95_ms_after_open"],
        lambda r: r["fair"]["fans_with_429"],
        lambda r: r["shared"]["tickets"] if r["shared"]["fans"] else None,
        lambda r: r["shared"]["fans_with_429"] if r["shared"]["fans"] else None,
        lambda r: r["bot"]["tickets"] if r["bot"] else None,
        lambda r: r["server"]["requests"], lambda r: r["server"]["rejected_429"],
        lambda r: r["server"]["server_cpu_s"],
    ]
    print(f"| {cell} | " + " | ".join(spread([column(r) for r in runs]) for column in columns) + " |")
    errors = sum(r["fair"]["errors_5xx_or_no_response"] + r["shared"]["errors_5xx_or_no_response"] for r in runs)
    bad = [(errors, "errors/no response"), (sum(r["duplicate_sales"] for r in runs), "duplicate sales"),
           (sum((r["bot"] or {}).get("errors", 0) for r in runs), "bot errors")]
    for n, what in bad:
        if n:
            print(f"  ! {cell}: {n} {what}")
