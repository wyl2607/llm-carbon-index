"""Energy intensity lookup + kWh conversion.

Pure given the injected tables (crosswalk + intensity.yaml content).
No I/O here; callers (estimate) supply parsed data.
"""

from __future__ import annotations

from pipeline.ranges import Range
from pipeline.slugs import normalize_slug
from pipeline.types import EnergySource


def _band_upper_key(band: dict) -> tuple[int, float]:
    upper = band.get("max_total_params_b")
    if upper is None:
        return (1, 0.0)
    return (0, float(upper))


def _choose_fallback_band(bands: list[dict], total_params_b: float | None) -> dict:
    """Select the total-parameter fallback band, half-open interval (min, max].

    Unknown size (`total_params_b is None`) conservatively takes the largest
    band; the caller adds UNKNOWN_SIZE_ASSUMED_LARGE. A missing/empty table or
    a value outside every band is an error (no hardcoded default bands).
    """
    if not bands:
        raise ValueError("parameter_class_fallback table is missing or empty")
    if total_params_b is None:
        return max(bands, key=_band_upper_key)
    total = float(total_params_b)
    if total <= 0:
        raise ValueError(f"invalid total_params_b value: {total_params_b}")
    for band in bands:
        lower = float(band.get("min_total_params_b") or 0.0)
        upper = band.get("max_total_params_b")
        if total > lower and (upper is None or total <= float(upper)):
            return band
    raise ValueError(f"no parameter_class_fallback band covers total_params_b={total}")


def wh_per_output_token(
    slug: str, crosswalk: list[dict], intensity_table: dict
) -> tuple[Range, EnergySource, list[str], str]:
    """Return (wh_per_output_token Range, energy_source, flags, source_id).

    - An exact normalized model row in intensity.yaml always wins: it is a
      measured ML.ENERGY-derived row (energy_source "ml_energy").
    - Otherwise use parameter_class_fallback keyed on the crosswalk total
      `params_b` in (min_total_params_b, max_total_params_b]. Missing crosswalk
      entry or null params_b conservatively uses the largest band and adds
      UNKNOWN_SIZE_ASSUMED_LARGE. FALLBACK_ENERGY_CLASS marks every class-band row;
      UNKNOWN_MODEL marks a slug absent from the crosswalk.
    """
    flags: list[str] = []
    norm = normalize_slug(slug)

    cw_entry: dict | None = None
    for e in crosswalk or []:
        if normalize_slug(e.get("openrouter_slug", "")) == norm:
            cw_entry = e
            break
    if cw_entry is None:
        flags.append("UNKNOWN_MODEL")

    models = (intensity_table or {}).get("models", [])
    for m in models:
        if normalize_slug(m.get("openrouter_slug", "")) == norm:
            whd = m["wh_per_output_token"]
            src = m.get("energy_source", "ml_energy")
            if src != "ml_energy":
                raise ValueError(f"unsupported energy_source for exact row '{slug}': {src!r}")
            return (
                Range(float(whd["low"]), float(whd["mid"]), float(whd["high"])),
                "ml_energy",
                flags,
                m["source_id"],
            )

    flags.append("FALLBACK_ENERGY_CLASS")
    bands = (intensity_table or {}).get("parameter_class_fallback", [])
    total_b = cw_entry.get("params_b") if cw_entry is not None else None
    if cw_entry is None or total_b is None:
        flags.append("UNKNOWN_SIZE_ASSUMED_LARGE")
    band = _choose_fallback_band(bands, None if total_b is None else float(total_b))
    whd = band["wh_per_output_token"]
    return (
        Range(float(whd["low"]), float(whd["mid"]), float(whd["high"])),
        "parameter_class_fallback",
        flags,
        band["source_id"],
    )


def energy_kwh(
    wh_per_token: Range,
    output_tokens: int,
    input_tokens: int = 0,
    prefill_alpha: Range | None = None,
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

    P6 regime multiplier (OPTIONAL): dynamic regime/batching/prompt-length factor
    from data/assumptions/regime_factors.yaml (R-* sourced). Multiplies the
    (decode+prefill) dynamic kWh. When None or omitted, multiplies by 1.0.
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
    return kwh
