"""Async HTTP client with Retry-After aware retries."""

from __future__ import annotations

import asyncio
import random
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class RetryExhaustedError(RuntimeError):
    def __init__(self, message, attempts=0, last_response=None, last_error=None):
        super().__init__(message)
        self.attempts = attempts
        self.last_response = last_response
        self.last_error = last_error


class HttpStatusError(RuntimeError):
    def __init__(self, response):
        super().__init__(f"upstream returned HTTP {response.status_code}")
        self.response = response
        self.status_code = response.status_code


def parse_retry_after(value, now=None):
    if value is None:
        return None
    text = str(value).strip()
    if text.isdigit():
        return float(text)
    try:
        when = parsedate_to_datetime(text)
    except Exception:
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    current = datetime.now(UTC) if now is None else now
    return max(0.0, (when - current).total_seconds())


def backoff_delay(attempt, base=0.25, max_delay=5.0, jitter=0.1, rng=None):
    delay = min(max_delay, base * (2 ** max(0, attempt - 1)))
    spread = delay * float(jitter)
    if spread:
        delay += (rng or random).uniform(0, spread)
    return delay


class RetryClient:
    def __init__(
        self,
        max_retries=3,
        base_delay=0.25,
        max_delay=5.0,
        timeout=30.0,
        transport=None,
        sleep=asyncio.sleep,
        rng=None,
        retry_statuses=None,
    ):
        if max_retries < 0:
            raise ValueError("max_retries must not be negative")
        self.max_retries = int(max_retries)
        self.base_delay = float(base_delay)
        self.max_delay = float(max_delay)
        self.timeout = timeout
        self.transport = transport
        self.sleep = sleep
        self.rng = rng
        self.retry_statuses = set(retry_statuses or RETRYABLE_STATUS)

    async def request(self, method, url, **kwargs):
        last_response = None
        last_error = None
        attempts = self.max_retries + 1
        headers = dict(kwargs.pop("headers", {}) or {})
        for attempt in range(1, attempts + 1):
            try:
                async with httpx.AsyncClient(
                    transport=self.transport, timeout=self.timeout
                ) as client:
                    response = await client.request(method, url, headers=headers, **kwargs)
                last_response = response
                if response.status_code not in self.retry_statuses:
                    return response
                last_error = None
            except httpx.HTTPError as exc:
                last_error = exc
                response = None
            if attempt >= attempts:
                break
            retry_after = None
            if response is not None:
                retry_after = parse_retry_after(response.headers.get("retry-after"))
            delay = (
                retry_after
                if retry_after is not None
                else backoff_delay(attempt, self.base_delay, self.max_delay, rng=self.rng)
            )
            await self.sleep(min(delay, self.max_delay if retry_after is None else delay))
        raise RetryExhaustedError(
            f"request failed after {attempts} attempt(s)",
            attempts=attempts,
            last_response=last_response,
            last_error=last_error,
        )

    async def get(self, url, **kwargs):
        return await self.request("GET", url, **kwargs)

    async def post(self, url, **kwargs):
        return await self.request("POST", url, **kwargs)
