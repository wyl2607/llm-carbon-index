"""Phase 6H tests for pipeline/snapshot.py + manifest integrity.

Offline only. Covers the spec's Test requirements:
  - no secrets: the snapshot writer never persists API keys / auth headers,
    even when a key is present in the environment;
  - checksum integrity: the committed manifest's sha256 digests match the bytes
    of the committed snapshot inputs and the published output.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pipeline.config as config  # noqa: E402
from pipeline.manifest import sha256_file  # noqa: E402
from pipeline.snapshot import (  # noqa: E402
    capability_replay,
    grid_replay,
    write_snapshot,
)

DATE = "2026-06-14"
SECRET_MARKERS = ("api_key", "apikey", "authorization", "bearer", "x-api-key", "secret")


def test_writer_never_persists_env_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sentinel = "sk-SECRET-SENTINEL-DO-NOT-PERSIST"
    monkeypatch.setenv("OPENROUTER_API_KEY", sentinel)
    monkeypatch.setattr(config, "SNAPSHOTS_DIR", tmp_path / "snapshots")

    raw = {"data": [{"date": DATE, "model_permaslug": "openai/gpt-4o", "total_tokens": "100"}]}
    estimates = [
        {
            "region": "us-east",
            "carbon_intensity_gco2_kwh": 350.0,
            "grid_source": "annual_factor",
            "grid_source_id": "C-GRID-US-EAST-350",
        }
    ]
    inputs = write_snapshot(DATE, raw, estimates, "0.5.0")

    for path in inputs.values():
        text = path.read_text(encoding="utf-8")
        assert sentinel not in text, f"env secret leaked into {path.name}"
        low = text.lower()
        for marker in SECRET_MARKERS:
            assert marker not in low, f"secret-shaped key {marker!r} in {path.name}"


def test_committed_snapshot_has_no_secret_shaped_keys() -> None:
    snap_dir = config.SNAPSHOTS_DIR / DATE
    files = list(snap_dir.rglob("*.json"))
    assert files, "committed snapshot missing"
    for path in files:
        low = path.read_text(encoding="utf-8").lower()
        for marker in SECRET_MARKERS:
            assert marker not in low, f"secret-shaped key {marker!r} in committed {path}"


def test_manifest_checksums_match_committed_bytes() -> None:
    manifest = json.loads(config.MANIFEST_PATH.read_text(encoding="utf-8"))
    run = next(r for r in manifest["runs"] if r["data_date"] == DATE)

    snap_dir = config.SNAPSHOTS_DIR / DATE
    for name, digest in run["inputs"].items():
        assert sha256_file(snap_dir / name) == digest, f"manifest digest stale for {name}"

    output_path = config.OUTPUT_HISTORY_DIR / f"{DATE}.json"
    assert sha256_file(output_path) == run["output_sha256"], "manifest output digest stale"


def test_snapshot_freezes_capability_and_replay_reads_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A re-transcribed live capability file must not invalidate published history."""
    monkeypatch.setattr(config, "SNAPSHOTS_DIR", tmp_path / "snapshots")
    live = tmp_path / "model_capability.yaml"
    live.write_text("sources: []\nmodels:\n  gpt-4o:\n    capability_index: 44.0\n", encoding="utf-8")
    monkeypatch.setattr(config, "CAPABILITY_PATH", live)

    raw = {"data": [{"date": DATE, "model_permaslug": "openai/gpt-4o", "total_tokens": "100"}]}
    estimates = [
        {
            "region": "us-east",
            "carbon_intensity_gco2_kwh": 350.0,
            "grid_source": "annual_factor",
            "grid_source_id": "C-GRID-US-EAST-350",
        }
    ]
    write_snapshot(DATE, raw, estimates, "0.5.0")

    # The leaderboard drifts and the live snapshot is re-transcribed.
    live.write_text("sources: []\nmodels:\n  gpt-4o:\n    capability_index: 45.0\n", encoding="utf-8")

    frozen = capability_replay(DATE)
    assert frozen is not None
    assert "44.0" in frozen.read_text(encoding="utf-8")


def test_capability_replay_returns_none_when_not_frozen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "SNAPSHOTS_DIR", tmp_path / "snapshots")
    assert capability_replay(DATE) is None


def test_committed_snapshots_all_carry_frozen_capability() -> None:
    dates = sorted(p for p in config.SNAPSHOTS_DIR.iterdir() if p.is_dir())
    assert dates, "committed snapshots missing"
    missing = [p.name for p in dates if not (p / "capability.yaml").exists()]
    assert not missing, f"snapshots without a frozen capability.yaml: {missing}"


def _seed_grid_snapshot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point SNAPSHOTS_DIR at a fake date whose frozen grid only knows us-east."""
    monkeypatch.setattr(config, "SNAPSHOTS_DIR", tmp_path / "snapshots")
    grid_dir = config.SNAPSHOTS_DIR / DATE / "grid"
    grid_dir.mkdir(parents=True)
    (grid_dir / "us-east.json").write_text(
        json.dumps(
            {
                "region": "us-east",
                "gco2_per_kwh": 350.0,
                "grid_source": "annual_factor",
                "source_id": "C-GRID-US-EAST-350",
            }
        ),
        encoding="utf-8",
    )


def test_grid_replay_keeps_frozen_value_for_present_region(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_grid_snapshot(tmp_path, monkeypatch)
    # 350 (snapshot) != 380 (live annual row): replay must not re-resolve a frozen region.
    assert grid_replay(DATE)("us-east") == (350.0, "annual_factor", "C-GRID-US-EAST-350")


def test_grid_replay_falls_back_to_annual_factor_for_absent_region(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A region introduced after the snapshot date mirrors grid.py's annual fallback."""
    _seed_grid_snapshot(tmp_path, monkeypatch)
    assert grid_replay(DATE)("cn-east") == (562.0, "annual_factor", "C-GRID-MEE-2022")


def test_grid_replay_raises_for_region_absent_everywhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_grid_snapshot(tmp_path, monkeypatch)
    with pytest.raises(KeyError, match="atlantis-grid"):
        grid_replay(DATE)("atlantis-grid")
