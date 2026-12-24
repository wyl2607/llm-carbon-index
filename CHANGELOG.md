# Changelog

[English](CHANGELOG.md) | [中文](CHANGELOG_zh.md) | [Deutsch](CHANGELOG_de.md)

All notable changes to this project are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added
- `sensitivity.json` now carries `headline_co2_kg_mid` and `default_choices`, showing the share of the headline CO₂ mid that rests on the `E-CLASS-GAP` energy band and the unmapped-grid default, and the headline mid under each alternative (#149).
- The Overview and Methodology pages show a "Defaults behind the headline" note with the share and sensitivity of both defaults (#149).
### Changed
- Energy values in `data/energy/intensity.yaml` are described as this project's estimates, not benchmark measurements across docs, provenance and the web UI; data field names (`energy_measured_fraction`, `models_measured`, tier `measured`) and registry titles stay unchanged for compatibility.
- Input lists (crosswalk, closed models, vendor claims) and the market residual floor now fail closed instead of silently falling back to empty/default values (#149).
- The `Q-AAII-V41` capability snapshot (Artificial Analysis Intelligence Index v4.3.2) is marked `frozen` since 2026-12-23 in `data/provenance/sources.yaml` and `data/model_capability.yaml`, because AA moved to v5.1 and no longer publishes scores for these models; the freshness gate still alarms for every `E-*` source, and the frontier page shows a frozen-snapshot note (#285).
- No published number changes.

## [0.10.0] - 2026-09-30 (Energy band gap & unmapped grid fallback)
### Changed
- **New `E-CLASS-GAP` fallback band for 15 < active params ≤ 30B** (0.0005 / 0.00245 / 0.012 Wh per output token), bracketed by the SMALL and LARGE classes; bands now carry `min_active_params_b`. Previously 16B/18B-active models fell into E-CLASS-LARGE, which is sourced for 30–100B (#149).
- **Unmapped slugs use a wide annual grid factor** (`C-GRID-UNMAPPED-ANNUAL`) spanning all named regions instead of defaulting to US-East live. Unmapped models receive `ASSUMED_REGION` and `CLOSED_MODEL_ASSUMED` flags, and their traffic is excluded from `grid_live_fraction` (#149).

## [0.9.2] - 2026-09-22 (Provenance refresh)
### Changed
- AI Energy Score sources (`E-*`) re-checked: `accessed` dates and locators updated in `data/provenance/sources.yaml`, *Last reviewed* in `docs/ASSUMPTIONS.md` (#139).
- No number changes. Published outputs embed `sources[]`, so all 88 goldens were rewritten for `sources[]` + `methodology_version` only.

## [0.9.1] - 2026-09-22 (Sourced coverage for four high-traffic models)
### Changed
- Crosswalk rows effective 2026-09-13 map `tencent/hy3` (295B total / 21B active → `E-CLASS-GAP`, CN annual grid), `z-ai/glm-5.2` and `z-ai/glm-5.3` (753B total, active params undisclosed → same conservative largest band as the old unknown fallback, but CN annual grid instead of the default US-East live factor), and `google/gemini-3.8-flash` (params undisclosed → same largest band, closed Google PUE). Each row cites a new provenance source.
- These four slugs were `UNMAPPED_SLUG`. On 2026-09-21 headline CO₂ mid **+2.6 %** (1.79e7 → 1.84e7 kg), low +2.0 %, high +3.9 %; mapped traffic fraction 0.707 → 0.786. Tier sizes 2 / 34 / 14 → 2 / 33 / 15.
- `validation.json` regenerated against that day. LIT-JEGHAM stays pass. LIT-GEMINI stays `flag`; closed-model PUE on Gemini 3.8 Flash (1.25 → 1.1) narrows that anchor's CO₂ band.
- 9 goldens (2026-09-13 through 2026-09-21) regenerated; the other 79 carry the version bump only.

## [0.9.0] - 2026-09-22 (Energy band for 15-30B active)
### Changed
- **New `E-CLASS-GAP` fallback band for 15 < active params ≤ 30B** (0.0005 / 0.00245 / 0.012 Wh per output token), bracketed by the SMALL and LARGE classes; bands now carry `min_active_params_b`. Previously 16B/18B-active models fell into E-CLASS-LARGE, which is sourced for 30–100B (#149).
- Effect on 2026-09-21: headline CO₂ mid **−22.8 %** (2.32e7 → 1.79e7 kg), low −33 %, high unchanged. LIT-JEGHAM moves from flag to pass.
- 17 goldens containing a 15–30B model regenerated; the other 71 carry the version bump only.

## [0.8.1] - 2026-09-22 (Audit fixes)
### Fixed
- **Indistinguishable tiers** now require every pair in a tier to overlap (`max(low) <= min(high)`). The old rule let one wide range bridge disjoint ones: the published series showed a single tier of 50 models; 2026-09-21 is now 8 / 40 / 2. All 88 goldens regenerated for `totals.tiers` + `methodology_version` only — every published number is unchanged.
- The regime multiplier scales dynamic energy only, not idle draw. A live Electricity Maps intensity of 0 g/kWh is used, not replaced by the annual factor. (Neither was on the published path.)
- The methodology factors file fails the run when it cannot be loaded; the code-side defaults are gone, and the published `assumptions` block is rendered from that file.
- Literature validation: a verified anchor must fall inside the CO₂ band as well as the Wh band, an anchor without `query_output_tokens` is skipped instead of scaled by 500, and the daily pipeline now regenerates `validation.json` (it had been frozen since 2026-06-16). LIT-GEMINI and LIT-JEGHAM now report `flag` — see #149.

## [0.8.0] - 2026-06-18 (Efficiency frontier & rightsizing)
### Added
- **Efficiency frontier & rightsizing**: new `pipeline/frontier.py` (`compute_frontier`, `annotate_models`, `compute_fleet_rightsizing`) ranks models on a capability × energy-intensity plane and estimates the *avoidable* fraction of operational CO₂ under a capability-matched substitution (region/grid/PUE held constant). Per-model fields `energy_wh_per_mtok`, `capability_index`, `capability_source_id`, `on_frontier`, `frontier_reference_slug`, `rightsizing_gap_pct`, `avoidable_co2_kg` + a top-level `fleet_rightsizing` headline block; new flags `ON_FRONTIER` / `FALLBACK_CAPABILITY` / `LOW_CONFIDENCE_GAP` / `NO_FRONTIER_REFERENCE`.
- **Capability axis data**: `data/model_capability.yaml` — a **cited, pinned snapshot** of the Artificial Analysis Intelligence Index v4.1 (source `Q-AAII-V41`, accessed 2026-06-19), keyed via a new `capability_key` in `data/model_crosswalk.yaml`. Each value transcribed from the public leaderboard at the model's maximum reasoning effort; no value estimated. The file is enforced by the provenance gate.
- **Efficiency-frontier view** (`web`): new `/frontier` page — a recharts capability × energy-intensity scatter (log Y) with the high-confidence frontier envelope, per-model hover (gap / avoidable CO₂ / reference), a `fleet_avoidable_pct` headline card with `{low,mid,high}` band, an include/exclude-low-confidence toggle, and the §8 scope caveats. Reads committed JSON only.
- `tests/test_frontier.py` (executable contract); `docs/methodology.md` §16; extended `schemas/output.schema.json`.
### Changed
- `avoidable_co2_kg.x = co2_kg.x × rightsizing_gap_pct.x` (unit-safe) supersedes the spec §5 token-based draft; `specs/efficiency-frontier.md` §5 reconciled.
- Capability snapshot replaced the Commit-1 placeholders with real cited values; `data/model_capability.yaml` added to `PROVENANCE_GATED_PATHS`; 2026-06-14 golden + manifest regenerated.
- `methodology_version` bumped `0.7.0` → `0.8.0`; 2026-06-14 golden + snapshot + manifest regenerated together (L4 rule).

## [0.7.0] - 2026-06-16 (vNext: accuracy & coverage)
### Added
- **Measured energy + idle (6J)**: pipeline now consumes AI Energy Score / EcoLogits measured intensities over fallback, plus an optional `E-IDLE` always-on term. `energy_measured_fraction` rises from 0.0 to ≈0.29 (3 of 50 models, token-weighted).
- **Ranking → tiering (6M)**: models with overlapping `{low,high}` CO₂ ranges are grouped into indistinguishable `totals.tiers`; tiers are the headline, exact ranks secondary.
- **Physical embodied estimator (6N)**: LLMCarbon-style `die_area × CPA × GPU_hours/lifetime/util` (`pipeline/embodied.py`) reported alongside the ratio proxy, with method spread.
- **Literature cross-validation (6P)**: `validate_literature.py` + `literature_anchors.yaml` → `validation.json`; BLOOM/Gemini pass, OpenAI 0.34 Wh report-only (blog), Jegham long-prompt flagged.
- **MoE-aware energy (6Q)**: parameter-class fallback keyed on `active_params_b` (not total).
- **Dynamic regime / batching (6O)**: sourced regime multiplier (`regime_factors.yaml`) + What-If prompt-length/batch sliders.
- **ESG / CSRD Scope-2 export (6R)**: `esg_export.json` + web download mapping location/market totals to GHG-Protocol Scope-2 dual reporting + ESRS-E1, with non-removable caveat.
- Full zh/de localization of the new tiering, regime, and ESG UI surfaces + methodology §14–§15.

## [0.6.1] - 2026-06-16 (Phase 7)
### Added
- Complete Chinese (zh) localization for the web dashboard.
- UI Readability enhancements (increased contrast for secondary text from `#717771` to `#9ba19b`).
- Plans for German (de) localization documented in `PLANS.md`.

## [0.6.0] - 2026-06-16 (Phase 6A-6L)
### Added
- **Uncertainty & Sensitivity Framework**: Formalized methodology for endpoint ranges (low/mid/high) and tracking the dominant uncertainty driver (e.g. `PUE_UNCERTAINTY`).
- **Reproducibility**: Daily snapshots with `manifest.json` checksums and golden-file `make verify` capability.
- **Fairness & Boundary Docs**: Explicit scope definition focusing on OpenRouter-visible traffic, preventing misrepresentation of global datacenter emissions.
- **UI Themes**: "Premium Dark ESG" aesthetic (modern, glass-morphism, emerald-green highlights) implemented.
- Dynamic `methodology_version` fetching and display in the web UI.

## [0.5.0] - 2026-06-15 (Phase 5)
### Added
- Thesis-grade `docs/methodology.md` detailing formulas, constants, and sources.
- GitHub Actions CI for daily data fetching and automated deployment to GitHub Pages.

## [0.4.0] - 2026-06-15 (Phase 4)
### Added
- Vite + React static frontend dashboard.
- `build_outputs.py` for aggregating pipeline output into `latest.json` and `timeseries.json`.

## [0.3.0] - 2026-06-15 (Phase 3)
### Added
- Grid carbon intensity integration (Electricity Maps and annual fallbacks).
- What-If Scenario Simulator for spatial workload shifting.

## [0.2.0] - 2026-06-15 (Phase 2)
### Added
- Energy estimation logic (`estimate_energy.py`) with fallback mechanisms based on model parameter classes.

## [0.1.0] - 2026-06-15 (Phase 1)
### Added
- Data ingestion pipeline (`fetch_openrouter.py`) targeting OpenRouter rankings.

## [0.0.1] - 2026-06-15 (Phase 0)
### Added
- Project scaffold, `PLAN.md`, `CLAUDE.md`, and initial structural constraints.
