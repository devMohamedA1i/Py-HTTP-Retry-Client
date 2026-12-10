"""CLI for py-http-retry-client."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from . import __version__
from .core import RetryClient, RetryExhaustedError


def build_parser():
    p = argparse.ArgumentParser(
        prog="py-http-retry-client",
        description="Send an HTTP request with Retry-After aware retries.",
    )
    p.add_argument("url")
    p.add_argument("--method", default="GET")
    p.add_argument("--header", action="append", default=[], help="header assignment Name: value")
    p.add_argument("--body")
    p.add_argument("--max-retries", type=int, default=3)
    p.add_argument("--timeout", type=float, default=30.0)
    p.add_argument("--base-delay", type=float, default=0.25)
    p.add_argument("--json", action="store_true", help="print status, headers, and body as JSON")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _headers(pairs):
    out = {}
    for pair in pairs:
        if ":" not in pair:
            raise ValueError(f"header must use Name: value, got {pair}")
        key, value = pair.split(":", 1)
        out[key.strip()] = value.strip()
    return out


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        client = RetryClient(
            max_retries=args.max_retries, timeout=args.timeout, base_delay=args.base_delay
        )

        async def run():
            kwargs = {"headers": _headers(args.header)}
            if args.body is not None:
                kwargs["content"] = args.body
            return await client.request(args.method, args.url, **kwargs)

        response = asyncio.run(run())
        body = response.text
        if args.json:
            print(
                json.dumps(
                    {
                        "status": response.status_code,
                        "headers": dict(response.headers),
                        "body": body,
                    },
                    indent=2,
                )
            )
        else:
            print(f"HTTP {response.status_code}")
            sys.stdout.write(body)
        return 0 if response.status_code < 400 else 1
    except RetryExhaustedError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
