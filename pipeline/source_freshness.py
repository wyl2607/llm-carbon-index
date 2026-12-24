"""Static-source age gate for manually pinned YAML snapshots.

Live pipeline freshness is covered by data-freshness.yml (data_date on latest.json).
This module covers the other silent-staleness class: hard-coded capability / energy
scores whose ``accessed`` dates drift while CI stays green.

Policy (days since ``accessed``):
  - Q-AAII-V41 (Artificial Analysis Intelligence Index): 45d — frozen since
    2026-12-23 at v4.3.2 (AA moved to v5.1 and no longer publishes scores for
    these models); exempt only while its complete ``frozen`` marker stays valid
  - Energy evidence sources (explicit ids below): 90d — E-MLENERGY-MEASURED,
    E-CLASS-T-SMALL, E-CLASS-T-MID and E-CLASS-T-LARGE follow a pinned
    ML.ENERGY Leaderboard commit; the leaderboard may publish a new version, so
    somebody must look every 90 days
  - Static publications have no age limit: E-OVERHEAD-GOOGLE (paper) and
    E-FLEET-DEEPSEEK (DeepSeek disclosure) are fixed publications

Entries are matched by explicit source id only; there is no title matching.

An entry past its max age is exempt only when it has a complete, valid ``frozen``
marker: a mapping with non-empty string ``version``, ``since``, ``reason`` and
``review_when``; ``since`` is a valid YYYY-MM-DD date, not in the future and not
before ``accessed``; and ``frozen.version`` equals the entry's own ``version``.
Missing/unparsable ``accessed`` still alarms even with a marker. Frozen entries
are listed on every run.

Does not mutate data. Callers open an issue / fail a scheduled job when stale.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable

import yaml

from pipeline.config import CAPABILITY_PATH, PROVENANCE_SOURCES_PATH, REPO_ROOT

# source_id -> max age days
VOLATILE_SOURCE_MAX_AGE_DAYS: dict[str, int] = {
    "Q-AAII-V41": 45,
    "E-MLENERGY-MEASURED": 90,
    "E-CLASS-T-SMALL": 90,
    "E-CLASS-T-MID": 90,
    "E-CLASS-T-LARGE": 90,
}

FROZEN_MARKER_FIELDS = ("version", "since", "reason", "review_when")


@dataclass(frozen=True)
class StaleSource:
    source_id: str
    accessed: str
    age_days: int
    max_age_days: int
    location: str


@dataclass(frozen=True)
class FrozenSnapshot:
    source_id: str
    version: str
    accessed: str
    since: str
    reason: str
    review_when: str
    location: str


def _parse_accessed(raw: object) -> date | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return datetime.strptime(raw.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _valid_frozen_marker(
    entry: dict, accessed: date | None, today: date
) -> dict[str, str] | None:
    """Return the validated frozen marker, or None if absent/incomplete/invalid."""
    marker = entry.get("frozen")
    if not isinstance(marker, dict):
        return None
    values: dict[str, str] = {}
    for field in FROZEN_MARKER_FIELDS:
        raw = marker.get(field)
        if not isinstance(raw, str) or not raw.strip():
            return None
        values[field] = raw
    if accessed is None:
        return None
    entry_version = entry.get("version")
    if not isinstance(entry_version, str) or values["version"] != entry_version:
        return None
    try:
        since = datetime.strptime(values["since"], "%Y-%m-%d").date()
    except ValueError:
        return None
    if since > today or since < accessed:
        return None
    return {**values, "since": since.isoformat()}


def _age_days(accessed: date, today: date) -> int:
    return (today - accessed).days


def check_registry_ages(
    sources: Iterable[dict],
    *,
    today: date | None = None,
) -> list[StaleSource]:
    """Return stale registry entries under the static-source policy."""
    today = today or date.today()
    stale: list[StaleSource] = []
    for entry in sources:
        if not isinstance(entry, dict):
            continue
        sid = entry.get("id")
        if not isinstance(sid, str) or not sid:
            continue
        max_age: int | None = VOLATILE_SOURCE_MAX_AGE_DAYS.get(sid)
        if max_age is None:
            continue
        accessed_raw = entry.get("accessed")
        accessed = _parse_accessed(accessed_raw)
        if accessed is None:
            stale.append(
                StaleSource(
                    source_id=sid,
                    accessed=str(accessed_raw or ""),
                    age_days=-1,
                    max_age_days=max_age,
                    location="data/provenance/sources.yaml",
                )
            )
            continue
        age = _age_days(accessed, today)
        if age > max_age and _valid_frozen_marker(entry, accessed, today) is None:
            stale.append(
                StaleSource(
                    source_id=sid,
                    accessed=accessed.isoformat(),
                    age_days=age,
                    max_age_days=max_age,
                    location="data/provenance/sources.yaml",
                )
            )
    return stale


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve()))
    except ValueError:
        return str(path)


def check_capability_yaml_ages(
    path: Path = CAPABILITY_PATH,
    *,
    today: date | None = None,
) -> list[StaleSource]:
    """Check model_capability.yaml pinned snapshot accessed dates."""
    today = today or date.today()
    try:
        with open(path, encoding="utf-8") as f:
            doc = yaml.safe_load(f)
    except Exception:
        return [
            StaleSource(
                source_id="?",
                accessed="",
                age_days=-1,
                max_age_days=VOLATILE_SOURCE_MAX_AGE_DAYS.get("Q-AAII-V41", 45),
                location=_rel(path),
            )
        ]
    if not isinstance(doc, dict):
        return []
    stale: list[StaleSource] = []
    for entry in doc.get("sources") or []:
        if not isinstance(entry, dict):
            continue
        sid = str(entry.get("id") or "capability")
        max_age = VOLATILE_SOURCE_MAX_AGE_DAYS.get(sid, 45)
        accessed = _parse_accessed(entry.get("accessed"))
        if accessed is None:
            stale.append(
                StaleSource(
                    source_id=sid,
                    accessed=str(entry.get("accessed") or ""),
                    age_days=-1,
                    max_age_days=max_age,
                    location=_rel(path),
                )
            )
            continue
        age = _age_days(accessed, today)
        if age > max_age and _valid_frozen_marker(entry, accessed, today) is None:
            stale.append(
                StaleSource(
                    source_id=sid,
                    accessed=accessed.isoformat(),
                    age_days=age,
                    max_age_days=max_age,
                    location=_rel(path),
                )
            )
    return stale


def find_stale_static_sources(*, today: date | None = None) -> list[StaleSource]:
    """Scan registry + capability YAML for stale accessed dates."""
    today = today or date.today()
    try:
        with open(PROVENANCE_SOURCES_PATH, encoding="utf-8") as f:
            registry = yaml.safe_load(f) or []
    except Exception:
        registry = []
    if not isinstance(registry, list):
        registry = []
    return check_registry_ages(registry, today=today) + check_capability_yaml_ages(today=today)


def _frozen_snapshots_for(
    entries: Iterable[object], location: str, today: date
) -> list[FrozenSnapshot]:
    frozen: list[FrozenSnapshot] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        sid = entry.get("id")
        if not isinstance(sid, str) or not sid:
            continue
        accessed = _parse_accessed(entry.get("accessed"))
        marker = _valid_frozen_marker(entry, accessed, today)
        if marker is None or accessed is None:
            continue
        frozen.append(
            FrozenSnapshot(
                source_id=sid,
                version=marker["version"],
                accessed=accessed.isoformat(),
                since=marker["since"],
                reason=marker["reason"],
                review_when=marker["review_when"],
                location=location,
            )
        )
    return frozen


def find_frozen_snapshots(*, today: date | None = None) -> list[FrozenSnapshot]:
    """Scan registry + capability YAML for valid frozen snapshots."""
    today = today or date.today()
    try:
        with open(PROVENANCE_SOURCES_PATH, encoding="utf-8") as f:
            registry = yaml.safe_load(f) or []
    except Exception:
        registry = []
    if not isinstance(registry, list):
        registry = []
    try:
        with open(CAPABILITY_PATH, encoding="utf-8") as f:
            doc = yaml.safe_load(f)
    except Exception:
        doc = None
    cap_sources = doc.get("sources") if isinstance(doc, dict) else None
    if not isinstance(cap_sources, list):
        cap_sources = []
    return _frozen_snapshots_for(
        registry, "data/provenance/sources.yaml", today
    ) + _frozen_snapshots_for(cap_sources, _rel(CAPABILITY_PATH), today)


def main() -> int:
    stale = find_stale_static_sources()
    frozen = find_frozen_snapshots()
    if not stale:
        print("static source ages: OK")
    else:
        print("static source ages: STALE")
        for item in stale:
            print(
                f"  - {item.source_id} accessed={item.accessed} "
                f"age={item.age_days}d max={item.max_age_days}d @ {item.location}"
            )
    print("frozen snapshots (not age-checked):")
    for item in frozen:
        print(
            f"  - {item.source_id} version={item.version} accessed={item.accessed} "
            f"since={item.since} review_when={item.review_when} @ {item.location}"
        )
    return 1 if stale else 0


if __name__ == "__main__":
    raise SystemExit(main())
