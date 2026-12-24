"""Phase 6F: estimation-tier honesty — aggregate per-model precision flags.

Pure functions over the published per-model records (DATA_SCHEMAS §1 `models[]`).
They add **no new sourced numbers**: they only report what the existing
`energy_source` / `grid_source` labels already imply, so they carry zero
fabrication risk (CLAUDE.md scope statement reinforced, not weakened).

`precision_fractions` is **token-weighted by `total_tokens`** — consistent with
`totals.modeled_traffic_fraction` — and computed over the modeled records only
(the caller passes the estimates list, which already excludes the OpenRouter
`other`/uncovered aggregate). Each axis sums to 1.0 (± float tolerance).

Published field names (`energy_measured_fraction`, `models_measured`) and the tier
value "measured" are historical names kept for compatibility: they mean a
model-specific project estimate, not a measurement.

L2 (live-grid honesty): grid_live_fraction (and grid_live_models) will be >0 only
for runs where carbon_intensity actually returned a live source ("electricity_maps_live"
or "eia_live"). In all committed history goldens and under the verify harness it is
0.0 because the reproducibility contract runs without live API keys (and verify is
offline-only via snapshot replay). The code paths exist and record sources correctly
when keys are supplied; the metric honestly reflects published data. See docs/methodology.md §11a.
"""
from __future__ import annotations

from collections.abc import Iterable

from pipeline.types import ModelEstimate

# energy_source values that mean a model-specific project estimate vs a parameter-class band.
# (DATA_SCHEMAS §1: energy_source ∈ ai_energy_score | ecologits | parameter_class_fallback)
_MEASURED_ENERGY_SOURCES = ("ai_energy_score", "ecologits")
# grid_source values (DATA_SCHEMAS §1)
_LIVE_GRID_SOURCES = ("electricity_maps_live", "eia_live")  # | annual_factor


def energy_tier(model: ModelEstimate) -> str:
    """Map a model's energy_source to its precision tier.

    Returns the historical published value "measured" for ai_energy_score / ecologits
    (meaning a model-specific project estimate, not a measurement), else "class_fallback".
    """
    if model.get("energy_source") in _MEASURED_ENERGY_SOURCES:
        return "measured"
    return "class_fallback"


def grid_tier(model: ModelEstimate) -> str:
    """Map a model's grid_source to its precision tier.

    Unmapped/assumed locations cannot count as live, even with a legacy live label.
    Otherwise returns "live" for electricity_maps_live or eia_live.
    """
    if {"UNMAPPED_SLUG", "ASSUMED_REGION"}.intersection(model.get("flags", [])):
        return "annual_fallback"
    return "live" if model.get("grid_source") in _LIVE_GRID_SOURCES else "annual_fallback"


def precision_fractions(models: Iterable[ModelEstimate]) -> dict:
    """Token-weighted precision fractions over the modeled records.

    Weighted by `total_tokens` (not model count) so the figure reflects how much
    of the *published traffic* rests on model-specific project estimates vs parameter-class
    bands. Each axis
    sums to 1.0. When there are no modeled tokens, the honest default is the
    all-fallback state (model-specific/live = 0.0).
    """
    total = 0
    energy_measured = 0
    grid_live = 0
    for m in models:
        tok = int(m.get("total_tokens", 0))
        total += tok
        if energy_tier(m) == "measured":
            energy_measured += tok
        if grid_tier(m) == "live":
            grid_live += tok

    if total <= 0:
        energy_measured_fraction = 0.0
        grid_live_fraction = 0.0
    else:
        energy_measured_fraction = energy_measured / total
        grid_live_fraction = grid_live / total

    return {
        "energy_measured_fraction": energy_measured_fraction,
        "energy_class_fallback_fraction": 1.0 - energy_measured_fraction,
        "grid_live_fraction": grid_live_fraction,
        "grid_annual_fallback_fraction": 1.0 - grid_live_fraction,
    }
