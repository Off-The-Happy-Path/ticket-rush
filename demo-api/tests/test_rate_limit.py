from app.ratelimit import TokenBuckets


def test_burst_then_wait_for_refill():
    buckets = TokenBuckets(rps=2, burst=5)
    assert [buckets.take("ip:a") for _ in range(5)] == [0] * 5
    assert 0 < buckets.take("ip:a") <= 0.5      # next token is at most half a second away
    assert buckets.take("ip:b") == 0            # another client has its own bucket
