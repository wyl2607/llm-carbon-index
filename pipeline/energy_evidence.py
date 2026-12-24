"""ML.ENERGY evidence -> generated intensity table (methodology 0.11.0).

Pure transforms plus a small CLI I/O boundary:

    python -m pipeline.energy_evidence
        Check data/energy/intensity.yaml equals the table generated from
        data/energy/evidence.yaml.
    python -m pipeline.energy_evidence --write
        Regenerate data/energy/intensity.yaml from evidence.yaml.
    python -m pipeline.energy_evidence --fetch DIR
        Download any missing pinned raw task files into DIR only (no repo raw
        files are ever written), verify their sha256, recompute the family
        values and fail on any difference from evidence.yaml (rel tol 1e-5).

Raw ML.ENERGY files have no redistribution licence and are never committed;
only the derived family values in evidence.yaml are stored in the repo.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

import requests
import yaml

import pipeline.config as config

TASK_PRIORITY = ("lm-arena-chat", "sourcegraph-fim", "gpqa")
REQUIRED_CONFIG_FIELDS = (
    "model_id",
    "gpu_model",
    "num_gpus",
    "max_num_seqs",
    "median_itl_ms",
    "energy_per_token_joules",
    "activated_params_billions",
    "total_params_billions",
    "weight_precision",
)

FETCH_REL_TOL = 1e-5

INTENSITY_HEADER = """\
# GENERATED FILE — do not edit by hand.
# Generated from data/energy/evidence.yaml by:
#   uv run python -m pipeline.energy_evidence --write
# Wh per output token = measured GPU J/output token / 3600 * IT overhead factor
# (host + idle machine overhead; PUE excluded because the pipeline applies PUE).
# See docs/methodology.md and data/energy/evidence.yaml.
"""


def _fail(message: str) -> None:
    raise ValueError(message)


def round_sig(value: float, sig: int = 6) -> float:
    """Round a finite number to `sig` significant digits."""
    value = float(value)
    if value == 0.0:
        return 0.0
    digits = sig - int(math.floor(math.log10(abs(value)))) - 1
    return float(round(value, digits))


def _require_field(obj: object, key: str, ctx: str) -> object:
    if not isinstance(obj, dict) or key not in obj or obj[key] is None:
        _fail(f"missing field '{key}' in {ctx}")
    return obj[key]


def _require_number(obj: dict, key: str, ctx: str) -> float:
    value = _require_field(obj, key, ctx)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"field '{key}' in {ctx} is not numeric")
    return float(value)


def _choose_task(model_id: str, tasks: dict[str, list[dict]]) -> str:
    for task in TASK_PRIORITY:
        if any(c.get("model_id") == model_id for c in tasks.get(task, [])):
            return task
    _fail(f"no task found for model_id '{model_id}'")
    raise AssertionError  # unreachable; keeps type checkers quiet


def _model_metrics(tasks: dict[str, list[dict]], rules: dict) -> dict[str, dict]:
    """Compute per-model GPU J/output token low/mid/high from raw configurations."""
    itl_mid = float(rules["itl_mid_ms"])
    itl_low = float(rules["itl_low_ms"])
    high_max_seqs = float(rules["high_max_num_seqs"])

    for task, configs in tasks.items():
        if not isinstance(configs, list):
            _fail(f"configurations for task '{task}' is not a list")
        for index, cfg in enumerate(configs):
            ctx = f"{task} configurations[{index}]"
            for field in REQUIRED_CONFIG_FIELDS:
                _require_field(cfg, field, ctx)

    all_models = sorted({
        c["model_id"]
        for task in TASK_PRIORITY
        for c in tasks.get(task, [])
    })
    if not all_models:
        _fail("no model configurations found")

    metrics: dict[str, dict] = {}
    for model_id in all_models:
        all_configs = [
            c for configs in tasks.values() for c in configs if c["model_id"] == model_id
        ]
        totals = {float(c["total_params_billions"]) for c in all_configs}
        activations = {float(c["activated_params_billions"]) for c in all_configs}
        if len(totals) != 1 or len(activations) != 1:
            _fail(
                f"inconsistent parameter counts for model_id '{model_id}': "
                f"total={sorted(totals)}, active={sorted(activations)}"
            )
        task = _choose_task(model_id, tasks)
        configs = [c for c in tasks[task] if c["model_id"] == model_id]
        gpus = sorted({c["gpu_model"] for c in configs})
        best_mid: dict[str, float] = {}
        best_low: dict[str, float] = {}
        for gpu in gpus:
            vals_mid = [
                float(c["energy_per_token_joules"]) for c in configs
                if c["gpu_model"] == gpu and float(c["median_itl_ms"]) <= itl_mid
            ]
            vals_low = [
                float(c["energy_per_token_joules"]) for c in configs
                if c["gpu_model"] == gpu and float(c["median_itl_ms"]) <= itl_low
            ]
            if vals_mid:
                best_mid[gpu] = min(vals_mid)
            if vals_low:
                best_low[gpu] = min(vals_low)
        if not best_mid:
            _fail(
                f"model_id '{model_id}' has no configuration with "
                f"median_itl_ms <= {rules['itl_mid_ms']} on any GPU"
            )
        if not best_low:
            _fail(
                f"model_id '{model_id}' has no configuration with "
                f"median_itl_ms <= {rules['itl_low_ms']} on any GPU"
            )
        high_candidates = [
            float(c["energy_per_token_joules"]) for c in configs
            if float(c["max_num_seqs"]) <= high_max_seqs
        ]
        if not high_candidates:
            _fail(
                f"model_id '{model_id}' has no configuration with "
                f"max_num_seqs <= {rules['high_max_num_seqs']}"
            )
        metrics[model_id] = {
            "task": task,
            "activation": next(iter(activations)),
            "total": next(iter(totals)),
            "low": min(best_low.values()),
            "mid": float(statistics.median(best_mid.values())),
            "high": max(high_candidates),
        }
    return metrics


def family_values_from_tasks(
    tasks: dict[str, list[dict]],
    rules: dict,
    family_model_ids: dict[str, list[str]],
) -> list[dict]:
    """Pure raw configurations -> derived family rows.

    `family_model_ids` maps family id -> every model_id belonging to that family
    (the same mapping is stored as `all_model_ids` in evidence.yaml). Raises on an
    unknown model_id or a model lacking a configuration within the ITL/concurrency
    rules; there is no silent exclusion or fallback.
    """
    metrics = _model_metrics(tasks, rules)
    known = {m for ids in family_model_ids.values() for m in ids}
    unknown = sorted(m for m in metrics if m not in known)
    if unknown:
        _fail(f"unknown model_id not listed in families: {unknown}")

    lm_models = {c["model_id"] for c in tasks.get("lm-arena-chat", [])}
    grouped: dict[str, list[str]] = {}
    for model_id in metrics:
        for family, ids in family_model_ids.items():
            if model_id in ids:
                grouped.setdefault(family, []).append(model_id)
                break

    rows: list[dict] = []
    for family in sorted(family_model_ids):
        members = sorted(grouped.get(family, []))
        if not members:
            _fail(f"family '{family}' has no configurations")
        lm_members = [m for m in members if m in lm_models]
        members_used = sorted(lm_members) if lm_members else members
        totals = {metrics[m]["total"] for m in members_used}
        active = {metrics[m]["activation"] for m in members_used}
        if len(totals) != 1 or len(active) != 1:
            _fail(f"inconsistent parameter counts in family '{family}'")
        task_values = {metrics[m]["task"] for m in members_used}
        if len(task_values) != 1:
            _fail(f"inconsistent task in family '{family}'")
        lows = [metrics[m]["low"] for m in members_used]
        mids = [metrics[m]["mid"] for m in members_used]
        highs = [metrics[m]["high"] for m in members_used]
        rows.append({
            "id": family,
            "model_ids": members_used,
            "all_model_ids": members,
            "task": next(iter(task_values)),
            "total_params_b": int(next(iter(totals))) if next(iter(totals)).is_integer()
            else next(iter(totals)),
            "active_params_b": int(next(iter(active))) if next(iter(active)).is_integer()
            else next(iter(active)),
            "gpu_j_per_output_token": {
                "low": min(lows),
                "mid": float(statistics.median(mids)),
                "high": max(highs),
            },
        })
    return rows


def _overhead_factors(overhead: dict) -> dict[str, float]:
    accel = float(overhead["accelerator_wh"])
    host = float(overhead["host_wh"])
    idle = float(overhead["idle_wh"])
    if accel <= 0 or host < 0 or idle < 0:
        _fail("overhead Wh components must be positive/non-negative and accelerator > 0")
    low = (accel + host) / accel
    mid = (accel + host + idle) / accel
    return {"low": low, "mid": mid, "high": mid}


def _class_band_contains(band: dict, total_params_b: float) -> bool:
    lower = band.get("min_total_params_b")
    upper = band.get("max_total_params_b")
    lower_f = float(lower) if lower is not None else 0.0
    if total_params_b <= lower_f:
        return False
    if upper is None:
        return True
    return total_params_b <= float(upper)


def build_intensity_table(evidence: dict) -> dict:
    """Pure evidence -> intensity.yaml table dict."""
    rules = evidence["rules"]
    overhead = evidence["overhead"]
    factors = _overhead_factors(overhead)
    small_max = float(rules["small_max_total_params_b"])
    mid_max = float(rules["mid_max_total_params_b"])
    if not (0 < small_max < mid_max):
        _fail("class parameter limits must satisfy 0 < small < mid")

    families = evidence["families"]
    model_rows: list[dict] = []
    for family in sorted(families, key=lambda row: row["id"]):
        slugs = family.get("openrouter_slugs") or []
        if not slugs:
            continue
        gpu = family["gpu_j_per_output_token"]
        wh = {
            endpoint: float(gpu[endpoint]) / 3600.0 * factors[endpoint]
            for endpoint in ("low", "mid", "high")
        }
        for slug in slugs:
            model_rows.append({
                "openrouter_slug": slug,
                "energy_source": "ml_energy",
                "wh_per_output_token": wh,
                "source": (
                    "ML.ENERGY Leaderboard measured GPU energy for family "
                    f"'{family['id']}', scaled by Google arXiv:2508.15734 host+idle "
                    "overhead (PUE excluded); derived IT estimate, not a direct "
                    "end-to-end measurement."
                ),
                "source_id": "E-MLENERGY-MEASURED",
            })

    band_defs = [
        ("T-SMALL", 0.0, small_max, "E-CLASS-T-SMALL"),
        ("T-MID", small_max, mid_max, "E-CLASS-T-MID"),
        ("T-LARGE", mid_max, None, "E-CLASS-T-LARGE"),
    ]
    bands: list[dict] = []
    for band_id, lower, upper, source_id in band_defs:
        matching = []
        for family in families:
            total = float(family["total_params_b"])
            if total <= 0:
                _fail(f"family '{family.get('id')}' has non-positive total_params_b")
            band = {
                "min_total_params_b": lower,
                "max_total_params_b": upper,
            }
            if _class_band_contains(band, total):
                matching.append(family)
        if not matching:
            _fail(f"no measured families in parameter-class band {band_id}")
        lows = [float(f["gpu_j_per_output_token"]["low"]) for f in matching]
        mids = [float(f["gpu_j_per_output_token"]["mid"]) for f in matching]
        highs = [float(f["gpu_j_per_output_token"]["high"]) for f in matching]
        gpu_band = {
            "low": min(lows),
            "mid": float(statistics.median(mids)),
            "high": max(highs),
        }
        wh_band = {
            endpoint: gpu_band[endpoint] / 3600.0 * factors[endpoint]
            for endpoint in ("low", "mid", "high")
        }
        if upper is None:
            band_label = f"over {lower:g}B total parameters"
        elif lower == 0:
            band_label = f"up to {upper:g}B"
        else:
            band_label = f"{lower:g}-{upper:g}B"
        def _clean_bound(value: float | None) -> int | float | None:
            if value is None:
                return None
            return int(value) if float(value).is_integer() else float(value)

        bands.append({
            "min_total_params_b": _clean_bound(lower),
            "max_total_params_b": _clean_bound(upper),
            "wh_per_output_token": wh_band,
            "source": (
                "class estimate derived from measured models, not a measurement of "
                f"the served model; total-parameters band ({band_label}) "
                f"from {len(matching)} ML.ENERGY families"
            ),
            "source_id": source_id,
        })

    return {"models": model_rows, "parameter_class_fallback": bands}


def load_evidence(path: Path = config.EVIDENCE_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        loaded = yaml.safe_load(f)
    if not isinstance(loaded, dict):
        _fail(f"{path} must be a YAML mapping")
    for key in ("sources", "rules", "overhead", "families"):
        if key not in loaded:
            _fail(f"{path} missing top-level '{key}'")
    return loaded


def render_intensity_yaml(table: dict) -> str:
    body = yaml.safe_dump(
        table,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=None,
        width=100,
    )
    return INTENSITY_HEADER + body


def write_intensity(
    path: Path = config.INTENSITY_PATH, evidence_path: Path = config.EVIDENCE_PATH
) -> None:
    evidence = load_evidence(evidence_path)
    table = build_intensity_table(evidence)
    content = render_intensity_yaml(table)
    path.write_text(content, encoding="utf-8")


def load_yaml_file(path: Path) -> object:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def check_intensity(
    path: Path = config.INTENSITY_PATH, evidence_path: Path = config.EVIDENCE_PATH
) -> bool:
    expected = build_intensity_table(load_evidence(evidence_path))
    if not path.exists():
        return False
    actual = load_yaml_file(path)
    return actual == expected


def _sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _download_if_missing(url: str, path: Path, timeout: float = 60.0) -> None:
    if path.exists():
        return
    response = requests.get(url, timeout=timeout)  # noqa: S113 - explicit timeout
    if response.status_code != 200:
        _fail(f"HTTP {response.status_code} fetching {url}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)


def _rel_diff(a: float, b: float) -> float:
    denom = max(abs(a), abs(b), 1e-300)
    return abs(a - b) / denom


def fetch_and_check(fetch_dir: Path, evidence_path: Path = config.EVIDENCE_PATH) -> list[dict]:
    """Download missing pinned files into fetch_dir, verify sha256 + recomputation."""
    evidence = load_evidence(evidence_path)
    tasks: dict[str, list[dict]] = {}
    for source in evidence["sources"]:
        sid = _require_field(source, "id", "evidence.sources")
        task = str(_require_field(source, "task", f"evidence.sources[{sid}]"))
        filename = str(_require_field(source, "file", f"evidence.sources[{sid}]"))
        url = str(_require_field(source, "url", f"evidence.sources[{sid}]"))
        expected_sha = str(_require_field(source, "sha256", f"evidence.sources[{sid}]"))
        path = Path(fetch_dir) / filename
        _download_if_missing(url, path)
        actual_sha = _sha256_path(path)
        if actual_sha.lower() != expected_sha.lower():
            _fail(
                f"sha256 mismatch for {filename}: expected {expected_sha}, got {actual_sha}"
            )
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"failed to parse JSON in {path}: {exc}") from exc
        configs = _require_field(data, "configurations", filename)
        if not isinstance(configs, list):
            _fail(f"field 'configurations' in {filename} is not a list")
        tasks[task] = configs

    family_map = {
        row["id"]: list(row.get("all_model_ids") or row["model_ids"])
        for row in evidence["families"]
    }
    recomputed = family_values_from_tasks(tasks, evidence["rules"], family_map)
    by_id = {row["id"]: row for row in evidence["families"]}
    if set(row["id"] for row in recomputed) != set(by_id):
        _fail("evidence families and recomputed families have different ids")
    for row in recomputed:
        stored = by_id[row["id"]]
        for key in ("model_ids", "all_model_ids", "task"):
            stored_value = stored.get(key)
            if key == "all_model_ids" and stored_value is None:
                stored_value = stored.get("model_ids")
            if key == "task":
                same = str(stored_value) == str(row[key])
            else:
                same = sorted(stored_value or []) == sorted(row[key])
            if not same:
                _fail(
                    f"family '{row['id']}' {key} differs: evidence={stored_value} "
                    f"recomputed={row[key]}"
                )
        for key in ("total_params_b", "active_params_b"):
            stored_val = float(_require_number(stored, key, f"family {row['id']}"))
            if _rel_diff(stored_val, float(row[key])) > FETCH_REL_TOL:
                _fail(
                    f"family '{row['id']}' {key} differs: evidence={stored_val} "
                    f"recomputed={row[key]}"
                )
        stored_gpu = _require_field(
            stored, "gpu_j_per_output_token", f"family {row['id']}"
        )
        if not isinstance(stored_gpu, dict):
            _fail(f"family '{row['id']}' gpu_j_per_output_token is not a mapping")
        for endpoint in ("low", "mid", "high"):
            stored_val = _require_number(
                stored_gpu, endpoint, f"family {row['id']}.gpu_j_per_output_token"
            )
            got_val = float(row["gpu_j_per_output_token"][endpoint])
            if _rel_diff(stored_val, got_val) > FETCH_REL_TOL:
                _fail(
                    f"family '{row['id']}' gpu.{endpoint} differs: "
                    f"evidence={stored_val} recomputed={got_val}"
                )
    return recomputed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check/generate data/energy/intensity.yaml from evidence.yaml"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="regenerate data/energy/intensity.yaml from evidence.yaml",
    )
    parser.add_argument(
        "--fetch",
        metavar="DIR",
        help="download missing pinned raw task files into DIR and verify hashes/recomputation",
    )
    args = parser.parse_args(argv)
    try:
        if args.write:
            write_intensity()
            print("wrote data/energy/intensity.yaml from data/energy/evidence.yaml")
            return 0
        if args.fetch:
            rows = fetch_and_check(Path(args.fetch))
            print(
                f"fetch check OK: {len(rows)} families match evidence.yaml "
                f"(rel tol {FETCH_REL_TOL})"
            )
            return 0
        if check_intensity():
            print("intensity.yaml matches generated evidence table")
            return 0
        print(
            "intensity.yaml differs from evidence.yaml; run "
            "`uv run python -m pipeline.energy_evidence --write`",
            file=sys.stderr,
        )
        return 1
    except Exception as exc:  # noqa: BLE001 - CLI boundary reports failure cleanly
        print(f"energy_evidence: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
