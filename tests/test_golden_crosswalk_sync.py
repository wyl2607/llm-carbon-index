"""Guard: a crosswalk/provenance edit must not silently leave goldens stale.

`data/crosswalk/model_crosswalk.yaml` is not frozen per date; `pipeline.verify`
replays each published day from its snapshot *using the current crosswalk*. Adding
an entry for a slug that a golden still reports as unmapped therefore changes that
golden's replay — the gate (`make verify`) fails until every affected
`data/output/history/{date}.json` is regenerated from its snapshot.

These tests make that failure show up in `pytest` too, with a pointer to the
regeneration procedure, so a data-only crosswalk PR cannot merge "half applied".

Offline, read-only: the committed artifacts are never mutated here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pipeline.config as config  # noqa: E402
from pipeline import verify as verify_mod  # noqa: E402
from pipeline.slugs import normalize_slug  # noqa: E402

REGENERATE_HINT = (
    "Regenerate the affected goldens from their frozen snapshots (offline, no key):\n"
    "  uv run python -c \"from pipeline.verify import reproduce; "
    "from pipeline.output import write_outputs; write_outputs(reproduce('<date>'))\"\n"
    "then refresh data/output/manifest.json output_sha256 (see CONTRIBUTING.md)."
)


def _golden_dates() -> list[str]:
    return verify_mod._all_dates()


def _crosswalk() -> list[dict]:
    with open(config.CROSSWALK_PATH, encoding="utf-8") as f:
        entries = yaml.safe_load(f)
    assert isinstance(entries, list) and entries, "crosswalk YAML must be a non-empty list"
    return [e for e in entries if isinstance(e, dict)]


def _dated_lookup(crosswalk: list[dict], data_date: str):
    """Mirror pipeline.estimate: first entry in file order matching the normalized slug
    and already valid on data_date (no valid_from or valid_from <= data_date)."""
    dated = [
        e for e in crosswalk if not e.get("valid_from") or str(e["valid_from"]) <= data_date
    ]

    def lookup(raw_slug: str) -> dict | None:
        norm = normalize_slug(raw_slug)
        return next((e for e in dated if e.get("openrouter_slug") == norm), None)

    return lookup


def test_every_golden_replays_under_current_crosswalk() -> None:
    """Every committed golden must still replay from its snapshot with today's crosswalk.

    This is the cheap in-suite mirror of `make verify`: any crosswalk entry that maps
    a slug a golden still estimates differently makes the replay differ, so it fails
    here until the golden is regenerated.
    """
    dates = _golden_dates()
    assert dates, "no committed history goldens found"

    failures = [d for d in dates if not verify_mod.verify_date(d)]
    assert not failures, (
        f"{len(failures)} golden(s) no longer replay with the current crosswalk: "
        f"{failures[:10]}{' ...' if len(failures) > 10 else ''}\n{REGENERATE_HINT}"
    )


def test_golden_model_mapping_matches_crosswalk() -> None:
    """Pair each golden model row with the crosswalk entry that replay would pick.

    Catches the specific drift a new crosswalk row introduces — a golden that still
    reports a now-mapped slug as UNMAPPED_SLUG, or a mapped row whose origin /
    open-closed / region / display name no longer matches the crosswalk — and names
    the culprit slug and date, which the full-diff replay failure cannot.
    """
    crosswalk = _crosswalk()
    problems: list[str] = []

    for data_date in _golden_dates():
        path = config.OUTPUT_HISTORY_DIR / f"{data_date}.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        lookup = _dated_lookup(crosswalk, data_date)
        for model in doc.get("models", []):
            slug = model.get("slug", "")
            flags = model.get("flags") or []
            entry = lookup(slug)
            if entry is None:
                if "UNMAPPED_SLUG" not in flags:
                    problems.append(
                        f"{data_date}: golden maps {slug} but the crosswalk has no entry valid then"
                    )
                continue
            if "UNMAPPED_SLUG" in flags:
                problems.append(
                    f"{data_date}: golden leaves {slug} unmapped but crosswalk maps it "
                    f"({entry.get('source_id')})"
                )
                continue
            for field, cw_key, default in (
                ("origin", "origin", "OTHER"),
                ("open_or_closed", "open_or_closed", "open"),
                ("region", "assumed_region", "us-east"),
                ("display_name", "display_name", None),
            ):
                expected = entry.get(cw_key, default)
                if expected is not None and model.get(field) != expected:
                    problems.append(
                        f"{data_date}: {slug} {field}={model.get(field)!r} "
                        f"!= crosswalk {expected!r}"
                    )

    assert not problems, (
        f"{len(problems)} golden/crosswalk mismatch(es):\n  "
        + "\n  ".join(problems[:10])
        + ("\n  ..." if len(problems) > 10 else "")
        + f"\n{REGENERATE_HINT}"
    )


if __name__ == "__main__":  # pragma: no cover - manual invocation convenience
    raise SystemExit(pytest.main([__file__, "-q"]))
