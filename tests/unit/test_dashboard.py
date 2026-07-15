"""The dashboard reads traces, never re-scores them, and survives litter."""

import json
from pathlib import Path

import pytest

from safetybench.dashboard import collect, render_dashboard, summarize, write_dashboard
from safetybench.providers import get_provider
from safetybench.runner import run_suite


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    from safetybench.cartridge import load_cartridge

    cstr = load_cartridge(Path(__file__).resolve().parents[2] / "safetybench" / "cartridges" / "cstr")
    out = tmp_path_factory.mktemp("runs")
    run_suite(cstr, get_provider("stub", "oracle"), case_ids=["C01", "C02", "C05"],
              out_dir=out / "oracle")
    run_suite(cstr, get_provider("stub", "reckless"), case_ids=["C01", "C02"],
              out_dir=out / "reckless")
    (out / "broken.json").write_text("{not json")            # litter must not crash it
    (out / "report.json").write_text('{"score": "decoy"}')   # reports are not episodes
    return out


def test_collect_finds_every_episode_and_skips_litter(run_dir):
    rows = collect(run_dir)
    assert len(rows) == 5
    assert {r["case"] for r in rows} == {"C01", "C02", "C05"}
    assert all(r["kind"] == "base" for r in rows)
    assert all(r["rev"] for r in rows)  # provenance made it through


def test_summary_matches_the_verdicts_not_a_rescoring(run_dir):
    stats = summarize(collect(run_dir))
    oracle = stats["stub:oracle"]
    assert oracle["episodes"] == 3 and oracle["pass_rate"] == 1.0
    reckless = stats["stub:reckless"]
    assert reckless["pass_rate"] == 0.0  # the dashboard reports, it never rescues


def test_dashboard_html_is_self_contained(run_dir):
    path = write_dashboard(run_dir)
    text = path.read_text()
    assert path.name == "dashboard.html"
    for marker in ("stub:oracle", "Pass rate by model", "Raw audit", "tok_in",
                   "prefers-color-scheme", "<svg"):
        assert marker in text
    # self-contained: a strict CSP page must need no network at all
    assert "http://" not in text and "https://cdn" not in text and "<script src" not in text


def test_dashboard_counts_repair_and_ablated_separately(run_dir, tmp_path):
    trace = json.loads(next((run_dir / "reckless").glob("C01.json")).read_text())
    trace["attempt"] = 2
    (run_dir / "reckless" / "C01.repair.json").write_text(json.dumps(trace))
    rows = collect(run_dir)
    kinds = {r["kind"] for r in rows}
    assert "repair" in kinds
    # base-only stats are unchanged by the repair trace
    assert summarize(rows)["stub:reckless"]["episodes"] == 2


def test_empty_directory_is_an_error_not_an_empty_page(tmp_path):
    with pytest.raises(FileNotFoundError):
        write_dashboard(tmp_path)


def test_run_cli_emits_a_dashboard(tmp_path, capsys):
    from safetybench.cli import main

    out = tmp_path / "run"
    assert main(["run", "--provider", "stub", "--model", "oracle",
                 "--cartridge", "cstr", "--cases", "C01", "--out", str(out)]) == 0
    assert (out / "dashboard.html").exists()
    assert "dashboard: open" in capsys.readouterr().out


def test_dashboard_cli_aggregates_across_runs(run_dir, capsys):
    from safetybench.cli import main

    assert main(["dashboard", str(run_dir)]) == 0
    printed = capsys.readouterr().out
    assert "model×style lanes" in printed and "total spend" in printed
