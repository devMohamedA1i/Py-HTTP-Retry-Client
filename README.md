# py-http-retry-client

Preconfigured async HTTP client respecting `Retry-After` headers, with jittered exponential backoff and typed errors.

Built in Python for FastAPI and modern backend engineering—production-ready, async-friendly, and tested offline without external services.

## Problem

Servers ask clients to slow down with `Retry-After`, but hand-written retry loops often ignore it or retry permanent errors. This client centralises transient status handling, delays, and exhaustion reporting.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Send a request:

```bash
py-http-retry-client https://example.com/health --max-retries 4 --json
```

3. Use it in code:

```python
import asyncio
from py_http_retry_client import RetryClient


async def main():
    client = RetryClient(max_retries=3)
    return await client.get("https://api.example.com/items")
```

## Architecture

Retryable statuses are 429 and 5xx by default. `Retry-After` accepts delay-seconds or HTTP-date. Other retries use exponential backoff with jitter. Exhaustion raises `RetryExhaustedError` carrying attempts, last response, and last transport error.

## Usage

CLI flags: positional `url`, `--method`, repeated `--header`, `--body`, `--max-retries`, `--timeout`, `--base-delay`, and `--json`. The command exits `1` for HTTP status >= 400 or exhausted retries.

## License

Apache-2.0. See [LICENSE](LICENSE).
