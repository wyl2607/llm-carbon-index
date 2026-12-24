"""Tests for docs/evidence/energy-0.11.0/compare.py on synthetic old/new history."""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import pytest

COMPARE_PATH = (
    Path(__file__).resolve().parents[1] / "docs" / "evidence" / "energy-0.11.0" / "compare.py"
)
_spec = importlib.util.spec_from_file_location("energy_compare", COMPARE_PATH)
compare = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(compare)

DATES = ["2026-01-01", "2026-01-02", "2026-02-01"]


def _doc(
    date: str,
    *,
    co2: float,
    embodied: float,
    total: float,
    water: float,
    energy: float,
    tokens: int = 100,
    models_measured: int = 0,
    measured_fraction: float = 0.0,
) -> dict:
    def rng(mid: float) -> dict:
        return {"low": mid * 0.5, "mid": mid, "high": mid * 1.5}

    return {
        "data_date": date,
        "methodology_version": "test",
        "totals": {
            "total_tokens": tokens,
            "co2_kg": rng(co2),
            "co2_kg_embodied": rng(embodied),
            "co2_kg_total": rng(total),
            "water_liters": rng(water),
            "energy_kwh": rng(energy),
            "precision": {
                "models_measured": models_measured,
                "energy_measured_fraction": measured_fraction,
            },
        },
    }


def _fixture_docs():
    old = {
        DATES[0]: _doc(
            DATES[0], co2=1000, embodied=200, total=1200, water=5000, energy=3000,
            models_measured=0, measured_fraction=0.0,
        ),
        DATES[1]: _doc(
            DATES[1], co2=1000, embodied=200, total=1200, water=5000, energy=3000,
            models_measured=1, measured_fraction=0.25,
        ),
        DATES[2]: _doc(
            DATES[2], co2=2000, embodied=400, total=2400, water=10000, energy=6000,
            models_measured=1, measured_fraction=0.5,
        ),
    }
    new = {
        DATES[0]: _doc(
            DATES[0], co2=500, embodied=100, total=600, water=2500, energy=1500,
            models_measured=0, measured_fraction=0.0,
        ),
        DATES[1]: _doc(
            DATES[1], co2=500, embodied=100, total=600, water=2500, energy=1500,
            models_measured=2, measured_fraction=0.4,
        ),
        DATES[2]: _doc(
            DATES[2], co2=1300, embodied=260, total=1560, water=6500, energy=3900,
            models_measured=2, measured_fraction=0.3,
        ),
    }
    return old, new


def _write_new(new_dir: Path, new: dict) -> None:
    new_dir.mkdir(parents=True, exist_ok=True)
    for d, doc in new.items():
        (new_dir / f"{d}.json").write_text(
            json.dumps(doc, indent=2) + "\n", encoding="utf-8"
        )


def _fake_git_show(old: dict):
    def git_show(ref: str, rel_path: str, repo_root: Path) -> str:
        if rel_path.endswith("history/index.json"):
            return json.dumps(
                [
                    {"data_date": d, "totals": old[d]["totals"]}
                    for d in sorted(old)
                ]
            )
        date = Path(rel_path).stem
        return json.dumps(old[date])

    return git_show


