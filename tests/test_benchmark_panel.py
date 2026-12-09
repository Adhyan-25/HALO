"""Prevent the public replay view from drifting from the offline benchmark."""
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
