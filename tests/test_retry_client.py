import asyncio

import httpx
import pytest

from py_http_retry_client import RetryClient, RetryExhaustedError, backoff_delay, parse_retry_after
from py_http_retry_client.cli import build_parser


def test_parse_retry_after():
    assert parse_retry_after("120") == 120.0
    assert (
        parse_retry_after(
            "Wed, 21 Oct 2015 07:28:00 GMT",
            now=__import__("datetime").datetime(
                2015, 10, 21, 7, 27, tzinfo=__import__("datetime").timezone.utc
            ),
        )
        == 60.0
    )
    assert parse_retry_after("garbage") is None


def test_backoff_growth():
    assert backoff_delay(1, base=1, max_delay=10, jitter=0) == 1
    assert backoff_delay(3, base=1, max_delay=10, jitter=0) == 4
    assert backoff_delay(9, base=1, max_delay=10, jitter=0) == 10


def test_retries_then_success():
    async def scenario():
        calls = {"n": 0}
        delays = []

        def handler(request):
            calls["n"] += 1
            if calls["n"] < 3:
                return httpx.Response(503, headers={"retry-after": "0"})
            return httpx.Response(200, text="ok")

        async def fake_sleep(delay):
            delays.append(delay)

        client = RetryClient(transport=httpx.MockTransport(handler), sleep=fake_sleep)
        response = await client.get("https://api.test/items")
        assert response.status_code == 200
        assert calls["n"] == 3

    asyncio.run(scenario())


def test_non_retryable_returns_immediately():
    async def scenario():
        def handler(request):
            return httpx.Response(404)

        client = RetryClient(transport=httpx.MockTransport(handler))
        response = await client.get("https://api.test/missing")
        assert response.status_code == 404

    asyncio.run(scenario())


def test_exhaustion_raises_typed_error():
    async def scenario():
        def handler(request):
            return httpx.Response(500)

        async def fake_sleep(delay):
            return None

        client = RetryClient(
            max_retries=1, transport=httpx.MockTransport(handler), sleep=fake_sleep
        )
        with pytest.raises(RetryExhaustedError) as exc:
            await client.get("https://api.test/down")
        assert exc.value.attempts == 2
        assert exc.value.last_response.status_code == 500

    asyncio.run(scenario())


def test_cli_defaults():
    args = build_parser().parse_args(["https://example.com"])
    assert args.max_retries == 3
    assert args.method == "GET"
