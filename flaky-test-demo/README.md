# flaky-test-demo: We Automated the Flaky Test Instead of Fixing It

The video 10 demo: retry-until-green vs. fixing the flaky test. A TestNG + REST Assured project against the
ticket-rush `demo-api`. In the video the folder is shown as `demos/E-010/`; it is the same code.

Java 17 target, TestNG 7.12.0, REST Assured 5.5.7, Jackson 2.22.2 (same as `api-tests-java`),
maven-surefire 3.5.6, Maven wrapper (3.9.16 in `.mvn/wrapper`).

## Run
`run.py` starts ticket-rush itself (port 8000 must be free; `HOLD_SECONDS=2`, `OVERSELL_BUG=false`,
`ADMIN_ENABLED=true`, `DB_LATENCY_MS=50`, `PAYMENT_LATENCY_MS=200`) and runs one `mvnw -B test` per build.
It needs the `demo-api/.venv` (see `demo-api/README.md`). It uses the `demo-api/` next to this folder;
set `TICKET_RUSH_DIR` to use another checkout.

From the repo root:
```bash
python flaky-test-demo/run.py baseline --first 1 --last 25    # then --first 26 --last 50
python flaky-test-demo/run.py retry    --first 1 --last 25
python flaky-test-demo/run.py halffix  --first 1 --last 25
python flaky-test-demo/run.py fixed    --first 1 --last 25
python flaky-test-demo/summarize.py                           # build level vs attempt level
python flaky-test-demo/flake_rate.py flaky-test-demo/results/retry/attempts.csv
python flaky-test-demo/cause.py flaky-test-demo/results/baseline/attempts.csv flaky-test-demo/results/retry/attempts.csv
```
`--first 1` deletes that suite's earlier results. 25 builds take about 3 to 4 minutes.

## Suites (`src/test/resources/suites`)
| suite | tests | retry |
|---|---|---|
| `baseline` | fixed `Thread.sleep(1800)`; two tests sharing seat A-1, in parallel | none |
| `retry` | same as baseline | `RetryOnFail`, max 2 |
| `halffix` | the two seat tests with their own seats, still resetting before each method | none |
| `fixed` | polling wait; one reset per suite; own seat per test | none |

`log/AttemptLog.java` writes one CSV row per attempt in every suite.

## What is random
Nothing is seeded. Which of the two parallel tests gets seat A-1 depends on thread timing. The hold test depends
on where in the wall-clock second it starts, because the API stores times in whole seconds. Counts will differ
on every re-run and on other machines. The CSVs from the run shown in the video are in `results/`
(per-build logs are left out). A re-run overwrites them; `git checkout flaky-test-demo/results` brings them back.
