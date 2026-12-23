"""Energy intensity lookup + kWh conversion.

Pure given the injected tables (crosswalk + intensity.yaml content).
No I/O here; callers (estimate) supply parsed data.
"""

from __future__ import annotations

from math import sqrt

from pipeline.ranges import Range
from pipeline.slugs import normalize_slug
from pipeline.types import EnergySource


def wh_per_output_token(
    slug: str, crosswalk: list[dict], intensity_table: dict
) -> tuple[Range, EnergySource, list[str], str]:
    """Return (wh_per_output_token Range, energy_source, flags, source_id).

    Lookup order (Phase 6j update):
    - First: exact normalized match in intensity "models" (model-specific project
      estimate rows informed by ai_energy_score/ecologits)
      take priority over cw "parameter_class_fallback" declaration. This wires model-specific
      project estimates so energy_measured_fraction (historical name) climbs for top-traffic
      models that have defensible data.
    - If no intensity model row: fall back to original cw declared_source logic
      (parameter_class_fallback or declared-but-missing-row -> FALLBACK + class band).
    - absent slug -> UNKNOWN_MODEL + parameter_class_fallback band

    P5 (MoE): when selecting parameter_class_fallback band, key on cw active_params_b
    (fall back only to params_b if active absent). This implements LLMCarbon insight that
    inference energy scales with *active* params for MoE models (e.g. 230B total / 10B active
    must land in small class). Unknowns / no-size still conservatively pick largest band.
    Model-specific rows (project estimates) always priority (Wave 1).

    Returned energy_source is always a valid EnergySource literal. source_id is the
    provenance key (Phase 6G). Fallback flags include FALLBACK_ENERGY_BAND_GAP when
    neighbouring sourced classes bracket a size without a model-specific row. Model-specific numbers
    live only in intensity.yaml.
    """
    flags: list[str] = []
    norm = normalize_slug(slug)

    # crosswalk lookup (for declared_source on fallback path, and UNKNOWN_MODEL detection)
    cw_entry: dict | None = None
    for e in crosswalk or []:
        if normalize_slug(e.get("openrouter_slug", "")) == norm:
            cw_entry = e
            break

    if cw_entry is None:
        flags.append("UNKNOWN_MODEL")

    declared_source = (cw_entry or {}).get("energy_source", "parameter_class_fallback")

    # Phase 6j: intensity model-specific rows (project estimates) have PRIORITY
    # (even if cw still declares fallback).
    # This allows top-traffic models to flip to ai_energy_score/ecologits by adding rows
    # here without editing crosswalk (other lanes).
    models = (intensity_table or {}).get("models", [])
    for m in models:
        if normalize_slug(m.get("openrouter_slug", "")) == norm:
            whd = m["wh_per_output_token"]
            src = m.get("energy_source") or declared_source
            if src == "parameter_class_fallback" or not src:
                # explicit model-specific row (project estimate) in intensity -> treat as estimated
                # (prefer ai for open; ecologits only for known closed)
                src = "ecologits" if "claude" in norm else "ai_energy_score"
            sid = m.get("source_id", "E-CLASS-LARGE")
            return (
                Range(whd["low"], whd["mid"], whd["high"]),
                src,
                flags,
                sid,
            )

    # no intensity model-specific row (project estimate) for slug ->
    # original declared / fallback logic
    use_fallback = (declared_source == "parameter_class_fallback") or (cw_entry is None)

    if use_fallback:
        if "FALLBACK_ENERGY_CLASS" not in flags:
            flags.append("FALLBACK_ENERGY_CLASS")
        bands = (intensity_table or {}).get("parameter_class_fallback", [])
        active_b: float | None = None
        if cw_entry:
            active_b = cw_entry.get("active_params_b")
            if active_b is None:
                active_b = cw_entry.get("params_b")
        band = _choose_fallback_band(bands, active_params_b=active_b)
        if band.get("source_id") == "E-CLASS-GAP":
            flags.append("FALLBACK_ENERGY_BAND_GAP")
        whd = band["wh_per_output_token"]
        return (
            Range(whd["low"], whd["mid"], whd["high"]),
            "parameter_class_fallback",
            flags,
            band.get("source_id", "E-CLASS-LARGE"),
        )

    # cw declared model-specific source but intensity has no project-estimate row -> graceful class
    # fallback (existing behavior)
    flags.append("FALLBACK_ENERGY_CLASS")
    bands = (intensity_table or {}).get("parameter_class_fallback", [])
    active_b: float | None = None
    if cw_entry:
        active_b = cw_entry.get("active_params_b")
        if active_b is None:
            active_b = cw_entry.get("params_b")
    band = _choose_fallback_band(bands, active_params_b=active_b)
    if band.get("source_id") == "E-CLASS-GAP":
        flags.append("FALLBACK_ENERGY_BAND_GAP")
    whd = band["wh_per_output_token"]
    return (
        Range(whd["low"], whd["mid"], whd["high"]),
        "parameter_class_fallback",
        flags,
        band.get("source_id", "E-CLASS-LARGE"),
    )


