"""Tests for pipeline/regenerate.py — offline regeneration on tmp copies of 3 dates."""
from __future__ import annotations

import json
import platform
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pipeline.config as config  # noqa: E402
import pipeline.regenerate as regenerate  # noqa: E402
from pipeline import METHODOLOGY_VERSION  # noqa: E402
from pipeline.manifest import sha256_file  # noqa: E402
from pipeline.output import validate  # noqa: E402

DATES = ["2026-06-14", "2026-09-20", "2026-12-22"]
FAKE_SHA = "f" * 40


def _setup_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Copy 3 real snapshots + history docs into tmp and point config there."""
    snaps = tmp_path / "snapshots"
    hist = tmp_path / "history"
    out = tmp_path / "output"
    snaps.mkdir()
    hist.mkdir()
    out.mkdir()

    real_manifest = json.loads(config.MANIFEST_PATH.read_text(encoding="utf-8"))
    runs = [r for r in real_manifest["runs"] if r.get("data_date") in DATES]
    assert {r["data_date"] for r in runs} == set(DATES)
    (out / "manifest.json").write_text(
        json.dumps({"runs": runs}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    for d in DATES:
        shutil.copytree(config.SNAPSHOTS_DIR / d, snaps / d)
        shutil.copy2(
            config.OUTPUT_HISTORY_DIR / f"{d}.json", hist / f"{d}.json"
        )

    monkeypatch.setattr(config, "SNAPSHOTS_DIR", snaps)
    monkeypatch.setattr(config, "OUTPUT_HISTORY_DIR", hist)
    monkeypatch.setattr(config, "OUTPUT_HISTORY_INDEX_PATH", hist / "index.json")
    monkeypatch.setattr(config, "OUTPUT_DIR", out)
    monkeypatch.setattr(config, "OUTPUT_LATEST_PATH", out / "latest.json")
    monkeypatch.setattr(config, "OUTPUT_TIMESERIES_PATH", out / "timeseries.json")
    monkeypatch.setattr(config, "MANIFEST_PATH", out / "manifest.json")
    monkeypatch.setattr(config, "SENSITIVITY_PATH", out / "sensitivity.json")
    monkeypatch.setattr(regenerate, "code_git_sha", lambda: FAKE_SHA)
    monkeypatch.setattr(regenerate, "dirty_tracked_paths", lambda: [])
    return {"snaps": snaps, "hist": hist, "out": out, "runs": runs}


def _snapshot_bytes(snaps: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(snaps)): p.read_bytes()
        for p in sorted(snaps.rglob("*"))
        if p.is_file()
    }


def test_regenerate_full_tree(tmp_path, monkeypatch, capsys):
    tree = _setup_tree(tmp_path, monkeypatch)
    hist, snaps, out = tree["hist"], tree["snaps"], tree["out"]

    old_docs = {d: json.loads((hist / f"{d}.json").read_text()) for d in DATES}
    old_resolved = {
        d: json.loads((snaps / d / "resolved.json").read_text()) for d in DATES
    }
    before_snaps = _snapshot_bytes(snaps)
    old_run_by_date = {r["data_date"]: r for r in tree["runs"]}

    rc = regenerate.main(["--workers", "2"])
    assert rc == 0
    assert "regenerated 3 date(s)" in capsys.readouterr().out

    for d in DATES:
        raw = (hist / f"{d}.json").read_text(encoding="utf-8")
        doc = json.loads(raw)
        assert doc["methodology_version"] == METHODOLOGY_VERSION == "0.11.0"
        assert doc["generated_at"] == old_docs[d]["generated_at"]
        validate(doc)
        expected = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
        assert raw == expected

        resolved = json.loads((snaps / d / "resolved.json").read_text())
        assert resolved["methodology_version"] == METHODOLOGY_VERSION
        assert resolved["code_git_sha"] == FAKE_SHA
        for k, v in old_resolved[d].items():
            if k not in ("methodology_version", "code_git_sha"):
                assert resolved[k] == v
        assert set(resolved) == set(old_resolved[d])

    # Other snapshot files are untouched byte-for-byte.
    after_snaps = _snapshot_bytes(snaps)
    for rel, data in before_snaps.items():
        if not rel.endswith("resolved.json"):
            assert after_snaps[rel] == data

    index = json.loads((hist / "index.json").read_text())
    assert [e["data_date"] for e in index] == DATES
    for d, entry in zip(DATES, index, strict=True):
        doc = json.loads((hist / f"{d}.json").read_text())
        assert entry["totals"] == doc["totals"]
    timeseries = json.loads((out / "timeseries.json").read_text())
    assert timeseries == index

    manifest = json.loads((out / "manifest.json").read_text())
    assert [r["data_date"] for r in manifest["runs"]] == DATES
    for entry in manifest["runs"]:
        d = entry["data_date"]
        assert entry["code_git_sha"] == FAKE_SHA
        assert entry["methodology_version"] == METHODOLOGY_VERSION
        assert entry["tool_versions"] == {"python": platform.python_version()}
        assert list(entry["inputs"].keys()) == sorted(
            old_run_by_date[d]["inputs"].keys()
        )
        assert set(entry["inputs"]) == set(old_run_by_date[d]["inputs"])
        assert entry["output_sha256"] == sha256_file(hist / f"{d}.json")

    newest = DATES[-1]
    newest_doc = json.loads((hist / f"{newest}.json").read_text())
    assert (out / "latest.json").read_text() == (
        hist / f"{newest}.json"
    ).read_text()
    sens = json.loads((out / "sensitivity.json").read_text())
    assert sens["data_date"] == newest
    esg = json.loads((out / "esg_export.json").read_text())
    assert esg["data_date"] == newest
    assert esg["methodology_version"] == METHODOLOGY_VERSION
    val = json.loads((out / "validation.json").read_text())
    assert val["data_date"] == newest
    assert val["methodology_version"] == METHODOLOGY_VERSION
    assert newest_doc["models"]


def test_regenerate_missing_snapshot_fails_before_writes(tmp_path, monkeypatch):
    tree = _setup_tree(tmp_path, monkeypatch)
    hist, snaps, out = tree["hist"], tree["snaps"], tree["out"]
    shutil.rmtree(snaps / DATES[1])

    before_hist = {d: (hist / f"{d}.json").read_bytes() for d in DATES}
    before_resolved = {
        d: (snaps / DATES[0] / "resolved.json").read_bytes()
        for d in [DATES[0]]
    }
    before_manifest = (out / "manifest.json").read_bytes()

    rc = regenerate.main(["--workers", "2"])
    assert rc == 1
    for d in DATES:
        assert (hist / f"{d}.json").read_bytes() == before_hist[d]
    assert (snaps / DATES[0] / "resolved.json").read_bytes() == before_resolved[DATES[0]]
    assert (out / "manifest.json").read_bytes() == before_manifest
    assert not (hist / "index.json").exists()
    assert not (out / "latest.json").exists()


def test_regenerate_worker_failure_leaves_tree_untouched(tmp_path, monkeypatch):
    tree = _setup_tree(tmp_path, monkeypatch)
    hist, snaps, out = tree["hist"], tree["snaps"], tree["out"]
    (snaps / DATES[1] / "openrouter.json").write_text("{not valid json", encoding="utf-8")

    before_hist = {d: (hist / f"{d}.json").read_bytes() for d in DATES}
    before_manifest = (out / "manifest.json").read_bytes()
    before_resolved = {
        d: (snaps / d / "resolved.json").read_bytes() for d in DATES
    }

    rc = regenerate.main(["--workers", "2"])
    assert rc == 1
    for d in DATES:
        assert (hist / f"{d}.json").read_bytes() == before_hist[d]
        assert (snaps / d / "resolved.json").read_bytes() == before_resolved[d]
    assert (out / "manifest.json").read_bytes() == before_manifest
    assert not (hist / "index.json").exists()
    assert not (out / "latest.json").exists()


def test_regenerate_rejects_manifest_input_checksum_before_writing(tmp_path, monkeypatch):
    tree = _setup_tree(tmp_path, monkeypatch)
    hist, snaps, out = tree["hist"], tree["snaps"], tree["out"]
    path = snaps / DATES[0] / "openrouter.json"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    before_hist = {d: (hist / f"{d}.json").read_bytes() for d in DATES}
    before_manifest = (out / "manifest.json").read_bytes()

    assert regenerate.main(["--workers", "2"]) == 1
    for d in DATES:
        assert (hist / f"{d}.json").read_bytes() == before_hist[d]
    assert (out / "manifest.json").read_bytes() == before_manifest


def test_regenerate_refuses_dirty_tracked_inputs(tmp_path, monkeypatch):
    tree = _setup_tree(tmp_path, monkeypatch)
    hist, snaps, out = tree["hist"], tree["snaps"], tree["out"]
    monkeypatch.setattr(
        regenerate, "dirty_tracked_paths", lambda: [" M pipeline/energy.py"]
    )
    before_hist = {d: (hist / f"{d}.json").read_bytes() for d in DATES}
    before_resolved = {
        d: (snaps / d / "resolved.json").read_bytes() for d in DATES
    }
    rc = regenerate.main(["--workers", "2"])
    assert rc == 1
    for d in DATES:
        assert (hist / f"{d}.json").read_bytes() == before_hist[d]
        assert (snaps / d / "resolved.json").read_bytes() == before_resolved[d]
    assert not (out / "latest.json").exists()


def test_dirty_tracked_paths_parses_git_status(monkeypatch):
    class Result:
        returncode = 0
        stdout = " M pipeline/energy.py\n M data/energy/intensity.yaml\n"
        stderr = ""

    captured: dict = {}

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return Result()

    monkeypatch.setattr(regenerate.subprocess, "run", fake_run)
    lines = regenerate.dirty_tracked_paths()
    assert lines == [" M pipeline/energy.py", " M data/energy/intensity.yaml"]
    assert "--untracked-files=no" in captured["cmd"]
    for path in regenerate.TRACKED_INPUT_PATHS:
        assert path in captured["cmd"]


def test_dirty_tracked_paths_excludes_generated_output_and_rewritten_resolved(monkeypatch):
    class Result:
        returncode = 0
        stdout = (
            " M data/output/latest.json\n"
            " M data/raw/snapshots/2026-12-22/resolved.json\n"
            " M data/grid/annual_factors.yaml\n"
        )
        stderr = ""

    monkeypatch.setattr(regenerate.subprocess, "run", lambda *args, **kwargs: Result())
    assert regenerate.dirty_tracked_paths() == [" M data/grid/annual_factors.yaml"]
