# pipeline/ — Python data pipeline

Static-first: each module is a plain script/function set, run by CI to produce
committed JSON in `data/output/`. Energy values use the ML.ENERGY evidence basis
and total-parameter fallback classes; `pipeline.energy_evidence` validates the
derived table from `data/energy/evidence.yaml`. `pipeline.regenerate` replays
committed snapshots offline after the input tree is clean.

| Module | Phase | Responsibility |
|---|---|---|
| `fetch_openrouter.py` | 1 | Authenticated pull of `rankings-daily`; store dated raw records under `data/raw/` (SQLite or parquet); handle the `other` aggregate row; `backfill(start, end)`; respect rate limits (≤30/min, ≤500/day); record the attribution string. Key from env, never logged. |
| `energy_evidence.py` | 0.11.0 | Validate/rebuild `data/energy/intensity.yaml` from pinned ML.ENERGY evidence and total-parameter class rules. |
| `estimate.py` / `energy.py` | current | Map model rows to benchmark-derived or total-parameter class energy bands, then apply prefill and PUE. |
| `electricity.py` | 3 | Electricity Maps client (live gCO₂/kWh + renewable %) with caching and graceful fallback to `data/grid_fallback_factors.yaml`; record which source was used per row. |
| `estimate_carbon.py` | 3 | `Wh × PUE × gCO₂/kWh -> gCO₂{min,max}` + scenarios (location, green-X%, best-region, market-based 100%). |
| `build_outputs.py` | 4 | Assemble `output/latest.json` + `output/timeseries.json`: per-model tokens/Wh/CO₂(+range)/efficiency/open-closed/origin/provider/region/renewable%/scenarios, plus ecosystem aggregates. |

Tests for the whole chain live in `tests/` (conversion guards are mandatory).
The Phase-0 prover (`scratch/prove_math.py`, since removed) is the throwaway predecessor to
`estimate_energy.py` + `estimate_carbon.py`.
