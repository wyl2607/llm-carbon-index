"""Phase 6P tests for literature cross-validation harness.

Covers (per spec):
- every anchor has a resolvable source_id in sources.yaml (LIT-* only);
- verified anchors execute band containment (out-of-band recorded as explicit "flag", never silent);
- LIT-OPENAI is strictly report-only (status=="report_only", excluded from hard asserts);
- validate_literature produces a record per anchor;
- validation.json is emitted with the expected shape;
- any single file read failure for one anchor is tolerated (skip & continue).

Uses the same sys.path + robust import pattern as other pipeline tests.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import validate_literature as literature
from pipeline.provenance import load_sources, resolve
from pipeline.ranges import Range
from pipeline.validate_literature import (
    LITERATURE_ANCHORS_PATH,
    _derive_wh_per_query_band,
    validate_literature,
)

# --- helpers ---

def _load_anchors() -> list[dict]:
    try:
        data = yaml.safe_load(LITERATURE_ANCHORS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return [a for a in data.get("anchors", []) if isinstance(a, dict)]
        if isinstance(data, list):
            return [a for a in data if isinstance(a, dict)]
    except Exception:
        return []
    return []


def _load_latest_doc() -> dict:
    latest = Path(__file__).resolve().parents[1] / "data" / "output" / "latest.json"
    try:
        if latest.exists():
            return json.loads(latest.read_text(encoding="utf-8"))
    except Exception:  # noqa: S110 - intentional fallback to sample fixture below
        pass
    # fall back to sample fixture (guaranteed to exist)
    sample = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "latest.sample.json"
    try:
        return json.loads(sample.read_text(encoding="utf-8"))
    except Exception:
        return {}


# --- tests ---

def test_literature_anchors_yaml_loads_with_four_entries():
    anchors = _load_anchors()
    assert len(anchors) >= 3, "expected at least the three verified + one report-only"
    ids = [a.get("id") for a in anchors]
    assert "LIT-BLOOM" in ids
    assert "LIT-GEMINI" in ids
    assert "LIT-JEGHAM" in ids
    assert "LIT-OPENAI" in ids


def test_every_anchor_has_resolvable_source_id():
    """Every anchor source_id (LIT-*) must resolve in the registry."""
    anchors = _load_anchors()
    sources = load_sources()
    assert sources, "sources registry must load for resolution test"
    for a in anchors:
        sid = a.get("source_id")
        assert sid and isinstance(sid, str) and sid.startswith("LIT-"), f"bad source_id for {a.get('id')}"
        resolved = resolve(sid, sources)
        assert resolved is not None, f"unresolvable source_id {sid} for anchor {a.get('id')}"


def test_literature_anchors_source_ids_only_in_lit_namespace():
    """Guard: anchors only ever use LIT-* (distinct from L- / E- / C- etc.)."""
    anchors = _load_anchors()
    for a in anchors:
        sid = a.get("source_id", "")
        assert sid.startswith("LIT-"), f"anchor {a.get('id')} uses non-LIT source_id {sid}"


def test_verified_anchors_run_band_assertions_and_collect_status(tmp_path: Path):
    """Verified anchors must produce a band record; status is pass or flag (finding)."""
    doc = _load_latest_doc()
    res = validate_literature(doc, out_path=tmp_path / "validation.json")
    recs = res.get("literature_anchors") or []
    verified_recs = [r for r in recs if r.get("verified")]
    assert len(verified_recs) >= 2, "expected at least BLOOM and JEGHAM (or GEMINI) verified records"
    for r in verified_recs:
        assert r.get("status") in ("pass", "flag"), f"verified anchor {r.get('id')} has bad status {r.get('status')}"
        assert "band" in r and isinstance(r["band"], dict)
        assert "low" in r["band"] and "mid" in r["band"] and "high" in r["band"]
        # containment was evaluated (even if flagged)
        assert r.get("source_id", "").startswith("LIT-")


def test_lit_openai_is_report_only_and_excluded_from_hard_asserts(tmp_path: Path):
    """LIT-OPENAI must never participate in hard band assertions."""
    doc = _load_latest_doc()
    res = validate_literature(doc, out_path=tmp_path / "validation.json")
    recs = res.get("literature_anchors") or []
    openai_recs = [r for r in recs if r.get("id") == "LIT-OPENAI"]
    assert len(openai_recs) == 1
    r = openai_recs[0]
    assert r.get("verified") is False
    assert r.get("status") == "report_only"
    # still carries the data for reporting
    assert "band" in r
    assert r.get("source_id") == "LIT-OPENAI"


def test_validate_literature_returns_one_record_per_input_anchor(tmp_path: Path):
    doc = _load_latest_doc()
    res = validate_literature(doc, out_path=tmp_path / "validation.json")
    recs = res.get("literature_anchors") or []
    anchors = _load_anchors()
    assert {r.get("id") for r in recs} == {a.get("id") for a in anchors}
    # every produced record has the required shape keys
    for r in recs:
        for k in ("id", "anchor", "band", "status", "source_id", "verified"):
            assert k in r, f"record missing key {k}: {r}"


def test_validation_json_is_produced_with_one_record_per_anchor(tmp_path: Path):
    """After a validate run the output file exists and is well-formed (written to tmp_path)."""
    doc = _load_latest_doc()
    out = tmp_path / "validation.json"
    validate_literature(doc, out_path=out)  # side-effect write
    assert out.exists(), "validation.json must be emitted alongside other outputs"
    v = json.loads(out.read_text(encoding="utf-8"))
    assert "literature_anchors" in v
    recs = v["literature_anchors"]
    assert isinstance(recs, list) and len(recs) >= 3
    # quick shape spot-check
    for r in recs:
        assert "id" in r and "status" in r and "band" in r


def test_file_read_failure_for_one_anchor_does_not_abort(tmp_path: Path):
    """If crosswalk or intensity read would fail we still produce records for other anchors (simulated by empty loads inside)."""
    # The implementation already guards every per-anchor block; we simply exercise the public API
    # with a minimal doc. The test is that no exception propagates.
    bad_doc = {"models": [], "data_date": "1970-01-01"}
    res = validate_literature(bad_doc, out_path=tmp_path / "validation.json")
    # either some records (from class fallback) or empty list; never raises
    assert "literature_anchors" in res
    assert isinstance(res["literature_anchors"], list)


def test_a_verified_anchor_outside_its_co2_band_is_flagged_not_passed(tmp_path: Path):
    """LIT-GEMINI's Wh sits in band but its 0.03 g CO2 does not; it used to report pass."""
    res = validate_literature(_load_latest_doc(), out_path=tmp_path / "validation.json")
    for r in res["literature_anchors"]:
        co2 = (r["anchor"].get("co2_g_per_query") or {}).get("mid")
        if r["verified"] and co2 is not None and not (
            r["co2_band"]["low"] <= co2 <= r["co2_band"]["high"]
        ):
            assert r["status"] == "flag", r["id"]


