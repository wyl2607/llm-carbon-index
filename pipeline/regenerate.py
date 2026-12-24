"""Offline regeneration of all committed history goldens after a methodology bump.

`python -m pipeline.regenerate [--workers N]`

For every date in ``data/output/history`` (L4 migration rule, docs/methodology.md §11a):

1. Rebuild the output document strictly from the frozen snapshot
   (``pipeline.verify.reproduce`` keeps the committed ``generated_at``) and validate it.
   All documents are computed first in a process pool, so a failure writes nothing.
2. Write ``data/output/history/{D}.json``.
3. Rewrite only ``methodology_version`` and ``code_git_sha`` in
   ``data/raw/snapshots/{D}/resolved.json``; other snapshot files are untouched.
4. Rebuild once: history index, timeseries, manifest entries for every date (same
   input file set/names as each date's existing manifest entry), and the latest-date
   ``latest.json``, ``sensitivity.json``, ``esg_export.json``, ``validation.json``.

The tool refuses to run when tracked files under the inputs that determine the
result (pipeline/, data/energy, data/assumptions, data/crosswalk, data/provenance)
are modified in the working tree or index.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import platform
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pipeline.config as config
from pipeline import METHODOLOGY_VERSION
from pipeline.manifest import build_run_entry, load_manifest, sha256_file
from pipeline.output import (
    _write_history_index,
    validate,
    write_esg_export,
    write_sensitivity_json,
    write_timeseries,
)
from pipeline.snapshot import _write_json as write_snapshot_json
from pipeline.snapshot import code_git_sha, snapshot_dir
from pipeline.validate_literature import validate_literature
from pipeline.verify import reproduce

# Inputs whose current HEAD state determines the regenerated numbers. Tracked
# modifications here would make code_git_sha point at a tree that differs from the
# data that produced the output, so the tool refuses to run until they are committed
# (or clean).
TRACKED_INPUT_PATHS = ("pipeline", "data")

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _history_dates() -> list[str]:
    """Return sorted YYYY-MM-DD dates present in history (ignores index.json)."""
    hdir = config.OUTPUT_HISTORY_DIR
    if not hdir.exists():
        return []
    return sorted(p.stem for p in hdir.glob("*.json") if _DATE_RE.match(p.stem))


def dirty_tracked_paths() -> list[str]:
    """Return modified tracked files that can affect ``reproduce``.

    ``data/output`` contains generated artifacts, and ``resolved.json`` is the one
    snapshot file that this command intentionally rewrites.  Everything else under
    data (including data/grid and raw snapshot inputs) is an input and is guarded.
    """
    cmd = [
        "git",
        "status",
        "--porcelain",
        "--untracked-files=no",
        "--",
        *TRACKED_INPUT_PATHS,
    ]
    result = subprocess.run(  # noqa: S603 - fixed args, git on PATH (S607)
        cmd,
        cwd=str(config.REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git status failed: {result.stderr.strip()}")
    dirty: list[str] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path == "data/output" or path.startswith("data/output/"):
            continue
        if path.startswith("data/raw/snapshots/") and path.endswith("/resolved.json"):
            continue
        dirty.append(line)
    return dirty


def _write_output_json(path: Path, doc: dict) -> None:
    """Write JSON byte-identically to pipeline.run/write_outputs (indent 2 + newline)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _rebuild_one(data_date: str) -> tuple[str, dict]:
    """Process-pool worker: reproduce + validate one date from its frozen snapshot."""
    doc = reproduce(data_date)
    validate(doc)
    return data_date, doc


def _pool_context() -> multiprocessing.context.BaseContext:
    """Prefer fork so monkeypatched config paths are inherited by pool workers."""
    if "fork" in multiprocessing.get_all_start_methods():
        return multiprocessing.get_context("fork")
    return multiprocessing.get_context()


def _check_snapshots(dates: list[str]) -> None:
    missing: list[str] = []
    for d in dates:
        sdir = snapshot_dir(d)
        if not sdir.is_dir():
            missing.append(f"{d} (missing directory {sdir})")
        elif not (sdir / "openrouter.json").is_file():
            missing.append(f"{d} (missing {sdir / 'openrouter.json'})")
        elif not (sdir / "resolved.json").is_file():
            missing.append(f"{d} (missing {sdir / 'resolved.json'})")
    if missing:
        raise FileNotFoundError(
            "regenerate: missing snapshot input(s): " + ", ".join(missing)
        )


def _existing_manifest_runs() -> dict[str, dict]:
    manifest = load_manifest(config.MANIFEST_PATH)
    by_date: dict[str, dict] = {}
    for entry in manifest.get("runs", []):
        if isinstance(entry, dict) and isinstance(entry.get("data_date"), str):
            by_date[entry["data_date"]] = entry
    return by_date


