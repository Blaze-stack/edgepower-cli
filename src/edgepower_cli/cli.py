from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any

from . import __version__
from .client import EdgePowerClient, EdgePowerClientError


TERMINAL_STATUSES = {"succeeded", "failed", "cancelled"}


def parse_key_values(items: list[str]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"expected key=value, got {item!r}")
        key, raw_value = item.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError("key cannot be empty")
        values[key] = parse_value(raw_value)
    return values


def parse_value(value: str) -> Any:
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.version:
        print(f"edgepower-cli {__version__}")
        return 0

    if not args.command:
        parser.print_help()
        return 2

    base_url = args.url or os.environ.get("EDGEPOWER_COORDINATOR_URL")
    if not base_url:
        print("error: provide --url or set EDGEPOWER_COORDINATOR_URL", file=sys.stderr)
        return 2

    client = EdgePowerClient(base_url=base_url, timeout=args.timeout)
    try:
        result = run_command(client, args)
    except (ValueError, EdgePowerClientError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if result is not None:
        print(json.dumps(result, indent=2, sort_keys=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="edgepower-cli")
    parser.add_argument("--url", help="Coordinator base URL. Defaults to EDGEPOWER_COORDINATOR_URL.")
    parser.add_argument("--timeout", type=float, default=10.0, help="HTTP timeout in seconds.")
    parser.add_argument("--version", action="store_true", help="Print version and exit.")

    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("health", help="Check coordinator health.")

    register = subparsers.add_parser("register-node", help="Register or update a node.")
    register.add_argument("--node-id", required=True)
    register.add_argument("--public-key", default="manual")
    register.add_argument("--capacity", action="append", default=[], help="Capacity key=value. Repeatable.")

    create = subparsers.add_parser("create-job", help="Create an allowlisted job.")
    create.add_argument("kind", choices=["echo", "sha256", "sleep", "checksum"])
    create.add_argument("--payload", action="append", default=[], help="Payload key=value. Repeatable.")

    job = subparsers.add_parser("job", help="Inspect one job.")
    job.add_argument("job_id")

    events = subparsers.add_parser("events", help="List audit events.")
    events.add_argument("--limit", type=int, default=25)

    wait = subparsers.add_parser("wait", help="Poll a job until it finishes.")
    wait.add_argument("job_id")
    wait.add_argument("--interval", type=float, default=2.0)
    wait.add_argument("--max-seconds", type=float, default=60.0)

    return parser


def run_command(client: EdgePowerClient, args: argparse.Namespace) -> dict[str, Any] | None:
    if args.command == "health":
        return client.health()
    if args.command == "register-node":
        return client.register_node(args.node_id, args.public_key, parse_key_values(args.capacity))
    if args.command == "create-job":
        return client.create_job(args.kind, parse_key_values(args.payload))
    if args.command == "job":
        return client.get_job(args.job_id)
    if args.command == "events":
        if args.limit < 1:
            raise ValueError("limit must be positive")
        return client.events(args.limit)
    if args.command == "wait":
        return wait_for_job(client, args.job_id, args.interval, args.max_seconds)
    raise ValueError(f"unknown command {args.command}")


def wait_for_job(
    client: EdgePowerClient,
    job_id: str,
    interval: float,
    max_seconds: float,
) -> dict[str, Any]:
    if interval <= 0:
        raise ValueError("interval must be positive")
    if max_seconds <= 0:
        raise ValueError("max-seconds must be positive")

    deadline = time.monotonic() + max_seconds
    last_job: dict[str, Any] | None = None
    while time.monotonic() <= deadline:
        last_job = client.get_job(job_id)
        status = str(last_job.get("status", ""))
        if status in TERMINAL_STATUSES:
            return last_job
        time.sleep(interval)

    return {"timeout": True, "job": last_job}