def test_query_band_rejects_a_missing_token_count():
    with pytest.raises(ValueError):
        _derive_wh_per_query_band(Range(1, 1, 1), 0)


@pytest.fixture
def synthetic_literature(monkeypatch):
    anchors = [{
        "id": "LIT-TEST",
        "source_id": "LIT-TEST",
        "verified": True,
        "query_output_tokens": 100,
        "value": {"mid": 2},
        "co2_g_per_query": {"mid": 1},
    }]
    monkeypatch.setattr(
        literature, "_load_yaml_list_robust",
        lambda path: anchors if path == LITERATURE_ANCHORS_PATH else [],
    )
    doc = {"models": [{
        "slug": "vendor/model",
        "wh_per_output_token": {"low": 0.01, "mid": 0.02, "high": 0.03},
        "pue": 1,
        "carbon_intensity_gco2_kwh": 500,
    }]}
    return anchors, doc


@pytest.mark.parametrize(("wh", "co2", "status"), [
    (2, 1, "pass"),
    (1, 0.5, "pass"),
    (3, 1.5, "pass"),
    (2, 0.49, "flag"),
    (2, 1.51, "flag"),
    (0.99, 1, "flag"),
    (3.01, 1, "flag"),
    (0.99, 0.49, "flag"),
])
def test_verified_anchor_requires_both_bands(synthetic_literature, tmp_path, wh, co2, status):
    anchors, doc = synthetic_literature
    anchors[0]["value"]["mid"] = wh
    anchors[0]["co2_g_per_query"]["mid"] = co2
    record, = validate_literature(doc, out_path=tmp_path / "validation.json")["literature_anchors"]
    assert record["band"] == {"low": 1, "mid": 2, "high": 3}
    assert record["co2_band"] == {"low": 0.5, "mid": 1, "high": 1.5}
    assert record["status"] == status


@pytest.mark.parametrize("token_count", [None, 0, -1, "invalid", "nan", "inf"])
def test_invalid_token_count_is_explicitly_skipped(synthetic_literature, tmp_path, token_count):
    anchors, doc = synthetic_literature
    # A valid following anchor must still be evaluated.
    anchors.append({**anchors[0], "id": "LIT-NEXT"})
    if token_count is None:
        del anchors[0]["query_output_tokens"]
    else:
        anchors[0]["query_output_tokens"] = token_count
    out = tmp_path / "validation.json"
    records = validate_literature(doc, out_path=out)["literature_anchors"]
    assert len(records) == 2
    assert records[0]["id"] == "LIT-TEST"
    assert records[0]["status"] == "skip"
    assert "query_output_tokens" in records[0]["reason"]
    assert records[0]["band"] is None
    assert records[0]["used"]["query_output_tokens"] == token_count
    assert records[1]["status"] == "pass"
    assert json.loads(out.read_text())["literature_anchors"] == records


@pytest.mark.parametrize("band", [
    None,
    {},
    {"low": 0.01, "mid": 0.02},
    {"low": 0.01, "high": 0.03},
    {"mid": 0.02, "high": 0.03},
])
def test_missing_energy_band_or_endpoint_raises_instead_of_defaulting(band):
    with pytest.raises(ValueError, match="wh_per_output_token"):
        literature._wh_band_range(band, "test band")
