"""Response-schema check: call the live API, validate status, content type and body against frozen JSON Schemas.

Usage: python check_contract.py http://127.0.0.1:8000 [--strict]
Needs the API running with ADMIN_ENABLED=true (it resets the data first, so every run starts the same).
--strict adds additionalProperties:false to every object in every schema (to show false alarms).
Exit code 0 = all green, 1 = at least one violation.
"""
import copy
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
host = sys.argv[1].rstrip("/")
strict = "--strict" in sys.argv[2:]


def load(name):
    schema = json.loads((HERE / "contract" / name).read_text())
    if strict:
        make_strict(schema)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def make_strict(node):
    if isinstance(node, dict):
        if node.get("type") == "object":
            node["additionalProperties"] = False
        for value in node.values():
            make_strict(value)
    elif isinstance(node, list):
        for value in node:
            make_strict(value)


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(host + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.headers.get("Content-Type", ""), json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Content-Type", ""), json.load(error)


failures = 0


def check(label, expected_status, validator, method, path, body=None):
    global failures
    started = time.perf_counter()
    status, content_type, payload = call(method, path, body)
    problems = []
    if status != expected_status:
        problems.append(f"status is {status}, expected {expected_status}")
    if not content_type.startswith("application/json"):
        problems.append(f"content-type is {content_type!r}, expected application/json")
    for error in sorted(validator.iter_errors(payload), key=lambda e: e.json_path):
        problems.append(f"{error.json_path}: {error.message}")
    millis = (time.perf_counter() - started) * 1000
    if problems:
        failures += 1
        print(f"FAIL {label} ({millis:.0f} ms)")
        for problem in problems:
            print(f"     {problem}")
    else:
        print(f"PASS {label} ({millis:.0f} ms)")


call("POST", "/admin/reset", {"sale_opens_in_seconds": 0})
t0 = time.perf_counter()
print(f"schema mode: {'strict (additionalProperties:false)' if strict else 'lenient (extra fields allowed)'}")
check("POST /reservations -> 201", 201, load("reservation_201.json"),
      "POST", "/reservations", {"event_id": 1, "seat_id": "A-1", "customer_id": "contract-check"})
check("GET /events/1/seats -> 200", 200, load("seats_200.json"), "GET", "/events/1/seats")
check("POST /reservations (unknown seat) -> 404", 404, load("error.json"),
      "POST", "/reservations", {"event_id": 1, "seat_id": "Z-99", "customer_id": "contract-check"})
print(f"total for 3 calls: {(time.perf_counter() - t0) * 1000:.0f} ms")
sys.exit(1 if failures else 0)
