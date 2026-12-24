"""Phase 6K: one-at-a-time (OAT) sensitivity analysis over key assumptions.

Sweeps each assumption across its documented plausible band (one at a time,
all others at their nominal/mid value) and reports the resulting swing in
total CO₂ as a percentage of the baseline mid.  Identifies the dominant
uncertainty driver — the assumption whose sweep produces the largest co2 swing.

Pure functions, no I/O.  Callers (build_outputs) supply model estimates and
load the produced sensitivity.json.

Assumptions swept (per ASSUMPTIONS.md):
  - A2: input:output ratio (io_ratio)  — 80:20 baseline; range 70:30 to 90:10
  - A4: PUE band scalar               — mid 1.25; low 1.1 / high 1.56
  - grid: carbon_intensity_gco2_kwh   — ±20% on the weighted-average grid factor
  - energy_intensity: wh_per_output_token — low/high endpoints of each model's Range

Each driver's swing is expressed relative to the baseline total CO₂ mid:
  swing_pct_low  = (alt_co2_low_end  - baseline_mid) / baseline_mid * 100
  swing_pct_high = (alt_co2_high_end - baseline_mid) / baseline_mid * 100
"""

from __future__ import annotations

from pipeline.carbon import co2_kg as compute_co2_kg
from pipeline.energy import energy_kwh
from pipeline.ranges import Range
from pipeline.tokens import input_tokens, output_tokens

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _parse_io_ratio(ratio_str: str) -> float:
    """Parse 'I:O' string (e.g. '70:30') to output fraction."""
    left, right = ratio_str.split(":")
    i, o = float(left), float(right)
    return o / (i + o)


def _total_co2_baseline(models: list[dict]) -> float:
    """Recompute total CO₂ mid at baseline assumptions (output_frac=0.20 default).

    Uses _sum_co2 with no overrides so the baseline is derived identically to
    the alt sweeps — no dependence on the pre-computed co2_kg field in the model dict.
    """
    return _sum_co2(models)


def _model_co2_under(
    m: dict,
    output_frac: float | None = None,
    pue_scalar: float | None = None,
    gco2_scalar: float | None = None,
    wh_endpoint: str | None = None,  # "low" | "high" | None
) -> float:
    """Re-derive one model's operational co2_kg.mid under altered assumptions.

    Only the swept assumption is changed; everything else stays at its nominal
    (mid) value.  Returns the mid-point CO₂ so we can sum across models for
    a total.

    wh_endpoint: when not None, use the model's wh_per_output_token low or high
    endpoint (instead of mid) to measure the energy-intensity sensitivity.
    """
    total_tok = int(m.get("total_tokens", 0))
    if total_tok <= 0:
        return 0.0

    # --- output / input token split -----------------------------------------
    if output_frac is not None:
        out_tok = output_tokens(total_tok, output_frac)
    else:
        out_tok = int(m.get("est_output_tokens", 0))
    in_tok = input_tokens(total_tok, out_tok)

    # --- energy intensity ---------------------------------------------------
    wh_d = m.get("wh_per_output_token")
    if not isinstance(wh_d, dict):
        raise ValueError(f"model {m.get('slug')!r} missing wh_per_output_token")
    wh_key = wh_endpoint or "mid"
    if wh_key not in wh_d:
        raise ValueError(
            f"model {m.get('slug')!r} missing wh_per_output_token.{wh_key}"
        )
    wh_v = float(wh_d[wh_key])
    wh = Range(wh_v, wh_v, wh_v)   # scalar wrapped as degenerate Range

    # prefill alpha kept at documented mid (0.2) for all non-energy sweeps
    prefill_alpha = Range(0.2, 0.2, 0.2)
    kwh = energy_kwh(wh, out_tok, in_tok, prefill_alpha)

    # --- PUE ----------------------------------------------------------------
    pue_v = float(pue_scalar) if pue_scalar is not None else float(m.get("pue", 1.25))
    pue = Range(pue_v, pue_v, pue_v)

    # --- grid intensity -----------------------------------------------------
    gco2 = float(m.get("carbon_intensity_gco2_kwh", 400.0))
    if gco2_scalar is not None:
        gco2 *= float(gco2_scalar)

    co2 = compute_co2_kg(kwh, gco2, pue)
    return co2.mid


def _sum_co2(models: list[dict], **kwargs: object) -> float:
    """Sum _model_co2_under across all non-other modeled rows."""
    return sum(
        _model_co2_under(m, **kwargs)  # type: ignore[arg-type]
        for m in models
        if not m.get("is_other")
    )



# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def oat_sensitivity(models: list[dict]) -> dict:
    """One-at-a-time sensitivity sweep over the four key assumptions.

    models: list of ModelEstimate-like dicts (from build_output / latest.json
            "models" array).  Must supply at minimum:
              slug, total_tokens, est_output_tokens, wh_per_output_token (Range dict),
              co2_kg (Range dict), carbon_intensity_gco2_kwh, pue.

    Returns a dict matching DATA_SCHEMAS.md §8:
    {
      "drivers": [
        {"assumption": "...", "band": [low_label, high_label],
         "total_co2_swing_pct": {"low": -N, "high": +M}, "rank": 1}
        ...
      ],
      "dominant": "<assumption name>"
    }

    Drivers are ranked by the *maximum absolute swing* (max of |low_pct|, |high_pct|),
    so the dominant driver is the one whose sweep moves total CO₂ the furthest from
    the baseline mid.
    """
    modeled = [m for m in models if not m.get("is_other")]
    if not modeled:
        return {"drivers": [], "dominant": ""}

    baseline_mid = _total_co2_baseline(modeled)
    if baseline_mid == 0.0:
        return {"drivers": [], "dominant": ""}

    def _swing_pct(alt: float) -> float:
        return (alt - baseline_mid) / baseline_mid * 100.0

    drivers: list[dict] = []

    # --- A2: input:output ratio -----------------------------------------------
    # Baseline 80:20 (output_frac=0.20). Band: 70:30 (more output tokens) to
    # 90:10 (fewer output tokens). More output → more energy → higher CO₂.
    co2_70_30 = _sum_co2(modeled, output_frac=0.30)
    co2_90_10 = _sum_co2(modeled, output_frac=0.10)
    low_pct_io = _swing_pct(min(co2_70_30, co2_90_10))
    high_pct_io = _swing_pct(max(co2_70_30, co2_90_10))
    drivers.append({
        "assumption": "input_output_ratio",
        "band": ["70:30", "90:10"],
        "total_co2_swing_pct": {"low": round(low_pct_io, 1), "high": round(high_pct_io, 1)},
    })

    # --- A4: PUE --------------------------------------------------------------
    # Baseline mid 1.25. Band: low 1.1 / high 1.56.
    co2_pue_low = _sum_co2(modeled, pue_scalar=1.1)
    co2_pue_high = _sum_co2(modeled, pue_scalar=1.56)
    low_pct_pue = _swing_pct(co2_pue_low)
    high_pct_pue = _swing_pct(co2_pue_high)
    drivers.append({
        "assumption": "pue",
        "band": ["1.1", "1.56"],
        "total_co2_swing_pct": {"low": round(low_pct_pue, 1), "high": round(high_pct_pue, 1)},
    })

    # --- Grid carbon intensity ------------------------------------------------
    # Sweep ±20% on each model's grid factor (a realistic data-center
    # location uncertainty; also covers Electricity Maps live vs annual-factor gap).
    co2_grid_low = _sum_co2(modeled, gco2_scalar=0.80)
    co2_grid_high = _sum_co2(modeled, gco2_scalar=1.20)
    low_pct_grid = _swing_pct(co2_grid_low)
    high_pct_grid = _swing_pct(co2_grid_high)
    drivers.append({
        "assumption": "grid_carbon_intensity",
        "band": ["-20% of weighted avg", "+20% of weighted avg"],
        "total_co2_swing_pct": {"low": round(low_pct_grid, 1), "high": round(high_pct_grid, 1)},
    })

    # --- Energy intensity (wh_per_output_token) --------------------------------
    # Use each model's own low/high endpoint (the documented fallback/measured band),
    # keeping all else at mid. This captures the dominant Range source for all-fallback data.
    co2_wh_low = _sum_co2(modeled, wh_endpoint="low")
    co2_wh_high = _sum_co2(modeled, wh_endpoint="high")
    low_pct_wh = _swing_pct(co2_wh_low)
    high_pct_wh = _swing_pct(co2_wh_high)
    drivers.append({
        "assumption": "energy_intensity",
        "band": ["wh_per_output_token.low", "wh_per_output_token.high"],
        "total_co2_swing_pct": {"low": round(low_pct_wh, 1), "high": round(high_pct_wh, 1)},
    })

    # --- Rank by max absolute swing ------------------------------------------
    def _max_abs(d: dict) -> float:
        s = d["total_co2_swing_pct"]
        return max(abs(s["low"]), abs(s["high"]))

    drivers.sort(key=_max_abs, reverse=True)
    for i, d in enumerate(drivers):
        d["rank"] = i + 1

    dominant = drivers[0]["assumption"] if drivers else ""

    return {"drivers": drivers, "dominant": dominant}


