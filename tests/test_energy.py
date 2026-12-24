"""Tests for pipeline.energy (wh lookup + kWh conversion).

New energy basis (0.11.0):
- exact ML.ENERGY-derived model row returns energy_source "ml_energy", no flags
- unknown slug / null params_b -> T-LARGE plus UNKNOWN_SIZE_ASSUMED_LARGE
- class bands keyed on crosswalk total params_b with (min, max] boundaries
- exact row wins even with :free suffix or absent crosswalk
- missing intensity table / missing rows raise instead of silent defaults
- energy_kwh performs /1000 guard, prefill, and regime multiplier (no idle term)
- real evidence/intensity values: expected Wh bands and overhead excludes PUE
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

# Make local pipeline package importable when running pytest from repo root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.energy import _choose_fallback_band, energy_kwh, wh_per_output_token
from pipeline.ranges import Range

CROSSWALK_MINI = [
    {
        "openrouter_slug": "minimax/minimax-m2.5",
        "display_name": "MiniMax M2.5",
        "origin": "CN",
        "open_or_closed": "open",
        "assumed_region": "cn-north",
    },
    {
        "openrouter_slug": "openai/gpt-4o",
        "display_name": "GPT-4o",
        "origin": "US",
        "open_or_closed": "closed",
        "assumed_provider": "openai",
        "assumed_region": "us-east",
        "params_b": None,
    },
    {
        "openrouter_slug": "test/small-20b",
        "params_b": 20,
        "assumed_region": "us-east",
    },
    {
        "openrouter_slug": "test/mid-100b",
        "params_b": 100,
        "assumed_region": "us-east",
    },
]

INTENSITY_MINI = {
    "models": [
        {
            "openrouter_slug": "minimax/minimax-m2.5",
            "energy_source": "ml_energy",
            "wh_per_output_token": {"low": 0.0008, "mid": 0.0015, "high": 0.003},
            "source_id": "E-MLENERGY-MEASURED",
        }
    ],
    "parameter_class_fallback": [
        {
            "min_total_params_b": 0,
            "max_total_params_b": 40,
            "wh_per_output_token": {"low": 1.0, "mid": 2.0, "high": 3.0},
            "source_id": "E-CLASS-T-SMALL",
        },
        {
            "min_total_params_b": 40,
            "max_total_params_b": 200,
            "wh_per_output_token": {"low": 4.0, "mid": 5.0, "high": 6.0},
            "source_id": "E-CLASS-T-MID",
        },
        {
            "min_total_params_b": 200,
            "max_total_params_b": None,
            "wh_per_output_token": {"low": 7.0, "mid": 8.0, "high": 9.0},
            "source_id": "E-CLASS-T-LARGE",
        },
    ],
}


def test_known_model_exact_lookup_and_no_flag():
    wh, src, flags, sid = wh_per_output_token(
        "minimax/minimax-m2.5", CROSSWALK_MINI, INTENSITY_MINI
    )
    assert isinstance(wh, Range)
    assert wh.low == 0.0008 and wh.mid == 0.0015 and wh.high == 0.003
    assert src == "ml_energy"
    assert sid == "E-MLENERGY-MEASURED"
    assert flags == []


def test_unknown_slug_gets_unknown_and_class_fallback():
    wh, src, flags, sid = wh_per_output_token("foo/unknown-xyz", CROSSWALK_MINI, INTENSITY_MINI)
    assert src == "parameter_class_fallback"
    assert "UNKNOWN_MODEL" in flags
    assert "FALLBACK_ENERGY_CLASS" in flags
    assert "UNKNOWN_SIZE_ASSUMED_LARGE" in flags
    assert wh.mid == 8.0
    assert sid == "E-CLASS-T-LARGE"


def test_null_params_b_is_unknown_size_assumed_large():
    wh, src, flags, sid = wh_per_output_token("openai/gpt-4o", CROSSWALK_MINI, INTENSITY_MINI)
    assert src == "parameter_class_fallback"
    assert "FALLBACK_ENERGY_CLASS" in flags
    assert "UNKNOWN_SIZE_ASSUMED_LARGE" in flags
    assert "UNKNOWN_MODEL" not in flags
    assert wh.mid == 8.0
    assert sid == "E-CLASS-T-LARGE"


def test_missing_intensity_row_falls_back():
    cw = [{"openrouter_slug": "bar/missing", "params_b": 20}]
    wh, src, flags, sid = wh_per_output_token("bar/missing", cw, INTENSITY_MINI)
    assert src == "parameter_class_fallback"
    assert "FALLBACK_ENERGY_CLASS" in flags
    assert "UNKNOWN_SIZE_ASSUMED_LARGE" not in flags
    assert wh.mid == 2.0
    assert sid == "E-CLASS-T-SMALL"


def test_missing_fallback_table_raises_no_hardcoded_defaults():
    with pytest.raises(ValueError):
        wh_per_output_token(
            "foo/unknown-xyz", CROSSWALK_MINI, {"models": [], "parameter_class_fallback": []}
        )
    with pytest.raises(ValueError):
        wh_per_output_token("foo/unknown-xyz", CROSSWALK_MINI, {"models": []})


@pytest.mark.parametrize(
    ("params_b", "expected_band", "expected_mid"),
    [
        (40, "E-CLASS-T-SMALL", 2.0),
        (40.1, "E-CLASS-T-MID", 5.0),
        (200, "E-CLASS-T-MID", 5.0),
        (200.1, "E-CLASS-T-LARGE", 8.0),
    ],
)
def test_class_boundaries_are_half_open(params_b, expected_band, expected_mid):
    cw = [{"openrouter_slug": "test/boundary", "params_b": params_b}]
    wh, src, flags, sid = wh_per_output_token("test/boundary", cw, INTENSITY_MINI)
    assert src == "parameter_class_fallback"
    assert sid == expected_band
    assert wh.mid == expected_mid
    assert "UNKNOWN_SIZE_ASSUMED_LARGE" not in flags


def test_choose_fallback_band_unknown_uses_largest_with_null_max():
    bands = INTENSITY_MINI["parameter_class_fallback"]
    assert _choose_fallback_band(bands, None)["source_id"] == "E-CLASS-T-LARGE"
    with pytest.raises(ValueError):
        _choose_fallback_band(bands, 0)
    with pytest.raises(ValueError):
        _choose_fallback_band([], None)


def test_exact_row_wins_with_free_suffix_and_absent_crosswalk():
    # :free suffix normalizes to the base slug, so the exact measured row wins.
    wh, src, flags, sid = wh_per_output_token(
        "minimax/minimax-m2.5:free", CROSSWALK_MINI, INTENSITY_MINI
    )
    assert src == "ml_energy"
    assert sid == "E-MLENERGY-MEASURED"
    assert flags == []
    assert wh.mid == 0.0015

    # Even with no crosswalk entry at all, an exact intensity row wins over fallback.
    wh2, src2, flags2, sid2 = wh_per_output_token(
        "minimax/minimax-m2.5", [], INTENSITY_MINI
    )
    assert src2 == "ml_energy"
    assert sid2 == "E-MLENERGY-MEASURED"
    assert "FALLBACK_ENERGY_CLASS" not in flags2
    assert "UNKNOWN_SIZE_ASSUMED_LARGE" not in flags2


def test_exact_row_wins_even_if_crosswalk_carries_old_tag():
    cw = [{
        "openrouter_slug": "minimax/minimax-m2.5",
        "params_b": 230,
        "energy_source": "parameter_class_fallback",
    }]
    wh, src, flags, sid = wh_per_output_token("minimax/minimax-m2.5", cw, INTENSITY_MINI)
    assert src == "ml_energy"
    assert sid == "E-MLENERGY-MEASURED"
    assert flags == []
    assert wh.mid == 0.0015


def test_energy_kwh_conversion_guard():
    # 1000 output tokens * 2.0 Wh/token = 2000 Wh = 2.0 kWh
    wh = Range(1.0, 2.0, 4.0)
    kwh = energy_kwh(wh, 1000)
    assert kwh.low == 1.0 and kwh.mid == 2.0 and kwh.high == 4.0
    assert energy_kwh(Range(0.0015, 0.0015, 0.0015), 1_000_000_000).mid == 1500.0


def test_kwh_and_range_invariants():
    k = energy_kwh(Range(0.0005, 0.0012, 0.0025), 910_000_000_000)
    assert k.low <= k.mid <= k.high
    z = energy_kwh(Range(0.1, 0.2, 0.3), 0)
    assert z.low == 0 and z.mid == 0 and z.high == 0


def test_prefill_input_term_adds_decode_plus_prefill():
    wh = Range(1.0, 2.0, 4.0)
    alpha = Range(0.1, 0.2, 0.3)
    kwh = energy_kwh(wh, 1000, input_tokens=4000, prefill_alpha=alpha)
    assert kwh.mid == pytest.approx(3.6)
    assert kwh.low == pytest.approx(1.4)
    assert kwh.high == pytest.approx(8.8)
    assert kwh.low <= kwh.mid <= kwh.high


def test_prefill_absent_reduces_to_output_only():
    wh = Range(1.0, 2.0, 4.0)
    assert energy_kwh(wh, 1000).to_dict() == energy_kwh(wh, 1000, 0, None).to_dict()


def test_every_intensity_model_entry_has_resolvable_source_id():
    intensity_path = Path(__file__).resolve().parents[1] / "data" / "energy" / "intensity.yaml"
    sources_path = Path(__file__).resolve().parents[1] / "data" / "provenance" / "sources.yaml"
    intensity = yaml.safe_load(intensity_path.read_text(encoding="utf-8"))
    sources = yaml.safe_load(sources_path.read_text(encoding="utf-8"))
    source_ids = {s["id"] for s in sources}

    models = intensity.get("models", [])
    assert {m["openrouter_slug"] for m in models} == {
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "qwen/qwen3-235b-a22b-07-25",
        "qwen/qwen3-coder-480b-a35b-07-25",
        "google/gemma-3-27b-it",
        "meta-llama/llama-3.1-8b-instruct",
    }
    for m in models:
        assert m["energy_source"] == "ml_energy"
        sid = m.get("source_id")
        assert sid == "E-MLENERGY-MEASURED"
        assert sid in source_ids
        assert "idle_kwh_per_day" not in m

    bands = intensity.get("parameter_class_fallback", [])
    assert [b["source_id"] for b in bands] == [
        "E-CLASS-T-SMALL",
        "E-CLASS-T-MID",
        "E-CLASS-T-LARGE",
    ]
    for band in bands:
        sid = band.get("source_id")
        assert sid is not None and sid in source_ids


def test_real_intensity_expected_class_wh_values():
    intensity = yaml.safe_load(
        (Path(__file__).resolve().parents[1] / "data/energy/intensity.yaml").read_text()
    )
    by_id = {b["source_id"]: b["wh_per_output_token"] for b in intensity["parameter_class_fallback"]}
    expected = {
        "E-CLASS-T-SMALL": (1.25998e-05, 5.70666e-05, 7.53264e-04),
        "E-CLASS-T-MID": (1.74005e-05, 1.83732e-04, 2.30186e-03),
        "E-CLASS-T-LARGE": (9.53354e-05, 5.71429e-04, 1.49869e-02),
    }
    for sid, (lo, mid, hi) in expected.items():
        band = by_id[sid]
        assert band["low"] == pytest.approx(lo, rel=1e-5)
        assert band["mid"] == pytest.approx(mid, rel=1e-5)
        assert band["high"] == pytest.approx(hi, rel=1e-5)


def test_overhead_factor_excludes_pue():
    from pipeline.energy_evidence import _overhead_factors, build_intensity_table, load_evidence

    evidence = load_evidence()
    factors = _overhead_factors(evidence["overhead"])
    assert factors["low"] == pytest.approx((0.14 + 0.06) / 0.14)
    assert factors["mid"] == pytest.approx((0.14 + 0.06 + 0.02) / 0.14)
    assert factors["high"] == pytest.approx((0.14 + 0.06 + 0.02) / 0.14)
    assert evidence["overhead"]["pue_not_included"] == pytest.approx(0.02)
    table = build_intensity_table(evidence)
    # PUE is not baked into the generated Wh rows: SMALL low matches 0.0317516/3600*factor
    small = table["parameter_class_fallback"][0]["wh_per_output_token"]
    assert small["low"] == pytest.approx(0.0317516 / 3600.0 * factors["low"])


def test_energy_measured_fraction_matches_token_share_of_measured():
    from pipeline.precision import precision_fractions

    estimates = [
        {"total_tokens": 1000, "energy_source": "ml_energy"},
        {"total_tokens": 2000, "energy_source": "parameter_class_fallback"},
        {"total_tokens": 1000, "energy_source": "ml_energy"},
        {"total_tokens": 1000, "energy_source": "parameter_class_fallback"},
    ]
    fracs = precision_fractions(estimates)
    assert abs(fracs["energy_measured_fraction"] - 0.4) < 1e-9
    assert abs(fracs["energy_class_fallback_fraction"] - 0.6) < 1e-9


def test_unmeasured_models_retain_fallback_flag():
    wh, src, flags, sid = wh_per_output_token("openai/gpt-4o", CROSSWALK_MINI, INTENSITY_MINI)
    assert src == "parameter_class_fallback"
    assert "FALLBACK_ENERGY_CLASS" in flags

    wh2, src2, flags2, _ = wh_per_output_token("vendor/new-hotness-20260601", CROSSWALK_MINI, INTENSITY_MINI)
    assert src2 == "parameter_class_fallback"
    assert "UNKNOWN_MODEL" in flags2
    assert "FALLBACK_ENERGY_CLASS" in flags2


def test_energy_kwh_regime_multiplier_p6():
    base_wh = Range(0.001, 0.002, 0.004)
    k0 = energy_kwh(base_wh, 1000, 0, None)
    assert k0.mid == 0.002
    regime = Range(1.35, 1.65, 2.10)
    k = energy_kwh(base_wh, 1000, 0, None, regime)
    assert k.low == pytest.approx(0.00135)
    assert k.mid == pytest.approx(0.0033)
    assert k.high == pytest.approx(0.0084)
    assert k.low <= k.mid <= k.high
    alpha = Range(0.1, 0.2, 0.3)
    kr = energy_kwh(base_wh, 1000, input_tokens=500, prefill_alpha=alpha, regime_multiplier=regime)
    k_base = energy_kwh(base_wh, 1000, 500, alpha)
    assert kr.mid == pytest.approx(k_base.mid * 1.65)
