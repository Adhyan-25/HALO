import pathlib
import subprocess
import sys
import tempfile
import unittest
import json

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import workflow_benchmark as benchmark


class WorkflowBenchmarkTests(unittest.TestCase):
    def test_ten_paired_cases_and_repeatable_report(self):
        one = benchmark.benchmark()
        two = benchmark.benchmark()
        self.assertEqual(one, two)
        self.assertEqual(one["schema_version"], 1)
        self.assertEqual(one["evidence"], "offline_synthetic_mock")
        self.assertEqual(one["brief_count"], 10)
        self.assertEqual(one["limits"], benchmark.DEFAULT_LIMITS)
        local = one["policies"]["local_first"]
        cloud = one["policies"]["cloud_only"]
        self.assertEqual([case["id"] for case in local["cases"]],
                         [case["id"] for case in cloud["cases"]])
        self.assertLess(local["totals"]["cloud_calls"], cloud["totals"]["cloud_calls"])
        self.assertGreater(local["totals"]["failures"], 0)
        self.assertTrue(all(call["route"] == "cloud" for case in cloud["cases"]
                            for call in case["attempts"]))

    def test_independent_oracle_counts_missed_and_extra_ids(self):
        self.assertEqual(benchmark.citation_score(["a", "b"], ["a", "d", "d"]),
                         {"correct": 1, "missing": 1, "unexpected": 1, "exact": False})
        self.assertEqual(benchmark.citation_score(["a"], ["a"])["exact"], True)

    def test_limits_block_calls_before_accounting(self):
        report = benchmark.benchmark(limits={
            "max_attempts": 3, "max_cloud_calls": 1,
            "max_input_output_tokens": 1, "max_synthetic_latency_ms": 3000,
        })
        for policy in report["policies"].values():
            self.assertEqual(policy["totals"]["completed"], 0)
            self.assertEqual(policy["totals"]["cloud_calls"], 0)
            self.assertEqual(policy["totals"]["retries"], 0)
            self.assertEqual(policy["totals"]["estimated_cloud_cost_usd"], "0.000000")
            self.assertTrue(all(c["failure"] == "token_cap" for c in policy["cases"]))

    def test_retry_and_cost_include_every_dispatched_attempt(self):
        report = benchmark.benchmark()["policies"]
        for policy in report.values():
            calls = [row for c in policy["cases"] for row in c["attempts"]]
            self.assertEqual(policy["totals"]["cloud_calls"],
                             sum(row["route"] == "cloud" for row in calls))
            self.assertEqual(policy["totals"]["retries"],
                             sum(max(0, len(c["attempts"]) - 1) for c in policy["cases"]))
            self.assertEqual(policy["totals"]["synthetic_latency_ms"],
                             sum(row["synthetic_latency_ms"] for row in calls))
            self.assertEqual(policy["totals"]["estimated_cloud_cost_micro_usd"],
                             sum(row["estimated_cloud_cost_micro_usd"] for row in calls))
            self.assertTrue(all(len(c["attempts"]) <= benchmark.DEFAULT_LIMITS["max_attempts"]
                                for c in policy["cases"]))

    def test_report_rejects_fixture_with_missing_expected_source(self):
        data = json.loads(benchmark.FIXTURE.read_text(encoding="utf-8"))
        data["briefs"][0]["expected_citations"] = ["absent"]
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder, "bad.json")
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "expected citations"):
                benchmark.benchmark(path)

    def test_cli_json_evidence_label(self):
        out = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "workflow_benchmark.py"), "--json"],
            check=True, capture_output=True, text=True, cwd="/",
        ).stdout
        self.assertEqual(json.loads(out)["evidence"], "offline_synthetic_mock")


if __name__ == "__main__":
    unittest.main()
