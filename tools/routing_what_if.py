"""Offline routing what-if calculator. Synthetic assumptions; never sends requests."""
from __future__ import annotations

import argparse
import json


def simulate(*, requests: int, local_misses_every: int, cloud_fail_every: int,
             cloud_quota: int, retries: int, policy: str = "local-first") -> dict:
    """Replay deterministic failure periods and a hard cap on paid/free cloud attempts."""
    bounds = (
        ("requests", requests, 100_000), ("local_misses_every", local_misses_every, 100_000),
        ("cloud_fail_every", cloud_fail_every, 400_000), ("cloud_quota", cloud_quota, 400_000),
        ("retries", retries, 3),
    )
    for name, value, max_value in bounds:
        if type(value) is not int or not 0 <= value <= max_value:
            raise ValueError(f"{name} must be a whole number from 0 to {max_value}.")
    if policy not in {"local-first", "cloud-only"}:
        raise ValueError("Choose local-first or cloud-only.")
    report = dict(mode="offline hypothetical", policy=policy, requests=requests,
                  completed=0, local_completed=0, cloud_completed=0, cloud_attempts=0,
                  retry_attempts=0, failed=0, stopped_by_quota=0)
    for index in range(1, requests + 1):
        if policy == "local-first" and not (local_misses_every and index % local_misses_every == 0):
            report["local_completed"] += 1
            continue
        for attempt in range(retries + 1):
            if report["cloud_attempts"] >= cloud_quota:
                report["stopped_by_quota"] += 1
                break
            report["cloud_attempts"] += 1
            if attempt:
                report["retry_attempts"] += 1
            if not (cloud_fail_every and report["cloud_attempts"] % cloud_fail_every == 0):
                report["cloud_completed"] += 1
                break
        else:
            report["failed"] += 1
    report["completed"] = report["local_completed"] + report["cloud_completed"]
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--local-misses-every", type=int, default=4, help="Nth synthetic local miss; 0 means none.")
    parser.add_argument("--cloud-fail-every", type=int, default=8, help="Nth synthetic cloud failure; 0 means none.")
    parser.add_argument("--cloud-quota", type=int, default=30, help="Max cloud attempts, including failed calls and retries.")
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--policy", choices=("local-first", "cloud-only"), default="local-first")
    args = parser.parse_args()
    try:
        print(json.dumps(simulate(**vars(args)), indent=2))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
