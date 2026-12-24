"""Compare the energy 0.11.0 regeneration against an older committed history.

    python docs/evidence/energy-0.11.0/compare.py --old-ref cb90e5c

Old history is read from git (``git show <ref>:data/output/history/...``); new
history is read from the working tree. Writes ``comparison.csv`` and
``comparison.md`` next to this script. Exits 1 if total_tokens differs for any date
or if the old/new date sets differ.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[3]
NEW_HISTORY_DIR = REPO_ROOT / "data" / "output" / "history"
OUT_DIR = HERE

CLIFF_THRESHOLD = 0.25

# (key, label, totals field, scale to display unit, display unit, CSV prefix)
METRICS = (
    ("operational", "Operational CO2", "co2_kg", 1000.0, "t", "operational_co2_t"),
    ("embodied", "Embodied CO2", "co2_kg_embodied", 1000.0, "t", "embodied_co2_t"),
    ("lifecycle", "Lifecycle total CO2", "co2_kg_total", 1000.0, "t", "lifecycle_co2_t"),
    ("water", "Water", "water_liters", 1.0, "L", "water_liters"),
    ("energy", "Energy", "energy_kwh", 1.0, "kWh", "energy_kwh"),
)


def _git_show(old_ref: str, rel_path: str, repo_root: Path) -> str:
    result = subprocess.run(  # noqa: S603 - fixed args; git on PATH (S607)
        ["git", "show", f"{old_ref}:{rel_path}"],  # noqa: S607
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode != 0:
        raise ValueError(f"git show {old_ref}:{rel_path} failed: {result.stderr.strip()}")
    return result.stdout


def _load_totals(doc: dict, label: str) -> dict:
    totals = doc.get("totals") if isinstance(doc, dict) else None
    if not isinstance(totals, dict):
        raise ValueError(f"{label}: document has no totals object")
    return totals


def _metric_range(totals: dict, field: str, label: str) -> dict[str, float]:
    rng = totals.get(field)
    if not isinstance(rng, dict) or not all(k in rng for k in ("low", "mid", "high")):
        raise ValueError(f"{label}: totals.{field} is not a complete low/mid/high range")
    return {k: float(rng[k]) for k in ("low", "mid", "high")}


def _ratio(new_mid: float, old_mid: float) -> float | None:
    if old_mid == 0:
        return None
    return new_mid / old_mid


def _fmt_ratio(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def _fmt_scaled(value: float, scale: float) -> str:
    return f"{value / scale:.1f}"


def _load_old_new(
    old_ref: str,
    repo_root: Path,
    new_history_dir: Path,
    git_show: Callable[[str, str, Path], str],
) -> tuple[list[str], dict[str, dict], dict[str, dict]]:
    old_index_raw = git_show(old_ref, "data/output/history/index.json", repo_root)
    old_index = json.loads(old_index_raw)
    if not isinstance(old_index, list):
        raise ValueError("old history index.json is not a list")
    old_dates = sorted(
        str(e["data_date"])
        for e in old_index
        if isinstance(e, dict) and isinstance(e.get("data_date"), str)
    )

    if not new_history_dir.is_dir():
        raise ValueError(f"new history directory not found: {new_history_dir}")
    new_dates = sorted(
        p.stem for p in new_history_dir.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem)
    )
    if set(old_dates) != set(new_dates):
        only_old = sorted(set(old_dates) - set(new_dates))
        only_new = sorted(set(new_dates) - set(old_dates))
        raise ValueError(
            "date sets differ between old and new history: "
            f"only_old={only_old[:10]} only_new={only_new[:10]}"
        )

    old_docs: dict[str, dict] = {}
    new_docs: dict[str, dict] = {}
    for d in old_dates:
        old_docs[d] = json.loads(
            git_show(old_ref, f"data/output/history/{d}.json", repo_root)
        )
        new_docs[d] = json.loads(
            (new_history_dir / f"{d}.json").read_text(encoding="utf-8")
        )
    return old_dates, old_docs, new_docs


def _build_rows(
    dates: list[str], old_docs: dict[str, dict], new_docs: dict[str, dict]
) -> list[dict]:
    rows: list[dict] = []
    mismatches: list[str] = []
    for d in dates:
        old_t = _load_totals(old_docs[d], f"old {d}")
        new_t = _load_totals(new_docs[d], f"new {d}")
        old_tokens = int(old_t.get("total_tokens", 0))
        new_tokens = int(new_t.get("total_tokens", 0))
        if old_tokens != new_tokens:
            mismatches.append(f"{d}: old={old_tokens} new={new_tokens}")
        row: dict = {"date": d, "total_tokens_old": old_tokens, "total_tokens_new": new_tokens}
        row["models_old"] = _model_map(old_docs[d])
        row["models_new"] = _model_map(new_docs[d])
        for key, _label, field, _scale, _unit, _prefix in METRICS:
            old_r = _metric_range(old_t, field, f"old {d}")
            new_r = _metric_range(new_t, field, f"new {d}")
            row[key] = {"old": old_r, "new": new_r, "ratio": _ratio(new_r["mid"], old_r["mid"])}
        op_mid = row["operational"]["new"]["mid"]
        emb_old_mid = row["embodied"]["old"]["mid"]
        row["lifecycle_mid_embodied_held_old"] = op_mid + emb_old_mid
        row["model_specific_estimate_fraction_old"] = float(
            old_t.get("precision", {}).get("energy_measured_fraction", 0.0)
        )
        row["benchmark_measured_fraction_new"] = float(
            new_t.get("precision", {}).get("energy_measured_fraction", 0.0)
        )
        row["models_measured_old"] = int(old_t.get("precision", {}).get("models_measured", 0))
        row["models_measured_new"] = int(new_t.get("precision", {}).get("models_measured", 0))
        rows.append(row)
    if mismatches:
        raise ValueError("total_tokens changed: " + "; ".join(mismatches))
    return rows


def _model_map(doc: dict) -> dict[str, dict]:
    models = doc.get("models", []) if isinstance(doc, dict) else []
    return {
        str(m["slug"]): m for m in models
        if isinstance(m, dict) and m.get("slug")
    }


def _csv_header() -> list[str]:
    header = ["date"]
    for _key, _label, _field, _scale, _unit, prefix in METRICS:
        header.extend(
            [
                f"{prefix}_old_low",
                f"{prefix}_old_mid",
                f"{prefix}_old_high",
                f"{prefix}_new_low",
                f"{prefix}_new_mid",
                f"{prefix}_new_high",
                f"{prefix}_ratio_mid",
            ]
        )
    header.extend(
        [
            "total_tokens_old",
            "total_tokens_new",
            "model_specific_estimate_fraction_old",
            "benchmark_measured_fraction_new",
            "lifecycle_mid_embodied_held_old",
        ]
    )
    return header


def _write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(_csv_header())
        for row in rows:
            out = [row["date"]]
            for key, _label, _field, scale, _unit, _prefix in METRICS:
                old_r = row[key]["old"]
                new_r = row[key]["new"]
                out.extend(
                    [
                        _fmt_scaled(old_r["low"], scale),
                        _fmt_scaled(old_r["mid"], scale),
                        _fmt_scaled(old_r["high"], scale),
                        _fmt_scaled(new_r["low"], scale),
                        _fmt_scaled(new_r["mid"], scale),
                        _fmt_scaled(new_r["high"], scale),
                        _fmt_ratio(row[key]["ratio"]),
                    ]
                )
            out.extend(
                [
                    str(row["total_tokens_old"]),
                    str(row["total_tokens_new"]),
                    f"{row['model_specific_estimate_fraction_old']:.6f}",
                    f"{row['benchmark_measured_fraction_new']:.6f}",
                    f"{row['lifecycle_mid_embodied_held_old'] / 1000.0:.1f}",
                ]
            )
            writer.writerow(out)


def _monthly_medians(rows: list[dict], key: str) -> list[tuple[str, float]]:
    by_month: dict[str, list[float]] = {}
    for row in rows:
        ratio = row[key]["ratio"]
        if ratio is None:
            continue
        by_month.setdefault(row["date"][:7], []).append(ratio)
    return [(m, statistics.median(vals)) for m, vals in sorted(by_month.items())]


def _ratio_cliffs(rows: list[dict]) -> list[dict]:
    cliffs: list[dict] = []
    for key, label, _field, scale, unit, _prefix in METRICS:
        prev: dict | None = None
        for row in rows:
            ratio = row[key]["ratio"]
            if prev is not None and ratio is not None:
                prev_ratio = prev[key]["ratio"]
                if prev_ratio not in (None, 0):
                    rel = ratio / prev_ratio - 1.0
                    if abs(rel) > CLIFF_THRESHOLD:
                        cliffs.append(
                            {
                                "order": [m[0] for m in METRICS].index(key),
                                "label": label,
                                "date": row["date"],
                                "prev_date": prev["date"],
                                "prev_ratio": prev_ratio,
                                "ratio": ratio,
                                "change": rel,
                                "old_mid": row[key]["old"]["mid"],
                                "new_mid": row[key]["new"]["mid"],
                                "scale": scale,
                                "unit": unit,
                                "model_changes": _model_changes(prev, row),
                            }
                        )
            prev = row
    cliffs.sort(key=lambda c: (c["date"], c["order"]))
    return cliffs


def _model_operational_mid(model: dict) -> float | None:
    band = model.get("co2_kg") if isinstance(model, dict) else None
    if not isinstance(band, dict) or band.get("mid") is None:
        return None
    return float(band["mid"])


def _model_changes(previous: dict, current: dict) -> list[dict]:
    """Return the three largest absolute new operational-mid date changes."""
    old_before = previous["models_old"]
    old_after = current["models_old"]
    new_before = previous["models_new"]
    new_after = current["models_new"]
    changes: list[dict] = []
    for slug in sorted(set(new_before) | set(new_after)):
        before = _model_operational_mid(new_before.get(slug, {}))
        after = _model_operational_mid(new_after.get(slug, {}))
        before = before if before is not None else 0.0
        after = after if after is not None else 0.0
        old_before_mid = _model_operational_mid(old_before.get(slug, {}))
        old_after_mid = _model_operational_mid(old_after.get(slug, {}))
        changes.append({
            "slug": slug,
            "change": abs(after - before),
            "old_before": old_before_mid if old_before_mid is not None else 0.0,
            "old_after": old_after_mid if old_after_mid is not None else 0.0,
            "new_before": before,
            "new_after": after,
            "old_source_before": old_before.get(slug, {}).get("energy_source_id", "n/a"),
            "old_source_after": old_after.get(slug, {}).get("energy_source_id", "n/a"),
            "new_source_before": new_before.get(slug, {}).get("energy_source_id", "n/a"),
            "new_source_after": new_after.get(slug, {}).get("energy_source_id", "n/a"),
        })
    return sorted(changes, key=lambda x: (-x["change"], x["slug"]))[:3]


def _measured_summary(rows: list[dict], suffix: str) -> tuple[int, float, str | None]:
    count = sum(1 for r in rows if r[f"models_measured_{suffix}"] >= 1)
    best_frac = -1.0
    best_date: str | None = None
    for r in rows:
        frac = (
            r["model_specific_estimate_fraction_old"]
            if suffix == "old"
            else r["benchmark_measured_fraction_new"]
        )
        if frac > best_frac:
            best_frac = frac
            best_date = r["date"]
    if best_frac < 0:
        best_frac = 0.0
    return count, best_frac, best_date


def _write_md(path: Path, old_ref: str, rows: list[dict]) -> None:
    if not rows:
        raise ValueError("no dates to compare")
    lines: list[str] = []
    lines.append("# Energy 0.11.0 regeneration comparison")
    lines.append("")
    lines.append(
        f"Old ref: `{old_ref}`; new: working tree. Dates compared: {len(rows)} "
        f"({rows[0]['date']} .. {rows[-1]['date']})."
    )
    lines.append("")
    lines.append(
        "All ratios are new mid / old mid. CO2 values are shown in tonnes (t), "
        "water in litres (L), energy in kWh."
    )
    lines.append("")

    for key, label, field, scale, unit, _prefix in METRICS:
        ratios = [
            (r["date"], r[key]["ratio"]) for r in rows if r[key]["ratio"] is not None
        ]
        lines.append(f"## {label} (`{field}`)")
        lines.append("")
        if not ratios:
            lines.append("No usable ratios (old mid was zero or missing).")
            lines.append("")
            continue
        first_row = rows[0]
        last_row = rows[-1]
        min_date, min_ratio = min(ratios, key=lambda item: item[1])
        max_date, max_ratio = max(ratios, key=lambda item: item[1])
        lines.append(
            f"- First date {first_row['date']}: ratio {_fmt_ratio(first_row[key]['ratio'])} "
            f"(old mid {_fmt_scaled(first_row[key]['old']['mid'], scale)} {unit}, "
            f"new mid {_fmt_scaled(first_row[key]['new']['mid'], scale)} {unit})"
        )
        lines.append(
            f"- Last date {last_row['date']}: ratio {_fmt_ratio(last_row[key]['ratio'])} "
            f"(old mid {_fmt_scaled(last_row[key]['old']['mid'], scale)} {unit}, "
            f"new mid {_fmt_scaled(last_row[key]['new']['mid'], scale)} {unit})"
        )
        lines.append(f"- Min ratio: {_fmt_ratio(min_ratio)} on {min_date}")
        lines.append(f"- Max ratio: {_fmt_ratio(max_ratio)} on {max_date}")
        low_ratios = [
            r[key]["new"]["low"] / r[key]["old"]["low"]
            for r in rows if r[key]["old"]["low"] != 0
        ]
        high_ratios = [
            r[key]["new"]["high"] / r[key]["old"]["high"]
            for r in rows if r[key]["old"]["high"] != 0
        ]
        lines.append(
            f"- Low-endpoint ratio (new/old), min/median/max: "
            f"{min(low_ratios):.4f}/{statistics.median(low_ratios):.4f}/{max(low_ratios):.4f}"
        )
        lines.append(
            f"- High-endpoint ratio (new/old), min/median/max: "
            f"{min(high_ratios):.4f}/{statistics.median(high_ratios):.4f}/{max(high_ratios):.4f}"
        )
        lines.append(
            "- Sum of daily mids: old "
            f"{_fmt_scaled(sum(r[key]['old']['mid'] for r in rows), scale)} "
            f"{unit}; new {_fmt_scaled(sum(r[key]['new']['mid'] for r in rows), scale)} {unit}."
        )
        lines.append("")
        lines.append("| Month | Median ratio |")
        lines.append("| --- | --- |")
        for month, med in _monthly_medians(rows, key):
            lines.append(f"| {month} | {med:.4f} |")
        lines.append("")

    lines.append(f"## Ratio cliffs (> {CLIFF_THRESHOLD * 100:.0f}% change vs previous date)")
    lines.append("")
    cliffs = _ratio_cliffs(rows)
    if not cliffs:
        lines.append("No dates move the ratio by more than 25% against the previous date.")
        lines.append("")
    else:
        lines.append(
            "| Metric | Date | Previous date | Previous ratio | Ratio | Change | "
            "Old mid | New mid |"
        )
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for c in cliffs:
            lines.append(
                f"| {c['label']} | {c['date']} | {c['prev_date']} | "
                f"{c['prev_ratio']:.4f} | {c['ratio']:.4f} | "
                f"{c['change'] * 100:+.1f}% | "
                f"{_fmt_scaled(c['old_mid'], c['scale'])} {c['unit']} | "
                f"{_fmt_scaled(c['new_mid'], c['scale'])} {c['unit']} |"
            )
        lines.append("")

        seen_dates: set[str] = set()
        for c in cliffs:
            if c["date"] in seen_dates:
                continue
            seen_dates.add(c["date"])
            lines.append(f"Models with largest new operational-mid changes on {c['date']}:")
            lines.append("")
            lines.append(
                "| Slug | Old mid before (t CO2) | Old mid after (t CO2) | "
                "New mid before (t CO2) | New mid after (t CO2) | "
                "Old energy source before/after | New energy source before/after |"
            )
            lines.append("| --- | ---: | ---: | ---: | ---: | --- | --- |")
            for m in c["model_changes"]:
                def fmt(value: float | None) -> str:
                    return "n/a" if value is None else f"{value / 1000.0:.1f}"

                lines.append(
                    f"| {m['slug']} | {fmt(m['old_before'])} | {fmt(m['old_after'])} | "
                    f"{fmt(m['new_before'])} | {fmt(m['new_after'])} | "
                    f"{m['old_source_before']} / {m['old_source_after']} | "
                    f"{m['new_source_before']} / {m['new_source_after']} |"
                )
            lines.append("")

    lines.append("## Historical model-specific estimates vs benchmark measurements")
    lines.append("")
    old_count, old_best, old_best_date = _measured_summary(rows, "old")
    new_count, new_best, new_best_date = _measured_summary(rows, "new")
    lines.append(
        f"- Dates with at least one model-specific estimate in the old column or "
        f"benchmark-measured model in the new column (`precision.models_measured >= 1`): "
        f"old {old_count}/{len(rows)}, new {new_count}/{len(rows)}."
    )
    lines.append(
        "- Highest historical model-specific estimate share "
        "(`precision.energy_measured_fraction`): "
        f"old {old_best:.6f} ({old_best * 100:.2f}%) on {old_best_date}; "
        f"new benchmark-measured share {new_best:.6f} ({new_best * 100:.2f}%) on {new_best_date}."
    )
    lines.append("")

    lines.append("## What is not necessarily reasonable")
    lines.append("")
    lines.append(
        "- Embodied CO2 is a fixed ratio of operational CO2 in this method, so its fall "
        "is an artefact of the method, not evidence that hardware became cleaner. "
        "`lifecycle_mid_embodied_held_old` in the CSV holds the old embodied mid fixed "
        "while taking the new operational mid, to separate that artefact."
    )
    lines.append(
        "- Water scales with energy at an unchanged litres/kWh, so it is only as good "
        "as the energy estimate; its movement mirrors the energy movement by construction."
    )
    for key, label, _field, _scale, _unit, _prefix in METRICS:
        lines.append(
            f"- {label}: new high exceeds old high on "
            f"{sum(r[key]['new']['high'] > r[key]['old']['high'] for r in rows)} dates; "
            f"new low is below old low on "
            f"{sum(r[key]['new']['low'] < r[key]['old']['low'] for r in rows)} dates; "
            f"new mid is below old mid on "
            f"{sum(r[key]['new']['mid'] < r[key]['old']['mid'] for r in rows)} dates."
        )
    lines.append("")
    lines.append("## How to rerun")
    lines.append("")
    lines.append("From the repository root:")
    lines.append("")
    lines.append("```bash")
    lines.append("python -m pipeline.regenerate")
    lines.append(f"python docs/evidence/energy-0.11.0/compare.py --old-ref {old_ref}")
    lines.append("```")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def run_comparison(
    old_ref: str,
    *,
    repo_root: Path | None = None,
    new_history_dir: Path | None = None,
    out_dir: Path | None = None,
    git_show: Callable[[str, str, Path], str] | None = None,
) -> tuple[Path, Path]:
    """Build comparison.csv + comparison.md; return their paths."""
    repo = repo_root or REPO_ROOT
    new_hist = new_history_dir or NEW_HISTORY_DIR
    out = out_dir or OUT_DIR
    show = git_show or _git_show
    dates, old_docs, new_docs = _load_old_new(old_ref, repo, new_hist, show)
    rows = _build_rows(dates, old_docs, new_docs)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "comparison.csv"
    md_path = out / "comparison.md"
    _write_csv(csv_path, rows)
    _write_md(md_path, old_ref, rows)
    return csv_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare regenerated energy 0.11.0 history against an old git ref"
    )
    parser.add_argument("--old-ref", required=True, help="git ref for the old history")
    args = parser.parse_args(argv)
    try:
        csv_path, md_path = run_comparison(args.old_ref)
    except Exception as exc:  # noqa: BLE001 - CLI boundary reports failure cleanly
        print(f"compare: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {csv_path}")
    print(f"wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
