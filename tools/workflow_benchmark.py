#!/usr/bin/env python3
"""Replay HALO routing choices on versioned synthetic fixtures, without network access.

Run: python tools/workflow_benchmark.py [--json]
No wall-clock samples, real model outputs, provider prices, or bills are used.
"""

import argparse
from collections import Counter
import json
from pathlib import Path

FIXTURE = Path(__file__).with_name("workflow_benchmark_v1.json")
DEFAULT_LIMITS = {
    "max_attempts": 3,
    "max_cloud_calls": 2,
    "max_input_output_tokens": 1024,
    "max_synthetic_latency_ms": 3000,
}
POLICIES = ("local_first", "cloud_only")
# Invented fixture rates: one dollar per million tokens == one microdollar per token.
MOCK_CLOUD_MICRO_USD_PER_TOKEN = {"input": 2, "output": 6}
OUTCOMES = {"answer", "timeout", "refusal", "unavailable"}


def load_fixture(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or data.get("evidence") != "offline_synthetic_mock":
        raise ValueError("unsupported fixture version or evidence label")
    briefs = data.get("briefs", [])
    if not isinstance(briefs, list) or len(briefs) != 10:
        raise ValueError("fixture v1 must contain exactly ten briefs")
    ids = set()
    for case in briefs:
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id or case_id in ids:
            raise ValueError("each brief needs a unique nonempty ID")
        ids.add(case_id)
        if not isinstance(case.get("brief"), str) or not case["brief"].strip():
            raise ValueError(f"{case_id}: missing brief")
        sources = case.get("sources")
        if not isinstance(sources, dict) or not sources or any(
            not key or not isinstance(value, str) or not value.strip()
            for key, value in sources.items()
        ):
            raise ValueError(f"{case_id}: missing or invalid sources")
        expected = case.get("expected_citations")
        if not isinstance(expected, list) or not expected or any(
            not isinstance(key, str) or key not in sources for key in expected
        ) or len(set(expected)) != len(expected):
            raise ValueError(f"{case_id}: expected citations must map to unique source IDs")
        replay = case.get("mock_attempts", {})
        if set(replay) != {"local", "cloud"}:
            raise ValueError(f"{case_id}: both replay routes are required")
        for route, responses in replay.items():
            if not isinstance(responses, list) or not responses or (route == "local" and len(responses) != 1):
                raise ValueError(f"{case_id}: invalid {route} attempts")
            for response in responses:
                if response.get("outcome") not in OUTCOMES or any(
                    type(response.get(key)) is not int or response[key] < 0
                    for key in ("latency_ms", "input_tokens", "output_tokens")
                ):
                    raise ValueError(f"{case_id}: invalid mocked attempt")
                cited = response.get("citations", [])
                if not isinstance(cited, list) or not all(isinstance(item, str) for item in cited):
                    raise ValueError(f"{case_id}: citations must be a list of IDs")
    return data


def citation_score(expected, returned):
    expected, returned = set(expected), set(returned)
    return {
        "correct": len(expected & returned),
        "missing": len(expected - returned),
        "unexpected": len(returned - expected),
        "exact": expected == returned,
    }


def usd(micro_usd):
    return f"{micro_usd // 1_000_000}.{micro_usd % 1_000_000:06d}"


def run_case(case, policy, limits):
    scripts = case["mock_attempts"]
    plan = ([("local", scripts["local"][0])] if policy == "local_first" else [])
    plan += [("cloud", response) for response in scripts["cloud"]]
    attempts, returned = [], []
    latency = tokens = cost = clouds = 0
    stop = "mock_attempts_exhausted"
    for route, response in plan:
        attempt_tokens = response["input_tokens"] + response["output_tokens"]
        if len(attempts) >= limits["max_attempts"]:
            stop = "attempt_cap"
        elif route == "cloud" and clouds >= limits["max_cloud_calls"]:
            stop = "cloud_call_cap"
        elif tokens + attempt_tokens > limits["max_input_output_tokens"]:
            stop = "token_cap"
        elif latency + response["latency_ms"] > limits["max_synthetic_latency_ms"]:
            stop = "synthetic_latency_cap"
        else:
            stop = "mock_attempts_exhausted"
            attempt_cost = 0
            if route == "cloud":
                clouds += 1
                attempt_cost = sum(
                    response[f"{kind}_tokens"] * price
                    for kind, price in MOCK_CLOUD_MICRO_USD_PER_TOKEN.items()
                )
                cost += attempt_cost
            tokens += attempt_tokens
            latency += response["latency_ms"]
            returned = response.get("citations", []) if response["outcome"] == "answer" else []
            outcome = response["outcome"]
            # The router checks source availability, never the expected (scoring) answer.
            if outcome == "answer" and (not returned or not set(returned) <= case["sources"].keys()):
                outcome = "invalid_citations"
            attempts.append({
                "route": route,
                "outcome": outcome,
                "synthetic_latency_ms": response["latency_ms"],
                "input_tokens": response["input_tokens"],
                "output_tokens": response["output_tokens"],
                "estimated_cloud_cost_micro_usd": attempt_cost,
            })
            if outcome == "answer":
                stop = None
                break
            continue
        break
    accepted = sorted(set(returned)) if stop is None else []
    return {
        "id": case["id"],
        "attempts": attempts,
        "completed": stop is None,
        "failure": stop,
        "last_attempt_outcome": attempts[-1]["outcome"] if attempts else None,
        "expected_citations": case["expected_citations"],
        "returned_citations": accepted,
        "citation_score": citation_score(case["expected_citations"], accepted),
        "cloud_calls": clouds,
        "retries": max(0, len(attempts) - 1),
        "input_output_tokens": tokens,
        "synthetic_latency_ms": latency,
        "estimated_cloud_cost_micro_usd": cost,
        "estimated_cloud_cost_usd": usd(cost),
    }


def summarize(cases):
    totals = {key: sum(case[key] for case in cases) for key in (
        "completed", "cloud_calls", "retries", "input_output_tokens",
        "synthetic_latency_ms", "estimated_cloud_cost_micro_usd",
    )}
    totals["failures"] = len(cases) - totals["completed"]
    totals["failure_reasons"] = dict(sorted(Counter(
        case["failure"] for case in cases if case["failure"]
    ).items()))
    totals["estimated_cloud_cost_usd"] = usd(totals["estimated_cloud_cost_micro_usd"])
    totals["mean_synthetic_latency_ms"] = round(totals["synthetic_latency_ms"] / len(cases), 2)
    for key in ("correct", "missing", "unexpected", "exact"):
        totals[f"citation_{key}"] = sum(case["citation_score"][key] for case in cases)
    totals["citation_exact_match_rate"] = totals["citation_exact"] / len(cases)
    return totals


def benchmark(path=FIXTURE, limits=None):
    limits = dict(DEFAULT_LIMITS if limits is None else limits)
    if set(limits) != set(DEFAULT_LIMITS) or any(type(v) is not int or v < 0 for v in limits.values()):
        raise ValueError("limits must use the four nonnegative integer cap fields")
    data = load_fixture(path)
    policies = {}
    for policy in POLICIES:
        cases = [run_case(case, policy, limits) for case in data["briefs"]]
        policies[policy] = {"totals": summarize(cases), "cases": cases}
    return {
        "schema_version": 1,
        "fixture_version": data["fixture_version"],
        "evidence": data["evidence"],
        "brief_count": len(data["briefs"]),
        "limits": limits,
        "mock_cloud_micro_usd_per_token": MOCK_CLOUD_MICRO_USD_PER_TOKEN,
        "notes": [
            "Synthetic replay only; no inference or network calls.",
            "Latency and cost are invented fixture estimates, not measured performance or provider prices.",
            "Exact citation rate includes failed briefs in its denominator and ignores duplicate citations.",
            "Cloud estimate excludes local compute, subscriptions, and actual charged amounts.",
        ],
        "policies": policies,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit the complete versioned JSON report")
    args = parser.parse_args()
    report = benchmark()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return
    count = report["brief_count"]
    print(f"HALO workflow benchmark · {report['fixture_version']} · {count} paired briefs")
    for note in report["notes"]:
        print(f"  {note}")
    print(f"  Shared per-brief limits: {report['limits']}")
    for name, policy in report["policies"].items():
        t = policy["totals"]
        print(
            f"{name}: complete {t['completed']}/{count}; exact citations {t['citation_exact']}/{count}; "
            f"synthetic latency {t['mean_synthetic_latency_ms']:.2f} ms/brief; "
            f"cloud calls {t['cloud_calls']}; retries {t['retries']}; "
            f"mock cloud cost USD {t['estimated_cloud_cost_usd']}; failures {t['failures']}"
        )
        for case in policy["cases"]:
            if case["failure"]:
                print(f"  {case['id']}: {case['failure']} (last outcome: {case['last_attempt_outcome'] or 'none'})")


if __name__ == "__main__":
    main()