def test_comparison_outputs_csv_and_md(tmp_path):
    old, new = _fixture_docs()
    new_dir = tmp_path / "new_history"
    out_dir = tmp_path / "out"
    _write_new(new_dir, new)

    csv_path, md_path = compare.run_comparison(
        "cb90e5c",
        repo_root=tmp_path,
        new_history_dir=new_dir,
        out_dir=out_dir,
        git_show=_fake_git_show(old),
    )
    assert csv_path == out_dir / "comparison.csv"
    assert md_path == out_dir / "comparison.md"

    with open(csv_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    assert len(rows) == 3
    assert rows[0]["date"] == DATES[0]
    assert rows[0]["operational_co2_t_old_mid"] == "1.0"
    assert rows[0]["operational_co2_t_new_mid"] == "0.5"
    assert rows[0]["operational_co2_t_ratio_mid"] == "0.5000"
    assert rows[0]["embodied_co2_t_old_low"] == "0.1"
    assert rows[0]["lifecycle_co2_t_old_mid"] == "1.2"
    assert rows[0]["water_liters_old_mid"] == "5000.0"
    assert rows[0]["energy_kwh_new_mid"] == "1500.0"
    assert rows[0]["total_tokens_old"] == "100"
    assert rows[0]["total_tokens_new"] == "100"
    assert rows[0]["model_specific_estimate_fraction_old"] == "0.000000"
    assert rows[0]["benchmark_measured_fraction_new"] == "0.000000"
    # new operational mid (500 kg) + old embodied mid (200 kg) = 700 kg = 0.7 t
    assert rows[0]["lifecycle_mid_embodied_held_old"] == "0.7"
    assert rows[2]["operational_co2_t_ratio_mid"] == "0.6500"
    assert rows[2]["lifecycle_mid_embodied_held_old"] == "1.7"
    assert rows[1]["benchmark_measured_fraction_new"] == "0.400000"

    md = md_path.read_text(encoding="utf-8")
    for heading in (
        "## Operational CO2 (`co2_kg`)",
        "## Embodied CO2 (`co2_kg_embodied`)",
        "## Lifecycle total CO2 (`co2_kg_total`)",
        "## Water (`water_liters`)",
        "## Energy (`energy_kwh`)",
        "## Ratio cliffs",
        "## Historical model-specific estimates vs benchmark measurements",
        "## What is not necessarily reasonable",
        "## How to rerun",
    ):
        assert heading in md
    assert "| 2026-01 | 0.5000 |" in md
    assert "| 2026-02 | 0.6500 |" in md
    assert "Min ratio: 0.5000 on 2026-01-01" in md
    assert "Max ratio: 0.6500 on 2026-02-01" in md
    assert "| Operational CO2 | 2026-02-01 | 2026-01-02 |" in md
    assert "old 2/3, new 2/3" in md
    assert "new benchmark-measured share 0.400000 (40.00%) on 2026-01-02" in md
    assert "Embodied CO2 is a fixed ratio of operational CO2" in md
    assert "Water scales with energy at an unchanged litres/kWh" in md
    assert "Operational CO2: new high exceeds old high on" in md
    assert "Low-endpoint ratio (new/old), min/median/max" in md
    assert "Sum of daily mids: old" in md
    assert "python -m pipeline.regenerate" in md
    assert "python docs/evidence/energy-0.11.0/compare.py --old-ref cb90e5c" in md

    # Deterministic output.
    first_csv = csv_path.read_bytes()
    first_md = md_path.read_bytes()
    compare.run_comparison(
        "cb90e5c",
        repo_root=tmp_path,
        new_history_dir=new_dir,
        out_dir=out_dir,
        git_show=_fake_git_show(old),
    )
    assert csv_path.read_bytes() == first_csv
    assert md_path.read_bytes() == first_md


def test_total_tokens_mismatch_exits_1_without_writing(tmp_path, monkeypatch):
    old, new = _fixture_docs()
    new[DATES[1]]["totals"]["total_tokens"] = 101
    new_dir = tmp_path / "new_history"
    out_dir = tmp_path / "out"
    _write_new(new_dir, new)

    with pytest.raises(ValueError, match="total_tokens changed"):
        compare.run_comparison(
            "cb90e5c",
            repo_root=tmp_path,
            new_history_dir=new_dir,
            out_dir=out_dir,
            git_show=_fake_git_show(old),
        )
    assert not (out_dir / "comparison.csv").exists()
    assert not (out_dir / "comparison.md").exists()

    monkeypatch.setattr(compare, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(compare, "NEW_HISTORY_DIR", new_dir)
    monkeypatch.setattr(compare, "OUT_DIR", out_dir)
    monkeypatch.setattr(compare, "_git_show", _fake_git_show(old))
    assert compare.main(["--old-ref", "cb90e5c"]) == 1
    assert not (out_dir / "comparison.csv").exists()


def test_date_set_mismatch_raises(tmp_path):
    old, new = _fixture_docs()
    del new[DATES[2]]
    new_dir = tmp_path / "new_history"
    _write_new(new_dir, new)
    with pytest.raises(ValueError, match="date sets differ"):
        compare.run_comparison(
            "cb90e5c",
            repo_root=tmp_path,
            new_history_dir=new_dir,
            out_dir=tmp_path / "out",
            git_show=_fake_git_show(old),
        )


def test_model_changes_include_appearing_and_disappearing_models_in_tonnes():
    previous = {
        "models_old": {},
        "models_new": {
            "stays": {"co2_kg": {"mid": 1200}, "energy_source_id": "old-new"},
            "disappears": {"co2_kg": {"mid": 500}, "energy_source_id": "old-dis"},
        },
    }
    current = {
        "models_old": {},
        "models_new": {
            "stays": {"co2_kg": {"mid": 1000}, "energy_source_id": "new-new"},
            "appears": {"co2_kg": {"mid": 800}, "energy_source_id": "new-app"},
        },
    }

    changes = compare._model_changes(previous, current)

    assert [(row["slug"], row["new_before"], row["new_after"]) for row in changes] == [
        ("appears", 0.0, 800.0),
        ("disappears", 500.0, 0.0),
        ("stays", 1200.0, 1000.0),
    ]


def test_model_changes_table_is_once_per_date_and_uses_tonnes(tmp_path):
    def band(mid):
        return {"low": mid / 2, "mid": mid, "high": mid * 1.5}

    rows = [
        {
            "date": "2026-01-01",
            "models_measured_old": 0,
            "models_measured_new": 0,
            "model_specific_estimate_fraction_old": 0.0,
            "benchmark_measured_fraction_new": 0.0,
            "models_old": {},
            "models_new": {"model": {"co2_kg": {"mid": 1500}}},
            "operational": {"ratio": 1.0, "old": band(100), "new": band(100)},
            "embodied": {"ratio": 1.0, "old": band(100), "new": band(100)},
            "lifecycle": {"ratio": 1.0, "old": band(100), "new": band(100)},
            "water": {"ratio": 1.0, "old": band(100), "new": band(100)},
            "energy": {"ratio": 1.0, "old": band(100), "new": band(100)},
        },
        {
            "date": "2026-01-02",
            "models_measured_old": 0,
            "models_measured_new": 0,
            "model_specific_estimate_fraction_old": 0.0,
            "benchmark_measured_fraction_new": 0.0,
            "models_old": {},
            "models_new": {},
            "operational": {"ratio": 0.5, "old": band(100), "new": band(50)},
            "embodied": {"ratio": 0.5, "old": band(100), "new": band(50)},
            "lifecycle": {"ratio": 0.5, "old": band(100), "new": band(50)},
            "water": {"ratio": 0.5, "old": band(100), "new": band(50)},
            "energy": {"ratio": 0.5, "old": band(100), "new": band(50)},
        },
    ]
    path = tmp_path / "comparison.md"

    compare._write_md(path, "ref", rows)

    md = path.read_text(encoding="utf-8")
    assert md.count("Models with largest new operational-mid changes on 2026-01-02:") == 1
    assert "| model | 0.0 | 0.0 | 1.5 | 0.0 |" in md
    assert "New mid before (t CO2)" in md
