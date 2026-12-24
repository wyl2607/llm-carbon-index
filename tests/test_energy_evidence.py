"""Tests for pipeline.energy_evidence (raw -> family values + generated intensity)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import config
from pipeline.energy_evidence import (
    build_intensity_table,
    check_intensity,
    family_values_from_tasks,
    load_evidence,
)


def _cfg(
    *,
    model_id: str = "vendor/model-a",
    gpu: str = "H100",
    max_num_seqs: int = 8,
    median_itl_ms: float = 10.0,
    energy: float = 1.0,
) -> dict:
    return {
        "model_id": model_id,
        "gpu_model": gpu,
        "num_gpus": 1,
        "max_num_seqs": max_num_seqs,
        "median_itl_ms": median_itl_ms,
        "energy_per_token_joules": energy,
        "activated_params_billions": 10.0,
        "total_params_billions": 20.0,
        "weight_precision": "bfloat16",
    }


def _rules() -> dict:
    return {
        "itl_mid_ms": 50,
        "itl_low_ms": 100,
        "high_max_num_seqs": 8,
        "small_max_total_params_b": 40,
        "mid_max_total_params_b": 200,
    }


def test_family_values_from_tiny_synthetic_tasks():
    configs = [
        # GPU H100: mid candidate 2.0, low-only candidate 1.0 at 80ms, high 9.0
        _cfg(gpu="H100", median_itl_ms=10.0, max_num_seqs=8, energy=2.0),
        _cfg(gpu="H100", median_itl_ms=80.0, max_num_seqs=16, energy=1.0),
        _cfg(gpu="H100", median_itl_ms=80.0, max_num_seqs=8, energy=9.0),
        # GPU B200: mid candidates 3.0 and 4.0 -> min 3.0; low-only 0.5; high 5.0
        _cfg(gpu="B200", median_itl_ms=10.0, max_num_seqs=8, energy=3.0),
        _cfg(gpu="B200", median_itl_ms=20.0, max_num_seqs=16, energy=4.0),
        _cfg(gpu="B200", median_itl_ms=90.0, max_num_seqs=16, energy=0.5),
        _cfg(gpu="B200", median_itl_ms=20.0, max_num_seqs=4, energy=5.0),
    ]
    tasks = {"lm-arena-chat": configs}
    rows = family_values_from_tasks(tasks, _rules(), {"fam-a": ["vendor/model-a"]})
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == "fam-a"
    assert row["model_ids"] == ["vendor/model-a"]
    assert row["task"] == "lm-arena-chat"
    assert row["total_params_b"] == 20
    assert row["active_params_b"] == 10
    gpu = row["gpu_j_per_output_token"]
    assert gpu["low"] == pytest.approx(0.5)
    assert gpu["mid"] == pytest.approx((2.0 + 3.0) / 2.0)
    assert gpu["high"] == pytest.approx(9.0)


def test_family_values_raise_when_no_config_within_50ms():
    configs = [_cfg(median_itl_ms=60.0, energy=1.0)]
    with pytest.raises(ValueError, match="median_itl_ms <= 50"):
        family_values_from_tasks(
            {"lm-arena-chat": configs}, _rules(), {"fam-a": ["vendor/model-a"]}
        )


def test_family_values_raise_when_no_config_with_max_num_seqs_le_8():
    configs = [_cfg(median_itl_ms=10.0, max_num_seqs=16, energy=1.0)]
    with pytest.raises(ValueError, match="max_num_seqs <= 8"):
        family_values_from_tasks(
            {"lm-arena-chat": configs}, _rules(), {"fam-a": ["vendor/model-a"]}
        )


def test_family_values_raise_on_unknown_model_id():
    configs = [_cfg(model_id="vendor/unlisted")]
    with pytest.raises(ValueError, match="unknown model_id"):
        family_values_from_tasks(
            {"lm-arena-chat": configs}, _rules(), {"fam-a": ["vendor/model-a"]}
        )


def test_same_model_id_must_have_consistent_parameter_counts_across_tasks():
    first = _cfg()
    second = _cfg()
    second["total_params_billions"] = 21.0
    with pytest.raises(ValueError, match="inconsistent parameter counts"):
        family_values_from_tasks(
            {"lm-arena-chat": [first], "gpqa": [second]},
            _rules(),
            {"fam-a": ["vendor/model-a"]},
        )


def test_committed_intensity_equals_generated_table():
    evidence = load_evidence()
    generated = build_intensity_table(evidence)
    committed = yaml.safe_load(config.INTENSITY_PATH.read_text(encoding="utf-8"))
    assert committed == generated
    assert check_intensity() is True
