"""Run one cell of the rate-limit experiment: start the API, run the fans (and the bot), stop it.

  python run.py baseline on          # named cells, each run REPS times (default 3)
  REPS=1 python run.py baseline
Writes results/<cell>-<rep>.json and prints one line per run.
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
ROOT = Path(os.getenv("TICKET_RUSH_DIR", str(HERE.parent)))
API = ROOT / "demo-api"
PY = API / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
LOCUST = ROOT / "load-tests" / ".venv" / ("Scripts/locust.exe" if os.name == "nt" else "bin/locust")
PORT = 8000
BASE = f"http://127.0.0.1:{PORT}"
OPENS_IN = 12        # seconds from reset until the sale opens
RUN_TIME = 35        # seconds of Locust, so about 23 s of open sale

# limiter, rps, burst, key, fans, shared, bot loops, bot keys, retry on 429
DEFAULT = dict(limit="off", rps=2, burst=5, key="ip", fans=480, shared=20, bot=0, botkeys=1, retry="honour")
CELLS = {
    "off":            {},
    "on":             dict(limit="on"),
    "off-bot":        dict(bot=20),
    "on-bot":         dict(limit="on", bot=20),
    "on-key":         dict(limit="on", key="api_key"),
    "on-bot-key":     dict(limit="on", key="api_key", bot=20),
    "on-bot-20keys":  dict(limit="on", key="api_key", bot=20, botkeys=20),
    "on-immediate":   dict(limit="on", retry="immediate"),
    "on-refresh":     dict(limit="on", retry="refresh"),
    "on-bot-fresh":   dict(limit="on", bot=20, anyseat=True, fresh=True),
    "on-bot-fresh-20keys": dict(limit="on", key="api_key", bot=20, botkeys=20, anyseat=True, fresh=True),
    "off-bot-anyseat": dict(bot=20, anyseat=True),
    "on-bot-anyseat": dict(limit="on", bot=20, anyseat=True),
    "sweep-0.5":      dict(limit="on", rps=0.5, bot=20),
    "sweep-1":        dict(limit="on", rps=1, bot=20),
    "sweep-5":        dict(limit="on", rps=5, bot=20),
    "sweep-10":       dict(limit="on", rps=10, bot=20),
}
for users in (100, 1000, 2000):
    CELLS[f"cap-{users}"] = dict(fans=users, shared=0)


def get(path):
    return json.load(urllib.request.urlopen(BASE + path, timeout=30))


def post(path, body):
    request = urllib.request.Request(BASE + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(request, timeout=30))


def pct(values, p):
    """Nearest-rank percentile."""
    values = sorted(values)
    return round(values[max(0, -(-len(values) * p // 100) - 1)]) if values else None


def group(data, name):
    fans = [f for f in data["fans"] if f["group"] == name]
    samples = [s for s in data["samples"] if s[0] == name]
    after = [s[3] for s in samples if s[4]]
    waits = [f["ticket_after_s"] for f in fans if f["ticket"]]
    return {
        "fans": len(fans),
        "tickets": sum(f["ticket"] for f in fans),
        "fans_with_429": sum(1 for f in fans if f["got_429"]),
        "fans_with_429_and_no_ticket": sum(1 for f in fans if f["got_429"] and not f["ticket"]),
        "requests": len(samples),
        "responses_429": sum(1 for s in samples if s[2] == 429),
        "errors_5xx_or_no_response": sum(1 for s in samples if s[2] == 0 or s[2] >= 500),
        "p95_ms_after_open": pct(after, 95),
        "p50_ms_after_open": pct(after, 50),
        "p95_post_reservations_ms": pct([s[3] for s in samples if s[4] and s[1] == "POST"], 95),
        "median_ticket_after_s": pct([w * 1000 for w in waits], 50) and round(pct([w * 1000 for w in waits], 50) / 1000, 1),
    }


def run(cell, rep):
    c = {**DEFAULT, **CELLS[cell]}
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    env = {**os.environ, "ADMIN_ENABLED": "true", "RATE_LIMIT": c["limit"], "RATE_LIMIT_RPS": str(c["rps"]),
           "RATE_LIMIT_BURST": str(c["burst"]), "RATE_LIMIT_KEY": c["key"], "OVERSELL_BUG": "false"}
    raw, botfile = out / "raw-fans.json", out / "raw-bot.json"
    with open(out / "server.log", "w") as log, open(out / f"{cell}-{rep}-locust.log", "w") as locust_log:
        server = subprocess.Popen([str(PY), "-m", "uvicorn", "app.main:app", "--port", str(PORT),
                                   "--log-level", "warning", "--no-access-log"], cwd=API, env=env,
                                  stdout=log, stderr=log)
        try:
            for _ in range(100):
                try:
                    get("/health")
                    break
                except Exception:
                    time.sleep(0.2)
            post("/admin/reset", {"sale_opens_in_seconds": OPENS_IN})
            opens_at = time.time() + OPENS_IN
            fan_env = {**os.environ, "FANS": str(c["fans"]), "SHARED": str(c["shared"]), "RETRY_429": c["retry"],
                       "OUT": str(raw), "OPENS_AT": str(opens_at)}
            bot = None
            if c["bot"]:
                bot = subprocess.Popen([str(PY), str(HERE / "bot.py"), "--loops", str(c["bot"]), "--keys",
                                        str(c["botkeys"]), "--seconds", str(RUN_TIME), "--out", str(botfile)]
                                       + (["--any-seat"] if c.get("anyseat") else [])
                                       + (["--fresh"] if c.get("fresh") else []))
            users = c["fans"] + c["shared"]
            subprocess.run([str(LOCUST), "-f", str(HERE / "fans.py"), "--headless", "-u", str(users),
                            "-r", str(max(100, users // 8)), "--run-time", f"{RUN_TIME}s", "--stop-timeout", "5",
                            "--host", BASE], env=fan_env, stdout=locust_log, stderr=locust_log)
            if bot:
                bot.wait()
            limiter, report = get("/admin/limiter"), get("/admin/report")
        finally:
            server.terminate()
            server.wait()
    data = json.loads(raw.read_text())
    raw.unlink()
    result = {"cell": cell, "rep": rep, "settings": c,
              "fair": group(data, "fair"), "shared": group(data, "shared"),
              "bot": json.loads(botfile.read_text()) if c["bot"] else None,
              "server": limiter,
              "seats_sold": report["events"][0]["unique_seats_sold"],
              "duplicate_sales": report["duplicate_sales_total"]}
    if c["bot"]:
        botfile.unlink()
    (out / f"{cell}-{rep}.json").write_text(json.dumps(result, indent=1))
    f, s, b = result["fair"], result["shared"], result["bot"] or {}
    print(f"{cell:14} run {rep} | fair {f['tickets']}/{f['fans']} tickets, p95 {f['p95_ms_after_open']} ms, "
          f"429 fans {f['fans_with_429']} | shared {s['tickets']}/{s['fans']}, 429 fans {s['fans_with_429']} | "
          f"bot tickets {b.get('tickets', '-')}, bot 429 {b.get('got_429', '-')} | sold {result['seats_sold']}, "
          f"server req {limiter['requests']}, 429 {limiter['rejected_429']}, cpu {limiter['server_cpu_s']} s",
          flush=True)


if __name__ == "__main__":
    for name in sys.argv[1:] or ["off", "on"]:
        for rep in range(1, int(os.getenv("REPS", "3")) + 1):
            run(name, rep)