def _check_manifest_entries(dates: list[str], by_date: dict[str, dict]) -> None:
    missing = [d for d in dates if d not in by_date]
    if missing:
        raise ValueError(
            "regenerate: manifest has no existing entry for date(s): "
            + ", ".join(missing)
        )
    for d in dates:
        inputs = by_date[d].get("inputs")
        if not isinstance(inputs, dict) or not inputs:
            raise ValueError(f"regenerate: manifest entry for {d} has no input file list")


def _check_manifest_input_hashes(dates: list[str], by_date: dict[str, dict]) -> None:
    """Fail before computation if any existing manifest input changed on disk."""
    mismatches: list[str] = []
    for d in dates:
        entry = by_date[d]
        for name, expected in sorted(entry["inputs"].items()):
            # resolved.json is deliberately rewritten by regenerate, so its old
            # digest cannot be used as a precondition.
            if name == "resolved.json" or name.endswith("/resolved.json"):
                continue
            path = snapshot_dir(d) / name
            if not path.is_file():
                mismatches.append(f"{d}/{name}: missing")
                continue
            actual = sha256_file(path)
            if actual != expected:
                mismatches.append(f"{d}/{name}: expected {expected}, got {actual}")
    if mismatches:
        raise ValueError(
            "regenerate: snapshot input checksum mismatch(es); nothing written:\n"
            + "\n".join(mismatches)
        )


def regenerate(workers: int = 4) -> int:
    """Regenerate all history goldens and derived artifacts; return date count."""
    if workers < 1:
        raise ValueError("workers must be >= 1")

    dirty = dirty_tracked_paths()
    if dirty:
        raise RuntimeError(
            "regenerate: refusing to run because tracked input files are modified "
            "(commit or stash them so code_git_sha matches the inputs):\n"
            + "\n".join(dirty)
        )

    dates = _history_dates()
    _check_snapshots(dates)
    existing_runs = _existing_manifest_runs()
    _check_manifest_entries(dates, existing_runs)
    _check_manifest_input_hashes(dates, existing_runs)

    sha = code_git_sha()
    tool_versions = {"python": platform.python_version()}

    if dates:
        context = _pool_context()
        with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
            results = list(pool.map(_rebuild_one, dates))
        docs = dict(results)
    else:
        docs = {}

    # --- all computation/validation succeeded: now write ---
    hist_dir = config.OUTPUT_HISTORY_DIR
    hist_dir.mkdir(parents=True, exist_ok=True)

    for d in dates:
        _write_output_json(hist_dir / f"{d}.json", docs[d])

    for d in dates:
        resolved_path = snapshot_dir(d) / "resolved.json"
        with open(resolved_path, encoding="utf-8") as f:
            resolved = json.load(f)
        if not isinstance(resolved, dict):
            raise ValueError(f"resolved.json for {d} is not a JSON object")
        resolved["methodology_version"] = METHODOLOGY_VERSION
        resolved["code_git_sha"] = sha
        write_snapshot_json(resolved_path, resolved)

    # History index (all dates) + timeseries once.
    entries = [
        {"data_date": d, "totals": docs[d].get("totals", {})} for d in dates
    ]
    _write_history_index(entries)
    write_timeseries()

    # Manifest entries for every date, written once.
    existing_list = load_manifest(config.MANIFEST_PATH).get("runs", [])
    runs: list[dict] = [
        r
        for r in existing_list
        if not (isinstance(r, dict) and r.get("data_date") in docs)
    ]
    for d in dates:
        input_names = list(existing_runs[d]["inputs"].keys())
        inputs = {name: snapshot_dir(d) / name for name in input_names}
        entry = build_run_entry(
            data_date=d,
            code_git_sha=sha,
            methodology_version=METHODOLOGY_VERSION,
            inputs=inputs,
            output_path=hist_dir / f"{d}.json",
            tool_versions=tool_versions,
        )
        runs.append(entry)
    runs.sort(key=lambda r: str(r.get("data_date", "")) if isinstance(r, dict) else "")
    manifest_path = config.MANIFEST_PATH
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({"runs": runs}, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # Latest-date derived artifacts.
    if dates:
        newest = docs[dates[-1]]
        _write_output_json(config.OUTPUT_LATEST_PATH, newest)
        write_sensitivity_json(newest)
        write_esg_export(newest)
        validate_literature(newest, out_path=config.OUTPUT_DIR / "validation.json")

    return len(dates)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Regenerate all history goldens offline from frozen snapshots"
    )
    parser.add_argument("--workers", type=int, default=4, help="process pool size (default 4)")
    args = parser.parse_args(argv)
    try:
        count = regenerate(workers=args.workers)
    except Exception as exc:  # noqa: BLE001 - CLI boundary reports failure cleanly
        print(f"regenerate: {exc}", file=sys.stderr)
        return 1
    print(f"regenerated {count} date(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