def idle_for_slug(
    slug: str, intensity_table: dict
) -> tuple[Range | None, float, str | None]:
    """Return (idle_kwh_per_day Range | None, idle_share_of_day, idle_source_id).

    Looks up the slug's model-specific intensity row (project estimate; same normalized match as
    wh_per_output_token). A row carries the optional always-on/idle term only
    when a defensible per-model figure exists (ASSUMPTIONS.md#E-IDLE), e.g.::

        idle_kwh_per_day: { low: 3000, mid: 8500, high: 18000 }
        idle_share_of_day: 0.2
        idle_source_id: "E-IDLE"

    When the row has no `idle_kwh_per_day`, returns (None, 0.0, None) so callers
    fall back to the pure dynamic energy path (no silent idle attribution). All
    idle numbers live in intensity.yaml; this function does no I/O.
    """
    norm = normalize_slug(slug)
    for m in (intensity_table or {}).get("models", []):
        if normalize_slug(m.get("openrouter_slug", "")) != norm:
            continue
        idle = m.get("idle_kwh_per_day")
        if not idle:
            return None, 0.0, None
        share = float(m.get("idle_share_of_day", 0.0))
        return (
            Range(idle["low"], idle["mid"], idle["high"]),
            share,
            m.get("idle_source_id"),
        )
    return None, 0.0, None


def _choose_fallback_band(bands: list[dict], active_params_b: float | None = None) -> dict:
    """Select band keyed on active params (P5 MoE).

    - If active_params_b supplied (>0): pick the tightest band with
      min_active_params_b < active <= max_active_params_b (min defaults to 0; total params
      ignored for MoE). 230B-total/10B-active lands in SMALL, 18B-active in the 15-30B gap
      band rather than the 30-100B LARGE class.
    - If no declared band covers a size between two bands: span the smaller
      band's low and larger band's high, with the geometric mean of their mids
      (ASSUMPTIONS.md#E-CLASS-GAP). Explicit gap rows keep their documented mid.
    - Else (unknown model, no cw size info): pick most conservative (largest max_active)
      band.

    If empty, synthesize a safe documented default (still flagged upstream).
    """
    if not bands:
        # ultimate safety net; numbers match the seeded large band intent
        return {
            "max_active_params_b": 100,
            "wh_per_output_token": {"low": 0.002, "mid": 0.005, "high": 0.012},
            "source": "parameter_class_fallback (ASSUMPTIONS.md#E-CLASS-LARGE)",
            "source_id": "E-CLASS-LARGE",
        }
    if active_params_b is not None and active_params_b > 0:
        candidates = [
            b for b in bands
            if (b.get("min_active_params_b") or 0)
            < active_params_b
            <= (b.get("max_active_params_b") or 0)
        ]
        if candidates:
            # tightest sufficient band (by max_active)
            return min(candidates, key=lambda b: (b.get("max_active_params_b") or 0))
        smaller = [b for b in bands if (b.get("max_active_params_b") or 0) < active_params_b]
        larger = [b for b in bands if (b.get("min_active_params_b") or 0) >= active_params_b]
        if smaller and larger:
            lower = max(smaller, key=lambda b: b.get("max_active_params_b") or 0)
            upper = min(larger, key=lambda b: b.get("min_active_params_b") or 0)
            low_wh = lower["wh_per_output_token"]
            high_wh = upper["wh_per_output_token"]
            # E-CLASS-GAP documents this endpoint envelope + geometric midpoint;
            # derive from adjacent sourced rows instead of inventing a new coefficient.
            return {
                "min_active_params_b": lower["max_active_params_b"],
                "max_active_params_b": upper["min_active_params_b"],
                "wh_per_output_token": {
                    "low": low_wh["low"],
                    "mid": sqrt(low_wh["mid"] * high_wh["mid"]),
                    "high": high_wh["high"],
                },
                "source": (
                    "ASSUMPTIONS.md#E-CLASS-GAP (bracketed by "
                    f"{lower.get('source_id')} and {upper.get('source_id')})"
                ),
                "source_id": "E-CLASS-GAP",
            }
        # model larger than any seeded band: fall back to largest (conservative)
    # unknown or no-size: conservative largest
    return max(bands, key=lambda b: b.get("max_active_params_b") or 0)


