"""Turn results/keyed-<build>.json into the numbers for the episode. Same counting as demos/E-007/summarize.py."""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def summarize(path: Path) -> dict:
    r = json.loads(path.read_text())
    fans, rep = r["fans"], r["report"]
    ev = next(e for e in rep["events"] if e["event_id"] == 3)
    calls = [(f["id"], c) for f in fans for c in f["calls"]]
    timeouts = [(fid, c) for fid, c in calls if c["outcome"] == "timeout"]
    gave_up = [f for f in fans if f["outcome"] != "confirmed"]
    committed_by_fan = defaultdict(int)
    for f in fans:
        committed_by_fan[f["id"]] += len(f["reservations_seen"]) + (1 if f["order_seen"] else 0)
    for d in rep["dropped_responses"]:
        committed_by_fan[d["fan"]] += 1
    return {
        "file": path.name, "fans": len(fans),
        "http_calls": len(calls),
        "calls_by_outcome": dict(Counter(str(c["outcome"]) for _, c in calls)),
        "client_timeouts": len(timeouts),
        "replayed_responses": sum(1 for _, c in calls if c.get("replayed")),
        "in_progress_answers": sum(1 for _, c in calls if c.get("in_progress")),
        "fans_confirmed": sum(f["outcome"] == "confirmed" for f in fans),
        "fans_told_failed": len(gave_up),
        "told_failed_but_server_committed": sum(1 for f in gave_up if committed_by_fan[f["id"]] > 0),
        "responses_dropped_server": rep["responses_dropped_after_commit"],
        "orders_confirmed": ev["orders_confirmed"],
        "seats_unavailable_on_server": ev["seats_unavailable"],
        "duplicate_sales_same_seat": ev["duplicate_sales"],
        "retried_duplicates": ev["retried_duplicates"],
        "fans_with_duplicate_holds": ev["fans_with_duplicate_holds"],
        "fans_with_duplicate_orders": ev["fans_with_duplicate_orders"],
        "duplicate_orders_same_key": rep["duplicate_orders_same_key"],
        "duplicate_reservations_same_key": rep["duplicate_reservations_same_key"],
        "idempotency_keys_stored": rep["idempotency_keys_stored"],
    }


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps(summarize(Path(p)), indent=1))