def default_choice_sensitivity(models: list[dict], intensity_table: dict) -> list[dict]:
    """Show what the headline CO2 mid would be if ONLY one methodology default changed.

    Two defaults carry most of the headline:
      - energy_unknown_size: rows flagged UNKNOWN_SIZE_ASSUMED_LARGE conservatively
        priced with the E-CLASS-T-LARGE band vs the E-CLASS-T-SMALL / E-CLASS-T-MID
        alternatives from intensity_table; swap wh linearly.
      - unmapped_grid: rows flagged UNMAPPED_SLUG, using their own annual grid
        range low/high instead of the default carbon_intensity_gco2_kwh. CO2
        scales linearly with grid intensity.

    Returns one entry per default that at least one model uses, [] when baseline
    is 0. Pure function: no I/O.
    """
    baseline = sum(float(m.get("co2_kg", {}).get("mid", 0.0)) for m in models)
    if baseline == 0.0:
        return []

    def _entry(
        entry_id: str,
        source_id: str,
        unit: str,
        default_value: float,
        rows: list[dict],
        co2_of_row: list[float],
        alternatives: list[tuple[str, float, list[float]]],
    ) -> dict:
        # alternatives: (label, reported value, per-row replacement co2 mids)
        share = sum(co2_of_row) / baseline
        alts = []
        for label, value, alt_mids in alternatives:
            total = baseline + sum(a - o for a, o in zip(alt_mids, co2_of_row, strict=True))
            alts.append({
                "label": label,
                "value": value,
                "total_co2_kg_mid": round(total, 0),
                "swing_pct": round((total - baseline) / baseline * 100.0, 1),
            })
        return {
            "id": entry_id,
            "source_id": source_id,
            "unit": unit,
            "default_value": default_value,
            "models": len(rows),
            "co2_mid_share": round(share, 4),
            "alternatives": alts,
        }

    choices: list[dict] = []

    # --- energy_unknown_size --------------------------------------------------
    unknown_rows = [
        m for m in models
        if "UNKNOWN_SIZE_ASSUMED_LARGE" in (m.get("flags") or [])
    ]
    if unknown_rows:
        bands = intensity_table["parameter_class_fallback"]
        by_sid = {b["source_id"]: b for b in bands}
        default_sid = "E-CLASS-T-LARGE"
        default_wh = float(
            by_sid[default_sid]["wh_per_output_token"]["mid"]
        )
        unknown_mids = [float(m["co2_kg"]["mid"]) for m in unknown_rows]
        alternatives = []
        for sid in ("E-CLASS-T-SMALL", "E-CLASS-T-MID"):
            alt_wh = float(by_sid[sid]["wh_per_output_token"]["mid"])
            alt_mids = [mid * alt_wh / default_wh for mid in unknown_mids]
            alternatives.append((sid, alt_wh, alt_mids))
        choices.append(_entry(
            "energy_unknown_size",
            default_sid,
            "Wh/output token",
            default_wh,
            unknown_rows,
            unknown_mids,
            alternatives,
        ))

    # --- unmapped_grid --------------------------------------------------------
    unmapped_rows = [
        m for m in models if "UNMAPPED_SLUG" in (m.get("flags") or [])
    ]
    if unmapped_rows:
        first = unmapped_rows[0]
        default_g = float(first["carbon_intensity_gco2_kwh"])
        grange = first["carbon_intensity_gco2_kwh_range"]
        unmapped_mids = [float(m["co2_kg"]["mid"]) for m in unmapped_rows]

        def _scaled(endpoint: str) -> list[float]:
            out = []
            for m, mid in zip(unmapped_rows, unmapped_mids, strict=True):
                row_g = float(m["carbon_intensity_gco2_kwh"])
                row_alt = float(m["carbon_intensity_gco2_kwh_range"][endpoint])
                out.append(mid * row_alt / row_g)
            return out

        low_v = float(grange["low"])
        high_v = float(grange["high"])
        choices.append(_entry(
            "unmapped_grid",
            "C-GRID-UNMAPPED-ANNUAL",
            "gCO2/kWh",
            default_g,
            unmapped_rows,
            unmapped_mids,
            [
                ("lowest_region", low_v, _scaled("low")),
                ("highest_region", high_v, _scaled("high")),
            ],
        ))

    return choices