def energy_kwh(
    wh_per_token: Range,
    output_tokens: int,
    input_tokens: int = 0,
    prefill_alpha: Range | None = None,
    idle_kwh_per_day: Range | None = None,
    share_of_day: float = 0.0,
    regime_multiplier: Range | None = None,
) -> Range:
    """Total IT energy in kWh for the day's tokens.

    Decode (output) energy is the primary driver; the prefill (input) phase is
    cheaper per token but NOT zero (ASSUMPTIONS.md#E-PREFILL):

        wh = wh_per_output_token * output_tokens
           + (prefill_alpha * wh_per_output_token) * input_tokens
        energy_kwh = wh / 1000        # explicit Wh->kWh guard (ENG_STANDARDS §5)

    `prefill_alpha` is a Range (wh_per_input / wh_per_output). When it or
    input_tokens is absent, the result reduces to the legacy output-only model,
    so existing callers/tests are unaffected.

    Idle/always-on term (Phase 6j, OPTIONAL): added only when idle_kwh_per_day
    (a Range in kWh/day from intensity.yaml) and share_of_day > 0 are supplied.
        total = dynamic_kwh + (idle_kwh_per_day * share_of_day)
    Default (None/0) contributes exactly zero (no behavior change for callers
    that have not yet been updated to pass per-model idle). Only models with
    defensible idle data carry the field in intensity.yaml (E-IDLE).

    P6 regime multiplier (OPTIONAL): dynamic regime/batching/prompt-length factor
    from data/assumptions/regime_factors.yaml (R-* sourced). Multiplies the
    (decode+prefill) dynamic kWh only; idle is added afterwards and is not scaled.
    Makes prefill_alpha + fixed Wh/token into a user-tunable regime. When None or
    omitted, multiplies by 1.0 (no change to prior callers). Range * Range used.
    See ASSUMPTIONS.md#R-REGIME and regime_factors.yaml for short/med/long × low/high.
    """
    decode = wh_per_token * output_tokens
    if input_tokens and prefill_alpha is not None:
        wh_per_input = wh_per_token * prefill_alpha  # Range * Range, endpoint-wise
        prefill = wh_per_input * input_tokens
        total_wh = decode + prefill
    else:
        total_wh = decode
    kwh = total_wh / 1000.0
    if regime_multiplier is not None:
        kwh = kwh * regime_multiplier  # Range * Range for regime (P6)
    if idle_kwh_per_day is not None and share_of_day > 0:
        idle_contrib = idle_kwh_per_day * share_of_day  # Range * scalar -> Range
        kwh = kwh + idle_contrib  # Range + Range supported
    return kwh
