# ticket-rush

Demo code for **[Off the Happy Path](https://www.youtube.com/channel/UCZ0jt4_8YMm68yZ4iPDJb3g)**, a YouTube channel about API and performance testing.

The system under test is a concert-ticketing API: tickets go on sale at 10:00 and thousands of fans hit Buy in the same second. It has a switchable overselling bug, so you can watch a load test catch two fans buying the same seat.

| Folder | What's inside |
| --- | --- |
| [`demo-api/`](demo-api/) | The ticketing API (Python, FastAPI) |
| [`api-tests-java/`](api-tests-java/) | Functional API tests (Java, TestNG, REST Assured) |
| [`api-tests-postman/`](api-tests-postman/) | The video 3 test as a Postman collection, run with Newman |
| [`api-tests-playwright/`](api-tests-playwright/) | The video 3 test with Playwright (TypeScript) |
| [`api-test-framework/`](api-test-framework/) | The video 6 API test framework (Java, TestNG, REST Assured): env config, helpers, invariants |
| [`retry-storm/`](retry-storm/) | The video 7 retry-storm harness: 100 fans with a retry-on-timeout client (Python, httpx) |
| [`p95-percentiles/`](p95-percentiles/) | The video 8 percentile demo: four Locust workers log every request, then the average of their p95s is compared with the true pooled p95 (Python, Locust) |
| [`idempotency-key/`](idempotency-key/) | The video 9 idempotency-key demo: the retry-storm fans with a key, then same key with another payload, same key at the same time, keys that never expire (Python, httpx) |
| [`flaky-test-demo/`](flaky-test-demo/) | The video 10 flaky-test demo: 50 builds with retry-until-green vs. fixing the two causes (Java, TestNG, REST Assured) |
| [`contract-checks/`](contract-checks/) | The video 12 contract checks: frozen JSON Schemas against the live API, compared with the functional suite and the Locust load test on the same breaks (Python, jsonschema) |
| [`rate-limit/`](rate-limit/) | The video 13 rate-limit experiment: a token bucket on `POST /reservations` (off by default), fans vs. a bot, shared IP vs. API key (Python, httpx, Locust) |
| [`sellout-race/`](sellout-race/) | The video 14 sell-out race: 200 fans released at once at the last 20 seats, who wins, what the losers wait, and retries (Python, asyncio, httpx) |
| [`load-tests/`](load-tests/) | Locust load tests: normal traffic and the ticket rush, plus the video 11 CI gate (`ci_gate.py`) and local runner (`smoke_local.py`) |
| [`.github/workflows/`](.github/workflows/) | The video 11 load smoke on every pull request: starts the API, runs Locust headless, fails on oversold seats (GitHub Actions) |

```bash
git clone https://github.com/Off-The-Happy-Path/ticket-rush.git
```

Each video links to a git tag (`v01-locust`, `v02-...`) with the exact code shown on screen:

| Video | Code |
| --- | --- |
| Load Testing an API with Locust: Finding the Breaking Point | [`v01-locust`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v01-locust) |
| Why Your API Tests Pass but Production Still Breaks | [`v02-production-gaps`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v02-production-gaps) |
| REST Assured vs Postman vs Playwright: Which to Learn in 2027 | [`v03-three-tools`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v03-three-tools) |
| The 10:00 Ticket Sale: Load Testing a Traffic Spike | [`v04-spike`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v04-spike) |
| Five Load-Testing Mistakes That Give You Fake-Good Results | [`v05-mistakes`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v05-mistakes) |
| The API Test Framework I'd Build From Scratch Today | [`v06-api-test-framework`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v06-api-test-framework) |
| A Timeout Isn't a Failure. Your Retries Think It Is. | [`v07-retry-storm`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v07-retry-storm) |
| What Your p95 Chart Isn't Telling You | [`v08-p95-percentiles`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v08-p95-percentiles) |
| I Added an Idempotency Key. It Didn't Work. | [`v09-idempotency-key`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v09-idempotency-key) |
| We Automated the Flaky Test Instead of Fixing It | [`v10-flaky-tests`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v10-flaky-tests) |
| Load Tests That Run on Every PR (and Why Ours Didn't) | [`v11-ci-load-smoke`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v11-ci-load-smoke) |
| We Broke Our API Twice. Which Test Noticed? | [`v12-contract-checks`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v12-contract-checks) |
| We Added Rate Limiting. Who Got Turned Away? | [`v13-rate-limit`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v13-rate-limit) |
| We Sold Out in 0.6 Seconds. Who Won? | [`v14-sellout-race`](https://github.com/Off-The-Happy-Path/ticket-rush/tree/v14-sellout-race) |

Everything here is fictional: the concerts, venues and traffic numbers.

MIT licensed, see [LICENSE](LICENSE).
