"""Generate the static harness replay panel with its offline CSV download from the versioned Python fixture.

Check: python -m tools.render_benchmark_panel
Refresh: python -m tools.render_benchmark_panel --write
"""
import argparse
from base64 import b64encode
import csv
from io import StringIO
from html import escape
from pathlib import Path

from tools.workflow_benchmark import benchmark

PAGE = Path(__file__).resolve().parents[1] / "web" / "harness.html"
CSV_NAME = "halo-synthetic-routing-benchmark.csv"
START = "    <!-- BEGIN GENERATED BENCHMARK PANEL -->"
END = "    <!-- END GENERATED BENCHMARK PANEL -->"


def case_outcome(case):
    if not case["completed"]:
        return "Stopped: " + case["failure"].replace("_", " ")
    return "Exact citations" if case["citation_score"]["exact"] else "Citation mismatch"


def paired_csv(report):
    fields = ("completed", "exact_citations", "stop_reason", "cloud_calls", "retries",
              "fixture_latency_ms", "mock_cloud_cost_usd")
    policies = ("local_first", "cloud_only")
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("evidence", "fixture_version", "brief_id", *(
        f"{policy}_{field}" for policy in policies for field in fields
    )))
    local = report["policies"]["local_first"]["cases"]
    cloud = {case["id"]: case for case in report["policies"]["cloud_only"]["cases"]}

    def cells(case):
        return (int(case["completed"]), int(case["citation_score"]["exact"]),
                case["failure"] or "", case["cloud_calls"], case["retries"],
                case["synthetic_latency_ms"], case["estimated_cloud_cost_usd"])

    for case in local:
        writer.writerow(("synthetic_replay", report["fixture_version"], case["id"],
                         *cells(case), *cells(cloud[case["id"]])))
    return stream.getvalue().encode("utf-8")


def panel(report):
    count = report["brief_count"]
    local = report["policies"]["local_first"]["totals"]
    cloud = report["policies"]["cloud_only"]["totals"]
    metrics = (
        ("Completed briefs", "completed", f"/{count}", str),
        ("Exact citations", "citation_exact", f"/{count}", str),
        ("Cloud calls", "cloud_calls", "", str),
        ("Retries", "retries", "", str),
        ("Fixture time per brief", "mean_synthetic_latency_ms", " ms", lambda value: f"{value:g}"),
        ("Mock cloud cost", "estimated_cloud_cost_usd", "", lambda value: f"${value}"),
    )
    rows = "\n".join(
        f'          <tr><th scope="row">{label}</th><td>{fmt(local[key])}{suffix}</td>'
        f'<td>{fmt(cloud[key])}{suffix}</td></tr>'
        for label, key, suffix, fmt in metrics
    )
    local_cases = report["policies"]["local_first"]["cases"]
    cloud_cases = {case["id"]: case for case in report["policies"]["cloud_only"]["cases"]}
    case_rows = "\n".join(
        f'            <tr data-benchmark-brief="{escape(case["id"])}">'
        f'<th scope="row">{escape(case["id"].replace("-", " ").capitalize())}</th>'
        f'<td>{escape(case_outcome(case))}</td><td>{escape(case_outcome(cloud_cases[case["id"]]))}</td></tr>'
        for case in local_cases
    )
    version = escape(report["fixture_version"])
    download = b64encode(paired_csv(report)).decode("ascii")
    return f'''{START}
    <section class="harness-panel" aria-labelledby="benchmark-title">
      <h2 id="benchmark-title">Routing benchmark</h2>
      <p><strong>Synthetic replay.</strong> Both routes use the same {count} briefs and limits. No model ran. Times and costs are fixture estimates, not measured latency or provider prices.</p>
      <table class="harness-benchmark">
        <caption>{version} · {count} paired briefs</caption>
        <thead><tr><th scope="col">Metric</th><th scope="col">Local-first</th><th scope="col">Cloud-only</th></tr></thead>
        <tbody>
{rows}
        </tbody>
      </table>
      <details class="harness-detail">
        <summary>See each brief</summary>
        <table class="harness-benchmark">
          <caption>Simulated outcomes by brief</caption>
          <thead><tr><th scope="col">Brief</th><th scope="col">Local-first</th><th scope="col">Cloud-only</th></tr></thead>
          <tbody>
{case_rows}
          </tbody>
        </table>
      </details>
      <p class="harness-detail"><a href="data:text/csv;charset=utf-8;base64,{download}" download="{CSV_NAME}">Download synthetic results (CSV)</a></p>
      <p class="harness-detail">Exact citation counts include failed briefs in the denominator. Mock cost excludes local compute and subscriptions. <a href="https://github.com/Adhyan-25/HALO/blob/main/tools/workflow_benchmark.py">View the fixtures and replay command</a>.</p>
    </section>
{END}'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="refresh the generated benchmark panel and its embedded CSV")
    args = cli.parse_args()
    html = PAGE.read_text(encoding="utf-8")
    if html.count(START) != 1 or html.count(END) != 1:
        cli.error("expected a single benchmark marker pair")
    before, _, rest = html.partition(START)
    _, _, after = rest.partition(END)
    expected = before + panel(benchmark()) + after
    if args.write:
        PAGE.write_text(expected, encoding="utf-8")
    elif html != expected:
        cli.error("benchmark panel or CSV is out of date; run this module with --write")


if __name__ == "__main__":
    main()
