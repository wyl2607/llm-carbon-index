"""Unit tests for static-source age policy (no live network)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
import yaml

from pipeline import source_freshness
from pipeline.config import (
    CAPABILITY_PATH,
    ELECTRICITYMAPS_BASE_URL,
    PROVENANCE_SOURCES_PATH,
)
from pipeline.source_freshness import (
    check_capability_yaml_ages,
    check_registry_ages,
    find_frozen_snapshots,
    find_stale_static_sources,
)


def test_electricitymaps_base_url_is_v4():
    assert ELECTRICITYMAPS_BASE_URL == "https://api.electricitymaps.com/v4"


def test_registry_marks_aa_and_energy_stale_after_max_age():
    sources = [
        {
            "id": "Q-AAII-V41",
            "title": "Artificial Analysis Intelligence Index",
            "accessed": "2026-01-01",
        },
        {
            "id": "E-CLASS-T-SMALL",
            "title": "Total-parameter class band <=40B",
            "accessed": "2026-01-01",
        },
        {
            "id": "E-LEGACY-AES",
            "title": "AI Energy Score v2 example",
            "accessed": "2026-01-01",
        },
        {
            "id": "GRID-EM-LIVE",
            "title": "Electricity Maps API",
            "accessed": "2020-01-01",  # not in volatile policy by id
        },
    ]
    stale = check_registry_ages(sources, today=date(2026, 7, 29))
    ids = {s.source_id for s in stale}
    assert "Q-AAII-V41" in ids
    assert "E-CLASS-T-SMALL" in ids
    assert "E-LEGACY-AES" not in ids
    assert "GRID-EM-LIVE" not in ids


def test_registry_accepts_fresh_aa():
    sources = [
        {
            "id": "Q-AAII-V41",
            "title": "AA",
            "accessed": "2026-07-20",
        }
    ]
    assert check_registry_ages(sources, today=date(2026, 7, 29)) == []


def test_find_stale_static_sources_runs_on_repo(tmp_path, monkeypatch):
    # Smoke: function returns a list (may be empty or stale depending on calendar).
    result = find_stale_static_sources(today=date(2026, 7, 29))
    assert isinstance(result, list)


def _valid_entry() -> dict:
    return {
        "id": "Q-AAII-V41",
        "title": "Artificial Analysis Intelligence Index",
        "version": "v4.3.2",
        "accessed": "2026-10-24",
        "frozen": {
            "version": "v4.3.2",
            "since": "2026-12-23",
            "reason": "source moved to v5.1",
            "review_when": "re-transcribe when the review condition holds",
        },
    }


def _write_capability(path: Path, entry: dict) -> Path:
    path.write_text(yaml.safe_dump({"sources": [entry]}), encoding="utf-8")
    return path


@pytest.mark.parametrize("check_kind", ["registry", "capability"])
def test_valid_frozen_marker_exempts(check_kind, tmp_path):
    entry = _valid_entry()
    today = date(2027, 6, 1)
    if check_kind == "registry":
        assert check_registry_ages([entry], today=today) == []
    else:
        path = _write_capability(tmp_path / "capability.yaml", entry)
        assert check_capability_yaml_ages(path, today=today) == []


def _mutate_missing_field(entry: dict) -> None:
    entry["frozen"].pop("version")


INVALID_MARKERS = [
    pytest.param(_mutate_missing_field, id="missing-field"),
    pytest.param(lambda e: e["frozen"].__setitem__("reason", "   "), id="blank-field"),
    pytest.param(lambda e: e["frozen"].__setitem__("since", "2026-02-30"), id="bad-date"),
    pytest.param(lambda e: e["frozen"].__setitem__("since", "2027-06-02"), id="future-since"),
    pytest.param(
        lambda e: e["frozen"].__setitem__("since", "2026-10-23"),
        id="since-before-accessed",
    ),
    pytest.param(lambda e: e["frozen"].__setitem__("version", "v5.1"), id="version-mismatch"),
    pytest.param(lambda e: e.__setitem__("frozen", "v4.3.2"), id="marker-not-mapping"),
    pytest.param(lambda e: e.pop("accessed"), id="missing-accessed"),
]


@pytest.mark.parametrize("mutate", INVALID_MARKERS)
@pytest.mark.parametrize("check_kind", ["registry", "capability"])
def test_invalid_frozen_marker_still_alarms(mutate, check_kind, tmp_path):
    entry = _valid_entry()
    mutate(entry)
    today = date(2027, 6, 1)
    if check_kind == "registry":
        stale = check_registry_ages([entry], today=today)
    else:
        path = _write_capability(tmp_path / "capability.yaml", entry)
        stale = check_capability_yaml_ages(path, today=today)
    assert [s.source_id for s in stale] == ["Q-AAII-V41"]


def test_unmarked_source_and_energy_source_still_alarm():
    today = date(2027, 6, 1)
    aa = _valid_entry()
    aa.pop("frozen")
    energy = {
        "id": "E-MLENERGY-MEASURED",
        "title": "ML.ENERGY Leaderboard task configurations",
        "version": "commit 2bdd007",
        "accessed": "2026-09-22",
    }
    stale = check_registry_ages([aa, energy], today=today)
    assert {s.source_id for s in stale} == {"Q-AAII-V41", "E-MLENERGY-MEASURED"}


ENERGY_SOURCE_IDS = {
    "E-MLENERGY-MEASURED",
    "E-CLASS-T-SMALL",
    "E-CLASS-T-MID",
    "E-CLASS-T-LARGE",
}


def test_energy_source_ids_exist_in_registry_and_have_90_day_policy():
    registry = yaml.safe_load(PROVENANCE_SOURCES_PATH.read_text(encoding="utf-8"))
    assert isinstance(registry, list)
    registry_ids = {e.get("id") for e in registry if isinstance(e, dict)}
    for sid in sorted(ENERGY_SOURCE_IDS):
        assert sid in registry_ids, f"{sid} missing from data/provenance/sources.yaml"
        assert source_freshness.VOLATILE_SOURCE_MAX_AGE_DAYS.get(sid) == 90


def test_real_repo_files_freshness_and_markers():
    registry = yaml.safe_load(PROVENANCE_SOURCES_PATH.read_text(encoding="utf-8"))
    assert isinstance(registry, list)

    # Real repo files are clean on 2026-12-24.
    stale_clean = find_stale_static_sources(today=date(2026, 12, 24))
    assert stale_clean == []

    # All four energy source ids are stale on 2027-06-01; frozen AA stays exempt.
    stale = find_stale_static_sources(today=date(2027, 6, 1))
    stale_ids = {s.source_id for s in stale}
    assert stale_ids == ENERGY_SOURCE_IDS

    frozen_ids = [
        e["id"] for e in registry if isinstance(e, dict) and "frozen" in e
    ]
    assert frozen_ids == ["Q-AAII-V41"]

    cap_doc = yaml.safe_load(CAPABILITY_PATH.read_text(encoding="utf-8"))
    cap_sources = cap_doc["sources"]
    assert len(cap_sources) == 1
    assert cap_sources[0]["id"] == "Q-AAII-V41"
    reg_entry = next(e for e in registry if e.get("id") == "Q-AAII-V41")
    assert reg_entry["frozen"] == cap_sources[0]["frozen"]

    frozen = find_frozen_snapshots(today=date(2027, 6, 1))
    assert [f.source_id for f in frozen] == ["Q-AAII-V41", "Q-AAII-V41"]


def test_main_prints_frozen_section_when_stale(capsys, monkeypatch):
    today = date(2027, 6, 1)
    stale = find_stale_static_sources(today=today)
    frozen = find_frozen_snapshots(today=today)
    monkeypatch.setattr(source_freshness, "find_stale_static_sources", lambda: stale)
    monkeypatch.setattr(source_freshness, "find_frozen_snapshots", lambda: frozen)

    assert source_freshness.main() == 1
    out = capsys.readouterr().out

    assert "static source ages: STALE" in out
    assert "frozen snapshots (not age-checked):" in out
    assert "E-MLENERGY-MEASURED accessed=2026-12-24" in out
    assert "E-CLASS-T-SMALL accessed=2026-12-24" in out
    assert "Q-AAII-V41 version=v4.3.2 accessed=2026-10-24 since=2026-12-23" in out
    assert out.count("Q-AAII-V41") == 2


def test_main_prints_frozen_section_when_ok(capsys, monkeypatch):
    frozen = find_frozen_snapshots(today=date(2027, 6, 1))
    monkeypatch.setattr(source_freshness, "find_stale_static_sources", lambda: [])
    monkeypatch.setattr(source_freshness, "find_frozen_snapshots", lambda: frozen)

    assert source_freshness.main() == 0
    out = capsys.readouterr().out

    assert "static source ages: OK" in out
    assert "frozen snapshots (not age-checked):" in out
    assert "Q-AAII-V41 version=v4.3.2 accessed=2026-10-24 since=2026-12-23" in out
    assert out.count("Q-AAII-V41") == 2
