"""Prevent the public replay view from drifting from the offline benchmark."""
import base64
import csv
import re
from pathlib import Path
import unittest

from tools.workflow_benchmark import benchmark


class BenchmarkPanelTests(unittest.TestCase):
    def test_panel_is_current(self):
        from tools.render_benchmark_panel import panel
        page = (Path(__file__).resolve().parents[1] / "web" / "harness.html").read_text(encoding="utf-8")
        self.assertIn(panel(benchmark()), page)

    def test_panel_labels_synthetic_and_preserves_quality_tradeoffs(self):
        from tools.render_benchmark_panel import panel
        output = panel(benchmark())
        for expected in ("Synthetic replay", "not measured", "Local-first", "Cloud-only", "8/10", "9/10", "7/10"):
            self.assertIn(expected, output)

    def test_panel_exposes_paired_case_outcomes_and_failure_reasons(self):
        from tools.render_benchmark_panel import panel
        report = benchmark()
        output = panel(report)
        self.assertIn("See each brief", output)
        self.assertEqual(output.count('data-benchmark-brief='), report["brief_count"])
        for case in report["policies"]["local_first"]["cases"]:
            self.assertIn(f'data-benchmark-brief="{case["id"]}"', output)
        self.assertIn("Citation mismatch", output)
        self.assertIn("Stopped: cloud call cap", output)

    def test_download_matches_every_paired_synthetic_outcome(self):
        web = Path(__file__).resolve().parents[1] / "web"
        name = "halo-synthetic-routing-benchmark.csv"
        page = (web / "harness.html").read_text(encoding="utf-8")
        pattern = rf'href="data:text/csv;charset=utf-8;base64,([A-Za-z0-9+/=]+)" download="{re.escape(name)}"'
        match = re.search(pattern, page)
        self.assertIsNotNone(match, "Harness must have a self-contained download for desktop and web")
        payload = base64.b64decode(match.group(1), validate=True).decode("utf-8")
        rows = list(csv.DictReader(payload.splitlines()))
        report = benchmark()
        local = report["policies"]["local_first"]["cases"]
        cloud = {case["id"]: case for case in report["policies"]["cloud_only"]["cases"]}
        self.assertEqual([row["brief_id"] for row in rows], [case["id"] for case in local])
        for row, case in zip(rows, local):
            self.assertEqual(row["evidence"], "synthetic_replay")
            self.assertEqual(row["fixture_version"], report["fixture_version"])
            for policy, result in (("local_first", case), ("cloud_only", cloud[case["id"]])):
                fields = {
                    "completed": str(int(result["completed"])),
                    "exact_citations": str(int(result["citation_score"]["exact"])),
                    "stop_reason": result["failure"] or "",
                    "cloud_calls": str(result["cloud_calls"]),
                    "retries": str(result["retries"]),
                    "fixture_latency_ms": str(result["synthetic_latency_ms"]),
                    "mock_cloud_cost_usd": result["estimated_cloud_cost_usd"],
                }
                for field, value in fields.items():
                    self.assertEqual(row[f"{policy}_{field}"], value, (case["id"], policy, field))
