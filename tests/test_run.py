"""Tests for pipeline.run failure guards (no empty-day publication)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pipeline.config as cfg
import pipeline.run as run_mod
import pipeline.snapshot as snapshot_mod


def _patch_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    out_dir = tmp_path / "output"
    out_dir.mkdir()
    hist_dir = out_dir / "history"
    hist_dir.mkdir()
    snap_dir = tmp_path / "snapshots"
    norm_path = tmp_path / "normalized.jsonl"
    cap_path = tmp_path / "capability.yaml"
    cap_path.write_text("sources: []\nmodels: {}\n", encoding="utf-8")

    monkeypatch.setattr(cfg, "OUTPUT_DIR", out_dir)
    monkeypatch.setattr(cfg, "OUTPUT_LATEST_PATH", out_dir / "latest.json")
    monkeypatch.setattr(cfg, "OUTPUT_HISTORY_DIR", hist_dir)
    monkeypatch.setattr(cfg, "OUTPUT_TIMESERIES_PATH", out_dir / "timeseries.json")
    monkeypatch.setattr(cfg, "SENSITIVITY_PATH", out_dir / "sensitivity.json")
    monkeypatch.setattr(cfg, "MANIFEST_PATH", out_dir / "manifest.json")
    monkeypatch.setattr(cfg, "SNAPSHOTS_DIR", snap_dir)
    monkeypatch.setattr(cfg, "NORMALIZED_PATH", norm_path)
    monkeypatch.setattr(cfg, "CAPABILITY_PATH", cap_path)
    monkeypatch.setattr(run_mod, "code_git_sha", lambda: "testsha")
    monkeypatch.setattr(snapshot_mod, "code_git_sha", lambda: "testsha")
    return out_dir, hist_dir, snap_dir


def _seed_previous_outputs(out_dir: Path, hist_dir: Path, snap_dir: Path) -> dict[Path, bytes]:
    prev_latest = out_dir / "latest.json"
    prev_latest.write_text('{"data_date": "2026-12-27"}\n', encoding="utf-8")
    prev_hist = hist_dir / "2026-12-27.json"
    prev_hist.write_text('{"data_date": "2026-12-27"}\n', encoding="utf-8")
    prev_snap = snap_dir / "2026-12-27" / "openrouter.json"
    prev_snap.parent.mkdir(parents=True, exist_ok=True)
    prev_snap.write_text('{"data": []}\n', encoding="utf-8")
    return {
        prev_latest: prev_latest.read_bytes(),
        prev_hist: prev_hist.read_bytes(),
        prev_snap: prev_snap.read_bytes(),
    }


def test_empty_payload_fails_without_touching_prior_outputs(tmp_path, monkeypatch):
    out_dir, hist_dir, snap_dir = _patch_paths(tmp_path, monkeypatch)
    before = _seed_previous_outputs(out_dir, hist_dir, snap_dir)
    monkeypatch.setattr(run_mod, "fetch_rankings_daily", lambda date: {"data": []})

    with pytest.raises(RuntimeError) as exc:
        run_mod.run("2026-12-28")

    message = str(exc.value)
    assert "2026-12-28" in message
    assert "0 row(s)" in message
    for path, content in before.items():
        assert path.read_bytes() == content
    assert not (cfg.NORMALIZED_PATH).exists()
    assert not (out_dir / "manifest.json").exists()
    assert not (hist_dir / "2026-12-28.json").exists()


def test_day_with_only_other_or_zero_token_rows_fails(tmp_path, monkeypatch):
    out_dir, hist_dir, snap_dir = _patch_paths(tmp_path, monkeypatch)
    before = _seed_previous_outputs(out_dir, hist_dir, snap_dir)
    raw = {
        "data": [
            {"date": "2026-12-28", "model_permaslug": "other", "total_tokens": "100"},
            {"date": "2026-12-28", "model_permaslug": "openai/gpt-4o", "total_tokens": "0"},
        ]
    }
    monkeypatch.setattr(run_mod, "fetch_rankings_daily", lambda date: raw)

    with pytest.raises(RuntimeError) as exc:
        run_mod.run("2026-12-28")

    message = str(exc.value)
    assert "2026-12-28" in message
    assert "2 row(s)" in message
    for path, content in before.items():
        assert path.read_bytes() == content
    assert not (cfg.NORMALIZED_PATH).exists()


def test_payload_for_other_date_is_rejected_with_row_count(tmp_path, monkeypatch):
    out_dir, hist_dir, snap_dir = _patch_paths(tmp_path, monkeypatch)
    raw = {
        "data": [
            {"date": "2026-12-27", "model_permaslug": "openai/gpt-4o", "total_tokens": "100"},
        ]
    }
    monkeypatch.setattr(run_mod, "fetch_rankings_daily", lambda date: raw)

    with pytest.raises(RuntimeError) as exc:
        run_mod.run("2026-12-28")

    message = str(exc.value)
    assert "2026-12-28" in message
    assert "1 row(s)" in message
    assert not (out_dir / "latest.json").exists()
    assert not (hist_dir / "2026-12-28.json").exists()
