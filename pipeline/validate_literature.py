"""Phase 6P: literature cross-validation harness.

Checks project's estimate bands (wh_per_output_token scaled to per-query) against
published literature anchors. Emits data/output/validation.json for consumption
by tests and future reporting.

- Every anchor has source_id (LIT-*) resolved in test.
- verified:true anchors require containment in Wh and, when supplied, CO₂ bands;
  out-of-band is recorded as status="flag" (finding to surface, not test failure).
- Missing or nonpositive query_output_tokens produce status="skip" with a reason.
- verified:false (LIT-OPENAI) is report-only: status="report_only", excluded from asserts.
- All per-anchor failures are robust: a failed evaluation becomes an explicit
  status="error" record with its reason; it never disappears from the report.
- Uses pipeline.ranges.Range for band math (conservative endpoint propagation).
- model_match selects from doc["models"] via crosswalk params/family; falls back to
  the largest total-parameter parameter_class_fallback band when no exact match is present.

Public: validate_literature(doc: dict | None = None) -> dict
Side effect: writes data/output/validation.json (alongside other outputs).
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

# Make importable when run as script or pytest from repo root (consistent with other tests)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.config import OUTPUT_DIR
from pipeline.ranges import Range
from pipeline.slugs import normalize_slug

# Local paths (robust; not added to provenance gate per scope)
LITERATURE_ANCHORS_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "validation" / "literature_anchors.yaml"
)
CROSSWALK_PATH = Path(__file__).resolve().parents[1] / "data" / "crosswalk" / "model_crosswalk.yaml"
INTENSITY_PATH = Path(__file__).resolve().parents[1] / "data" / "energy" / "intensity.yaml"
LATEST_PATH = OUTPUT_DIR / "latest.json"
VALIDATION_PATH = OUTPUT_DIR / "validation.json"


def _load_yaml_list_robust(path: Path) -> list[dict]:
    """Load list-yaml with full exception tolerance (per hard rule: skip, never abort).
    Supports both top-level list and {"anchors": [...]} wrapper (used by literature file).
    """
    try:
        if not path.exists():
            return []
        with open(path, encoding="utf-8") as f:
            loaded = yaml.safe_load(f)
            if isinstance(loaded, list):
                return [e for e in loaded if isinstance(e, dict)]
            if isinstance(loaded, dict):
                inner = loaded.get("anchors")
                if isinstance(inner, list):
                    return [e for e in inner if isinstance(e, dict)]
    except Exception:  # noqa: S110 - robust load: missing/unreadable anchors -> []
        pass
    return []


def _load_yaml_dict_robust(path: Path) -> dict:
    """Load dict-yaml with full exception tolerance."""
    try:
        if not path.exists():
            return {}
        with open(path, encoding="utf-8") as f:
            loaded = yaml.safe_load(f)
            if isinstance(loaded, dict):
                return loaded
    except Exception:  # noqa: S110 - robust load: missing/unreadable -> {}
        pass
    return {}


def _load_doc_robust(doc: dict | None) -> dict:
    """Return provided doc or load latest.json robustly."""
    if isinstance(doc, dict) and doc:
        return doc
    try:
        if LATEST_PATH.exists():
            with open(LATEST_PATH, encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    return loaded
    except Exception:  # noqa: S110 - robust load: missing/unreadable latest.json -> {}
        pass
    return {}


def _load_sources_for_test() -> dict[str, dict]:
    """Lightweight sources loader for the resolvable-source test (not for gate)."""
    prov_path = Path(__file__).resolve().parents[1] / "data" / "provenance" / "sources.yaml"
    try:
        items = _load_yaml_list_robust(prov_path)
        return {e["id"]: e for e in items if isinstance(e, dict) and e.get("id")}
    except Exception:
        return {}


def _resolve_source_id(sid: str, sources: dict[str, dict]) -> bool:
    return bool(sid) and sid in sources


def _get_cw_map(crosswalk: list[dict]) -> dict[str, dict]:
    m: dict[str, dict] = {}
    for e in crosswalk or []:
        slug = e.get("openrouter_slug")
        if slug:
            m[normalize_slug(slug)] = e
    return m


def _get_intensity_class_band(intensity: dict) -> dict | None:
    """Pick the largest total-parameters parameter_class_fallback band."""
    bands = (intensity or {}).get("parameter_class_fallback", []) or []
    if not bands:
        return None

    def _key(band: dict) -> tuple[int, float]:
        upper = band.get("max_total_params_b")
        if upper is None:
            return (1, 0.0)
        try:
            return (0, float(upper))
        except (TypeError, ValueError):
            return (0, 0.0)

    return max(bands, key=_key)


def _select_matching_models(
    anchor: dict, doc_models: list[dict], cw_map: dict[str, dict]
) -> list[dict]:
    """Return list of model rows from doc that satisfy model_match (may be empty)."""
    match = anchor.get("model_match") or {}
    params_gte: int | None = match.get("params_b_gte")
    params_lte: int | None = match.get("params_b_lte")
    want_dense: bool | None = match.get("dense")
    family: str | None = match.get("family")

    selected: list[dict] = []
    for m in doc_models or []:
        slug = m.get("slug") or ""
        nslug = normalize_slug(slug)
        cw = cw_map.get(nslug, {})
        params = cw.get("params_b")
        active = cw.get("active_params_b")
        ok = True
        if params_gte is not None:
            if params is None or int(params) < int(params_gte):
                ok = False
        if params_lte is not None and ok:
            if params is None or int(params) > int(params_lte):
                ok = False
        if want_dense and ok:
            # dense if active approx equals params (within 80%+)
            if params is None or active is None:
                ok = False
            else:
                try:
                    if float(active) < float(params) * 0.8:
                        ok = False
                except Exception:
                    ok = False
        if family and ok:
            fl = family.lower()
            if fl not in nslug.lower() and fl not in (m.get("display_name") or "").lower():
                ok = False
        if ok:
            selected.append(m)
    return selected


def _derive_wh_per_query_band(
    wh_range: Range, query_output_tokens: float
) -> Range:
    """Scale output-token band to per-query using literature query definition."""
    if query_output_tokens <= 0:
        raise ValueError(f"query_output_tokens must be > 0, got {query_output_tokens}")
    return wh_range * float(query_output_tokens)


def _wh_band_range(band: object, ctx: str) -> Range:
    """Return a Range from a complete {low, mid, high} band; never default values."""
    if not isinstance(band, dict):
        raise ValueError(f"missing wh_per_output_token band for {ctx}")
    values: list[float] = []
    for key in ("low", "mid", "high"):
        if key not in band or band[key] is None:
            raise ValueError(f"missing '{key}' in wh_per_output_token band for {ctx}")
        try:
            values.append(float(band[key]))
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"invalid '{key}' {band[key]!r} in wh_per_output_token band for {ctx}"
            ) from exc
    return Range(values[0], values[1], values[2])


def _derive_co2_g_per_query_band(
    wh_per_q: Range, pue: float, gco2_per_kwh: float
) -> Range:
    """co2_g_per_q = (wh_per_q / 1000) * pue * gco2_per_kwh.

    [from co2_kg = kwh * pue * g / 1000]
    """
    kwh_q = wh_per_q / 1000.0
    pue_r = float(pue) if pue else 1.25
    g = float(gco2_per_kwh) if gco2_per_kwh else 400.0
    # kwh_q * pue * g   => grams (since co2_g = energy_kwh * pue * gco2 )
    co2_g = kwh_q * pue_r * g
    return co2_g


def validate_literature(doc: dict | None = None, *, out_path: Path = VALIDATION_PATH) -> dict:
    """Core entrypoint. Returns validation report dict; writes out_path as side effect.

    Missing or invalid token counts are reported as status="skip" with a reason.
    Other per-anchor failures are recorded as status="error" with a reason; no
    anchor is silently omitted.

    out_path defaults to the committed data/output/validation.json; tests inject a
    tmp_path so they never overwrite the committed artifact.
    """
    doc = _load_doc_robust(doc)
    models: list[dict] = doc.get("models", []) if isinstance(doc.get("models"), list) else []

    anchors_raw = _load_yaml_list_robust(LITERATURE_ANCHORS_PATH)
    crosswalk = _load_yaml_list_robust(CROSSWALK_PATH)
    intensity = _load_yaml_dict_robust(INTENSITY_PATH)
    cw_map = _get_cw_map(crosswalk)

    results: list[dict] = []
    for a in anchors_raw:
        try:
            aid = a.get("id")
            src = a.get("source_id")
            verified = bool(a.get("verified", True))
            metric = a.get("metric", "wh_per_query")
            # An undefined workload cannot be compared: never invent a token count.
            raw_qtok = a.get("query_output_tokens")
            try:
                qtok = float(raw_qtok)
            except (TypeError, ValueError):
                qtok = None
            if qtok is None or not math.isfinite(qtok) or qtok <= 0:
                reason = (
                    "query_output_tokens is missing"
                    if raw_qtok is None
                    else f"query_output_tokens must be finite and > 0, got {raw_qtok!r}"
                )
                results.append({
                    "id": aid,
                    "anchor": {
                        "metric": metric,
                        "value": a.get("value") or {},
                        "co2_g_per_query": a.get("co2_g_per_query"),
                    },
                    "band": None,
                    "status": "skip",
                    "reason": reason,
                    "source_id": src,
                    "verified": verified,
                    "used": {"query_output_tokens": raw_qtok},
                    "note": a.get("note"),
                })
                continue
            val = a.get("value") or {}
            lit_mid = float(val.get("mid", 0.0))

            # select models or fallback class band
            matched = _select_matching_models(a, models, cw_map)
            wh_r: Range | None = None
            rep_pue = 1.25
            rep_gco2 = 400.0
            used_source = "class_fallback"
            if matched:
                # use first matched row's wh band (they share class in practice)
                m0 = matched[0]
                wh_r = _wh_band_range(
                    m0.get("wh_per_output_token"),
                    f"matched model '{m0.get('slug', 'matched')}'",
                )
                rep_pue = float(m0.get("pue") or 1.25)
                rep_gco2 = float(m0.get("carbon_intensity_gco2_kwh") or 400.0)
                used_source = m0.get("slug", "matched")
            else:
                # fallback to intensity class band based on match hint
                band = _get_intensity_class_band(intensity)
                if not band:
                    raise ValueError("missing parameter_class_fallback band in intensity table")
                wh_r = _wh_band_range(
                    band.get("wh_per_output_token"),
                    f"class band '{band.get('source_id', 'unknown')}'",
                )
                used_source = band.get("source_id", "E-CLASS-T-LARGE")

            band = _derive_wh_per_query_band(wh_r, qtok)

            # co2 if present in anchor
            co2_lit = None
            co2_band = None
            c = a.get("co2_g_per_query") or {}
            if "mid" in c:
                try:
                    co2_lit = float(c["mid"])
                    co2_band = _derive_co2_g_per_query_band(band, rep_pue, rep_gco2)
                except Exception:
                    co2_lit = None
                    co2_band = None

            # containment check: the Wh mid, and the CO2 mid when the anchor states one
            wh_ok = band.low <= lit_mid <= band.high
            co2_ok = co2_band is None or co2_band.low <= co2_lit <= co2_band.high
            status = "pass" if wh_ok and co2_ok else "flag"

            if not verified:
                status = "report_only"

            rec: dict[str, Any] = {
                "id": aid,
                "anchor": {
                    "metric": metric,
                    "value": val,
                    "co2_g_per_query": (a.get("co2_g_per_query") if co2_lit is not None else None),
                },
                "band": band.to_dict(),
                "status": status,
                "source_id": src,
                "verified": verified,
                "used": {
                    "source": used_source,
                    "pue": rep_pue,
                    "gco2_kwh": rep_gco2,
                    "query_output_tokens": qtok,
                },
                "note": a.get("note"),
            }
            if co2_band is not None:
                rec["co2_band"] = co2_band.to_dict()
            results.append(rec)
        except Exception as exc:  # noqa: BLE001 - preserve every anchor in report
            aid = a.get("id")
            results.append({
                "id": aid,
                "anchor": {
                    "metric": a.get("metric", "wh_per_query"),
                    "value": a.get("value") or {},
                    "co2_g_per_query": a.get("co2_g_per_query"),
                },
                "band": None,
                "status": "error",
                "reason": str(exc),
                "source_id": a.get("source_id"),
                "verified": bool(a.get("verified", True)),
                "used": {},
                "note": a.get("note"),
            })

    out: dict[str, Any] = {
        "methodology_version": doc.get("methodology_version", "0.6.0"),
        "data_date": doc.get("data_date"),
        "literature_anchors": results,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")

    return out


if __name__ == "__main__":
    res = validate_literature(None)
    print(json.dumps(res, indent=2, ensure_ascii=False))
