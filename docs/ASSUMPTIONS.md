# docs/ASSUMPTIONS.md

Every number this project relies on lives here with a source, a value/range, and an uncertainty note. **When you introduce any new constant, coefficient, ratio, or region factor, add an entry in the same commit.** This file is the backbone of the methodology chapter / thesis.

Each entry: `ID · statement · value(range) · source · uncertainty · where used · last reviewed`.

**Machine-enforced since Phase 6G:** every number in `data/**/*.yaml` must carry a `source_id`
that resolves to an entry in `data/provenance/sources.yaml`, checked by
`python -m pipeline.provenance` in CI and pytest. The IDs in this file are the human-readable
companions of those registry entries — keep the two in step when adding a constant.

---

## A — Modeling assumptions

### A1 — Model subset (MVP)
Start with OpenRouter top-list **open** models plus **closed** models. Energy comes from a direct ML.ENERGY benchmark measurement (`ml_energy`, six models in `data/energy/evidence.yaml`) where one exists, otherwise from a total-parameter class estimate (`parameter_class_fallback`). Listed in `model_crosswalk.yaml`. Expanded in later phases. `energy_source` records which applies; `energy_measured_fraction` is a historical field name (see methodology §4a). Models without a direct measurement remain on `parameter_class_fallback`. *Uncertainty:* coverage is partial; `totals.modeled_traffic_fraction` reports how much of the day's traffic is actually modeled.
### A2 — Input:output token ratio
`rankings-daily` returns **combined** prompt+completion tokens; inference energy scales mainly with **output** tokens. Default split **80:20 (input:output)** → `est_output_tokens = total_tokens × 0.20`.
- *Status:* first verify whether the API exposes a completion-only field; if so, use it and retire this assumption.
- *Source:* default informed by OpenRouter's published usage study (refine with their reported ratios). *Uncertainty:* high; treat as a sensitivity-analysis axis in the methodology. *Where used:* `pipeline/tokens.py`.

### A3 — Data-center region per model
One assumed region per provider (`closed_models.yaml`), used to fetch grid intensity. *Source:* public provider/cloud disclosures + reasonable inference. *Uncertainty:* high for closed providers (location undisclosed). Flag rows with `CLOSED_MODEL_ASSUMED`.

### A4 — Power Usage Effectiveness (PUE)  *(revised v0.2: now a band, not a point)*
PUE is applied as a **Range `{low 1.1, mid 1.25, high 1.56}`**, not a flat scalar, because OpenRouter routes to a *mix* of hyperscaler and non-hyperscaler backends and a single facility PUE is unknowable per request.
- *Values:* low **1.1** (Google/hyperscaler fleet reporting); mid **1.25** (typical modern facility); high **1.56** (Uptime Institute Global Data Center Survey 2024 industry average, flat for 5 consecutive years).
- *Source:* Uptime Institute Global Data Center Survey 2024; Google environmental/PUE reporting. *Uncertainty:* real fleet PUE 1.1–1.6+. A known provider PUE (from `closed_models.yaml`) centres the band's mid; low/high keep the global bounds. *Where used:* `methodology_factors.yaml` `pue`; `estimate.py`; `carbon.co2_kg` (accepts a Range). *Last reviewed:* 2026-06-16.

### E-PREFILL — Input (prefill) token energy
Inference energy depends on **both** input and output tokens. The prefill phase
(processing the prompt) is **compute-bound and parallel** (high hardware
utilisation), so per token it is *cheaper* than the memory-bandwidth-bound decode
phase — but **not zero**.
- *Value:* `wh_per_input_token = alpha × wh_per_output_token`, with **alpha = {low 0.1, mid 0.2, high 0.3}**. `input_tokens = total − est_output_tokens`.
- *Source:* prefill/decode energy decomposition in LLM-inference energy studies — arXiv:2507.11417 (Quantifying Energy & Carbon of LLM Inference via Simulations); TokenPowerBench arXiv:2512.03024. DeepSeek's official disclosure (E-FLEET-DEEPSEEK) implies 0.20 in node time, including 56% cache hits — a time proxy, not an energy measurement. *Uncertainty:* very high (no public per-model prefill:decode energy split).
- *Limits:* the ML.ENERGY per-output-token energy already includes its own prompts, so applying this factor double counts somewhat (biased high; size unknown). Treat alpha as a sensitivity axis. *Where used:* `methodology_factors.yaml` `prefill_alpha`; `tokens.input_tokens`; energy chain. *Last reviewed:* 2026-12-24.
---

## E — Energy intensity (Wh per output token)

Status (checked 2026-12-24): methodology 0.11.0 replaces the old project-estimate basis. Energy per output token is now derived from the ML.ENERGY benchmark (measured GPU energy on H100/B200 with vLLM across many concurrency levels; arXiv:2601.22076, arXiv:2505.06371), pinned to leaderboard commit 2bdd007. AI Energy Score is no longer used for values: it uses a fixed single request with 10 output tokens and has inconsistent rows for models over 80 GB. "Measured" means measured in a benchmark environment, not at the provider.

**Source-age policy:** the E-MLENERGY-MEASURED and E-CLASS-T-\* sources are checked every 90 days; papers have no age limit.

**Licence:** ML.ENERGY leaderboard files carry no redistribution licence, so this repository holds only derived values, links, checksums and fetch steps — never the original leaderboard files. Hand-maintained derived values and pinned sources live in `data/energy/evidence.yaml`; `data/energy/intensity.yaml` is generated by `python -m pipeline.energy_evidence --write` (`--fetch DIR` downloads the pinned originals, checks sha256 and recomputes).

These feed `data/energy/intensity.yaml`. Each model/class entry must cite how its Wh/output-token range was derived. Values below are **whole-server IT energy including the server overhead factor, before PUE**.

### E-MLENERGY-MEASURED (methodology 0.11.0)
- **E-MLENERGY-MEASURED** — Direct benchmark Wh per output token for six models only: gpt-oss-20b, gpt-oss-120b, Qwen3-235B-A22B, Qwen3-Coder-480B, Gemma 3 27B, Llama 3.1 8B. These carry `energy_source: ml_energy`; everything else is a class estimate (`parameter_class_fallback`). *Derivation:* per model, **mid** = most efficient configuration whose median inter-token latency is ≤ 50 ms, median over GPU types; **low** = most efficient at ≤ 100 ms; **high** = least efficient configuration with maximum batch setting ≤ 8 (stands in for low utilisation). The selected GPU energy per output token becomes `wh_per_output_token = GPU J per output token / 3600 × overhead_factor` (E-OVERHEAD-GOOGLE), computed once in `pipeline.energy_evidence`. *Source:* ML.ENERGY Leaderboard (pinned commit 2bdd007; arXiv:2601.22076, arXiv:2505.06371). *Limits:* "measured" means measured in the benchmark environment (H100/B200, vLLM), **not at the provider**. On 2026-12-22 none of the 50 published models has a direct measurement. *Where used:* `data/energy/evidence.yaml` → generated `data/energy/intensity.yaml`; model rows. *Last reviewed:* 2026-12-24.

### E-CLASS-T-SMALL (methodology 0.11.0)
- **E-CLASS-T-SMALL** — 0.0000126 / 0.0000571 / 0.000753 Wh per output token (whole-server IT energy incl. server overhead factor, before PUE) for models with **≤ 40B total** parameters (11 families). *Derivation:* families grouped by **total** parameters, not active parameters; the class mid is the median of family values, and low/high are the extremes of families — an **envelope, not a confidence interval**. Family values use the same per-model rule as E-MLENERGY-MEASURED. *Source:* ML.ENERGY Leaderboard (pinned commit 2bdd007; arXiv:2601.22076, arXiv:2505.06371). *Limits:* class band, not a per-model measurement; benchmark hardware/software (H100/B200, vLLM) and the ≤50 ms / ≤100 ms / batch≤8 selections are proxies for production. *Where used:* `data/energy/intensity.yaml` `parameter_class_fallback` (`min_total_params_b` 0, `max_total_params_b` 40). *Last reviewed:* 2026-12-24.

### E-CLASS-T-MID (methodology 0.11.0)
- **E-CLASS-T-MID** — 0.0000174 / 0.000184 / 0.00230 Wh per output token (whole-server IT energy incl. server overhead factor, before PUE) for models with **40–200B total** parameters (3 families). *Derivation:* same total-parameter family rule as E-CLASS-T-SMALL; mid = median of families, low/high = extremes (envelope, not confidence interval). *Source:* ML.ENERGY Leaderboard (pinned commit 2bdd007; arXiv:2601.22076, arXiv:2505.06371). *Limits:* class band, small family count (3), benchmark environment not production. *Where used:* `data/energy/intensity.yaml` `parameter_class_fallback` (`min_total_params_b` 40, `max_total_params_b` 200). *Last reviewed:* 2026-12-24.

### E-CLASS-T-LARGE (methodology 0.11.0)
- **E-CLASS-T-LARGE** — 0.0000953 / 0.000571 / 0.0150 Wh per output token (whole-server IT energy incl. server overhead factor, before PUE) for models with **> 200B total** parameters (5 families). *Derivation:* same total-parameter family rule as E-CLASS-T-SMALL; mid = median of families, low/high = extremes (envelope, not confidence interval). Undisclosed model size is assigned to this class by assumption with flag `UNKNOWN_SIZE_ASSUMED_LARGE`. *Source:* ML.ENERGY Leaderboard (pinned commit 2bdd007; arXiv:2601.22076, arXiv:2505.06371). *Limits:* class band, not a per-model measurement; the cross-check in E-FLEET-DEEPSEEK suggests the mid may still be high for highly optimised providers; the class rule was changed from active to total parameters because the 15–30B-active traffic (all MoE, at least 320B total) did not match its references (which included a 27B dense model), and the result depends strongly on this choice (about 2,717 t versus 6,518 t headline CO₂ on 2026-12-22). *Where used:* `data/energy/intensity.yaml` `parameter_class_fallback` (`min_total_params_b` 200; open upper bound); default for unknown size and `sensitivity.json` default choice `energy_unknown_size`. *Last reviewed:* 2026-12-24.

### E-OVERHEAD-GOOGLE (methodology 0.11.0)
- **E-OVERHEAD-GOOGLE** — Server overhead factor **1.43 (low)** and **1.57 (mid, high)**, applied once to GPU energy per output token in `pipeline.energy_evidence` as `Wh = GPU J per output token / 3600 × overhead_factor`, before PUE. Low covers accelerator + CPU/DRAM; mid/high add idle machines. *Source:* Google, arXiv:2508.15734 Table 1: 0.14 accelerator, 0.06 CPU+DRAM, 0.02 idle; a separate 0.02 data-centre overhead is PUE and is **not included**, because the pipeline applies PUE itself (A4). Replaces the separate idle term. *Limits:* Google's fleet ratio; applying it to other providers is an assumption. *Where used:* `data/energy/evidence.yaml` and `pipeline.energy_evidence`; the resulting `wh_per_output_token` values already include it, and the pipeline does not apply the factor again. *Last reviewed:* 2026-12-24.

### E-FLEET-DEEPSEEK (methodology 0.11.0)
- **E-FLEET-DEEPSEEK** — DeepSeek fleet disclosure used as a prefill input and cross-check. DeepSeek averages **226.75 nodes**, serving **168B output and 608B input tokens per day**; its official disclosure implies a prefill factor of **0.20 in node time**, including **56% cache hits** — a time proxy, not an energy measurement (E-PREFILL). *Cross-check:* if a node draws no more than **10.2 kW** (assumption), the fleet is at most about **1.19 J per output token including prompts**. The arithmetic is **0.000571 Wh = 2.06 J** for the LARGE mid, plus **0.2 × 608/168 × 2.06 = 1.49 J** of prompts, or **3.55 J** total — about **3×** the 1.19 J bound. *Limits:* 10.2 kW per node is an assumed upper bound; node time is not energy; single-provider fleet average. The new value may still be high for highly optimised providers. *Where used:* E-PREFILL sanity check and E-CLASS-T-LARGE cross-check. *Last reviewed:* 2026-12-24.

## R — Dynamic regime / batching / prompt-length (P6)
P6 introduces a tunable regime multiplier (replacing fixed Wh/token assumption) to capture batch size, utilisation, KV-cache pressure and prefill/decode nonlinearity that a static per-output-token figure ignores. The existing prefill_alpha (E-PREFILL) is now one axis inside broader regime.

- **R-REGIME-\*** — Six discrete regime bands (short/medium/long prompt × high/low batch). Each is a {low,mid,high} multiplier on the reference per-output-token energy from intensity (reference ≈ medium-prompt + high-batch/utilisation). Applied in `energy_kwh(regime_multiplier=...)` (Range multiply, end-to-end) and in web `scenario.ts` what-if math. *Source:* synthesis anchored to Jegham et al. (arXiv:2505.09598: long-prompt workloads reach ~29 Wh/query vs short ~0.42 Wh across >30 models) + prefill/decode asymmetry (arXiv:2507.11417 Quantifying Energy & Carbon...; TokenPowerBench arXiv:2512.03024) + utilisation observations from inference benchmarking. Multipliers set conservatively so scaled query energy remains inside / approaches published extremes without fabrication. *Monotonicity (required):* strictly longer prompt class or lower batch class produces higher multiplier band (no overlap inversion). *Uncertainty:* very high (workload-dependent; not per-model). *Where used:* `data/assumptions/regime_factors.yaml`; `pipeline/energy.py`; `web/src/lib/scenario.ts` + `scenario.test.ts`; WhatIfSimulator regime/prompt sliders. *Last reviewed:* 2026-06-16.

### R-REGIME-SHORT-HIGH
- short prompt (small input, light KV/prefill) + high batch (good amortisation, high util) → multiplier near or below 1.0 (slightly better than reference benchmark mix). R-REGIME-SHORT-HIGH.

### R-REGIME-SHORT-LOW / MED-LOW / LONG-HIGH / LONG-LOW
- Progressive increase: low batch raises cost via utilisation drop; long prompt raises via KV-cache residency + prefill share (input/output ratio nonlinearity). LONG-LOW is highest (worst-case low-util long-context). See regime_factors.yaml for exact bands; all R-* entries in sources.yaml.

---

## C — Physical / grid constants (seeded from Phase 0; keep citing)

- **C-ENERGY-LUCCIONI** — Per-query / per-token inference energy reference figures. *Source:* Luccioni et al., 2024 (inference energy benchmarking). *Where used:* energy intensity sanity checks.
- **C-ENERGY-DEVRIES** — AI/data-center energy demand framing. *Source:* de Vries, 2023. *Where used:* magnitude sanity checks, methodology context.
- **C-PUE** — see A4 (Google / Uptime).
- **C-GRID-EGRID** — US grid emission factors. *Source:* EPA eGRID2022. *Where used:* `annual_factors.yaml` US regions; Phase 0 grid constant.
- **C-GRID-US-EAST-380** (Phase 2 seed) — 380 gCO₂eq/kWh annual for "us-east" region key. *Source:* EPA eGRID2022 (U.S. average output emission rate). *Uncertainty:* annual average; real-time varies ~150-700+ depending on hour/fuel mix; live EM preferred when available. *Where used:* annual_factors.yaml us-east; grid fallback path; test fixtures. *Last reviewed:* 2026-06-15.
- **C-GRID-EUROPE-WEST-230** (Phase 2 seed) — 230 gCO₂eq/kWh for "europe-west". *Source:* Ember 2024 Europe West annual. *Uncertainty:* annual; hourly swings larger in winter. *Where used:* annual_factors.yaml; europe-west models. *Last reviewed:* 2026-06-15.
- **C-GRID-CN-NORTH-537** (Phase 2 seed, SUPERSEDED 2026-06-18) — formerly 537 gCO₂eq/kWh on a single "cn-north" key sourced to Ember 2023 China national. Replaced by **C-GRID-MEE-2022** because (a) the figure was actually the national average mislabelled as North China, and (b) Chinese AI data centres serve from very different regional grids. Kept as a historical id; no longer referenced by data.
- **C-GRID-MEE-2022** (2026-06-18) — official 2022 regional + national grid CO₂ factors from 生态环境部 + 国家统计局 公告2024年第33号 (gCO₂eq/kWh): **华北/cn-north 678, 华东/cn-east 562, 华中/cn-central 540, 东北/cn-northeast 556, 西北/cn-northwest 586, 南方/cn-south 387, 西南/cn-southwest 227, 全国/cn-national 537**. *Why regional:* China's grid carbon varies ~3× across regions (coal-heavy 华北 vs hydro-rich 西南); a single national number both mislabels North China and ignores that real serving regions differ. *Provider→region mapping (best public info):* DeepSeek/Kimi/Zhipu/Qwen/Xiaomi → cn-north (Beijing / Inner Mongolia hubs); MiniMax/StepFun → cn-east (Shanghai); Tencent → cn-north (conservative, exact routing undisclosed). DeepSeek also operates a Hainan subsea DC (cn-south) not yet split out. *Uncertainty:* high — serving-region attribution is inferred, not confirmed; covered by grid-intensity sensitivity sweep. *Where used:* annual_factors.yaml all CN regions; crosswalk assumed_region. *Last reviewed:* 2026-06-18.
- **C-GRID-EU-27-242** (Phase 2 seed) — 242 gCO₂eq/kWh for "eu-27". *Source:* Ember 2023 EU-27 annual. *Uncertainty:* annual aggregate; actual serving zone (DE/FR/NL) can be much lower. *Where used:* annual_factors.yaml as possible fallback. *Last reviewed:* 2026-06-15.
- **C-GRID-DEFAULT-400** (Phase 2 seed) — 400 gCO₂eq/kWh conservative composite. *Source:* round order-of-magnitude composite informed by Ember global 2023 mix of the seeded US/EU/CN factors (not a single official stat). *Uncertainty:* very high; only used if region key absent from annual_factors table. *Where used:* annual_factors.yaml "default" entry; grid.py last-resort path. *Last reviewed:* 2026-06-15.
- **C-GRID-UNMAPPED-ANNUAL** (methodology 0.10.0) — Annual regional envelope for an undisclosed serving location. *Value:* low = min(all named regions), high = max(all named regions), mid = default. *Why:* unmapped/assumed locations cannot borrow a live reading for a default region, as their true region is unknown. *Where used:* grid.py unmapped_annual_intensity fallback. *Last reviewed:* 2026-09-30.
- **C-GRID-\*** — Additional regions (e.g., Ember / IEA for EU/Asia) added as `annual_factors.yaml` grows. Prefer Electricity Maps live; these are the documented fallback.
- **C-GRID-EM-ZONES** (Phase 7) — Mapping from internal region keys to Electricity Maps **zone codes** for the live query, stored as `electricitymaps_zone` per region in `annual_factors.yaml`: `us-east → US-MIDA-PJM` (PJM Interconnection, Mid-Atlantic/eastern-US DC hub), `europe-west → IE` (Ireland, dominant western-EU cloud region), `cn-north → CN` (China aggregate). *Why:* internal keys like "us-east" are **not** valid EM zones, so the previous live query always 4xx'd and silently degraded to the annual factor. Regions with no representative single zone (e.g. the `eu-27` bloc, `default`) carry no mapping → live is skipped and the annual factor is used. *Uncertainty:* representative-zone choice introduces location uncertainty (a single zone stands in for a region); covered by the grid-intensity sensitivity sweep. *Where used:* `grid.em_zone_for_region` / `grid.carbon_intensity` live path. *Last reviewed:* 2026-06-16.

### C-EMBODIED — Embodied (manufacturing) carbon  *(new v0.2)*
v0.1 reported **operational** carbon only. v0.2 adds an **amortised embodied** term
(hardware manufacturing, the LCA component of hardware production).
- *Value:* `co2_embodied = co2_operational × embodied_ratio`, with **embodied_ratio = {low 0.28, mid 0.39, high 0.54}**. Derived from literature putting embodied at **~22–35 % of *total* LLM carbon**, converted to a fraction of operational via `share/(1−share)` (22 %→0.28, 28 %→0.39, 35 %→0.54). `co2_total = operational + embodied`.
- *Source:* BLOOM LCA (~22 % embodied, Luccioni et al.); CarbonScaling arXiv:2508.06524; aging-aware embodied-amortisation arXiv:2501.15829. *Uncertainty:* high; embodied scaling with operational energy is a documented proxy for hardware-hours, not a measured per-model value.
- *Caveat:* embodied carbon is a fixed ratio of operational CO₂, so it falls when operational CO₂ falls. Hardware does not become cheaper to make, so that fall is probably an artefact of the ratio proxy. Water scales with energy.
- *Where used:* `methodology_factors.yaml` `embodied_ratio`; `carbon.embodied_co2_kg` / `carbon.total_lca_co2_kg`; emitted as `co2_kg_embodied` + `co2_kg_total`. *Last reviewed:* 2026-12-24.

---

## W — Water footprint  *(new v0.2)*

### W-WATER — On-site + off-site water split
v0.1 used a flat **1.5 L/kWh** WUE that conflated and undercounted off-site water.
v0.2 splits the footprint, both scaling with **facility** energy (IT × PUE):
`water_L = facility_energy_kWh × (onsite_WUE + offsite_EWIF)`.
- *Values:* **on-site WUE {0.3, 0.9, 1.8} L/kWh** (data-centre cooling evaporation) + **off-site EWIF {2.0, 3.14, 4.35} L/kWh** (water evaporated generating the electricity; US mean 3.14).
- *Source:* Li et al., *"Making AI Less Thirsty"* (arXiv:2304.03271 / CACM 2025); EWIF US power-generation water factors therein. *Uncertainty:* high; WUE varies spatially/temporally and by cooling tech. *Where used:* `methodology_factors.yaml` `water`; `water.water_liters`; emitted as `water_liters` (+ representative `wue`). *Last reviewed:* 2026-06-16.

---

## DC — Closed-model data-center assumptions (Phase 2)

These feed `data/assumptions/closed_models.yaml`. Every closed model row receives the `CLOSED_MODEL_ASSUMED` flag. Region + PUE are the dominant drivers of variance for opaque providers.

- **DC-OPENAI** (Phase 2 seed) — provider "openai", assumed_region "us-east", pue 1.2, cloud "azure", GPU H100 (representative). *Source:* public Azure region usage disclosures for OpenAI workloads + hyperscaler PUE reporting (Google 1.10 fleet; we use 1.2 conservative). *Uncertainty:* location undisclosed per request; actual serving region may be US-West, EU, or Asia depending on customer latency. *Where used:* closed_models.yaml; estimate.py pue override + region for gpt-4o. *Last reviewed:* 2026-06-15.
- **DC-ANTHROPIC** (Phase 2 seed) — provider "anthropic", assumed_region "us-east", pue 1.2, cloud "aws". *Source:* Anthropic AWS Bedrock / direct inference partnerships; conservative East-coast placement. *Uncertainty:* high (no public per-model DC map). *Where used:* closed_models.yaml for claude-3.5-sonnet. *Last reviewed:* 2026-06-15.
- **DC-GOOGLE** (Phase 2 seed) — provider "google", assumed_region "us-east", pue 1.25, cloud "google". *Source:* Google Cloud US regions for Gemini; Google publishes strong fleet PUE (~1.10) but we apply 1.25 to bound older/partner capacity. *Uncertainty:* high. *Where used:* closed_models.yaml for gemini-1.5-flash. *Last reviewed:* 2026-06-15.

### DC-TENCENT (Phase 3 expansion)
- **DC-TENCENT** — provider "tencent", assumed_region "cn-north", pue 1.3, cloud "tencent_cloud". *Source:* Public Tencent Cloud / Chinese provider DC characteristics; PUE 1.3 for non-hyperscaler CN cooling efficiency (A4). *Uncertainty:* high (undisclosed exact locations and workload routing). *Where used:* closed_models.yaml. *Last reviewed:* 2026-06-15.

### DC-STEPFUN (Phase 3 expansion)
- **DC-STEPFUN** — provider "stepfun", assumed_region "cn-north", pue 1.3, cloud "unknown". *Source:* Limited public disclosures for StepFun (CN AI provider); conservative PUE 1.3 applied per CN non-hyperscaler guidance. *Uncertainty:* very high. *Where used:* closed_models.yaml. *Last reviewed:* 2026-06-15.

### DC-OPENROUTER (Phase 3 expansion)
- **DC-OPENROUTER** — provider "openrouter", assumed_region "us-east", pue 1.2, cloud "unknown". *Source:* OpenRouter acts as inference router/gateway; underlying capacity typically US hyperscaler or partner; default PUE per A4. *Uncertainty:* high (multi-provider backend, customer-selected). *Where used:* closed_models.yaml. *Last reviewed:* 2026-06-15.

### DC-MOONSHOTAI (Phase 3 expansion)
- **DC-MOONSHOTAI** — provider "moonshotai", assumed_region "cn-north", pue 1.3, cloud "unknown". *Source:* Moonshot AI (CN); sparse public DC / region data; PUE 1.3 for CN provider. *Uncertainty:* high. *Where used:* closed_models.yaml. *Last reviewed:* 2026-06-15.

### DC-ZAI (Phase 3 expansion)
- **DC-ZAI** — provider "z-ai", assumed_region "cn-north", pue 1.3, cloud "unknown". *Source:* Zhipu AI (GLM family, CN); PUE 1.3 conservative for CN lab-scale / regional provider cooling. *Uncertainty:* high. *Where used:* closed_models.yaml. *Last reviewed:* 2026-06-15.

---

## V — Vendor Renewable Claims

- **V-GOOGLE** — 100% annual renewable match. *Source:* Google Environmental Report (since 2017). *Uncertainty:* low (for annual matching, but does not imply 24/7 CFE). *Where used:* vendor_claims.yaml.
- **V-OPENAI** — 100% annual renewable match. *Source:* Microsoft Azure Environmental Sustainability Report (matched since 2014). *Uncertainty:* low. *Where used:* vendor_claims.yaml.
- **V-ANTHROPIC** — 100% annual renewable match. *Source:* Assumed based on hosting via Google Cloud and AWS, both of which claim 100% renewable matching. *Uncertainty:* medium (assumes all inference infrastructure is covered by host claims). *Where used:* vendor_claims.yaml.
- **V-META** — 100% annual renewable match. *Source:* Meta Sustainability Report (matched since 2020). *Uncertainty:* low. *Where used:* vendor_claims.yaml.

### C-MARKET-RESIDUAL — Market-based residual floor *(Phase 7)*
- **C-MARKET-RESIDUAL** — `market_factor = max(market_residual_floor, 1 − match%/100)` with **market_residual_floor = 0.10**. A vendor's **100 % annual** renewable match would otherwise drive market-based (Scope 2) CO₂ to exactly **0** — a false-precision zero forbidden by the project's "no silent zeros" rule. Annual matching is **not** 24/7 carbon-free: hourly generation/consumption mismatch leaves real residual emissions (Google reported ~64 % global 24/7 CFE in 2023 **despite** 100 % annual matching). 0.10 is a **conservative lower bound** on residual (actual is likely higher); rows where the floor binds are flagged **MARKET_RESIDUAL_FLOOR**. *Uncertainty:* high (single global floor; per-provider hourly profiles vary). *Where used:* `methodology_factors.yaml` `market_residual_floor`; `estimate.py` market step; `data/provenance/sources.yaml#C-MARKET-RESIDUAL`. *Last reviewed:* 2026-06-16.

### C-AGG-CORRELATION — Aggregation of uncertainty *(Phase 7)*
- **C-AGG-CORRELATION** — Per-model `{low,mid,high}` ranges are summed to ecosystem totals two ways. **`totals.co2_kg`** (headline) sums endpoints linearly (low+low, high+high) — the conservative **perfect-correlation envelope**, justified because the dominant uncertainties (PUE band, energy-class intensity, grid factor) are *shared systematic* assumptions applied identically to every model, so their errors add coherently. **`totals.co2_kg_independent`** combines the half-widths in **quadrature** (√Σ of squares), the narrower band that would apply if per-model errors were statistically *independent* and partially cancelled. Reality lies between the two; the headline uses the conservative `co2_kg`. *Where used:* `output._sum_co2` / `output._sum_co2_independent`; `totals.co2_kg` + `totals.co2_kg_independent`. *Last reviewed:* 2026-06-16.

---

## L — Licensing / scope notes

- **L-EM-FREE** — Electricity Maps free tier is **non-commercial**. Decision for public deployment (academic/non-commercial use vs. academic access vs. annual-factor-heavy mode) is recorded in `methodology.md` and `README.md` before going live (Phase 5).
- **L-OR-CITATION** — OpenRouter requires the citation string in any republished figure (see ENGINEERING_STANDARDS §6).
- **L-TOKENIZER** — Token counts come from each provider's own tokenizer and are **not directly comparable** across rows; note this wherever cross-model token sums appear.

---

*Maintenance:* review the dated entries when refreshing data or before submitting the thesis. Stale grid factors and energy coefficients are the most likely to drift.

---

## A6 — Alternative assumption sets (Phase 6I only)

`data/assumptions/alt_assumption_sets.yaml` supplies the defensible variants passed exclusively to `pipeline.fairness.rank_stability` (via `build_output`). These quantify leaderboard robustness on the two boards (total CO₂; CO₂ per output token) when we vary:

- A2 input:output split (70:30 vs documented 80:20)
- A4 PUE (1.1 and 1.5 scalars vs the band)
- region grid factor ("best" = lowest seeded annual, europe-west 230 g, vs each model's assumed region)

Each numeric leaf carries a `source_id` that resolves in `sources.yaml` (A2, A4, C-GRID-EUROPE-WEST-230). The sets never affect primary published estimates or the core chain; they exist only for the `totals.fairness.rank_stability` companion (and the unweighted aggregate view). See `specs/phase-6i-fairness-and-boundary.md` (Tasks 3/4/6) and `DATA_SCHEMAS.md` §1.

Values + sources (reused; no new magic):
- "70:30" → A2
- PUE 1.1 / 1.5 → A4
- grid_gco2 230 → C-GRID-EUROPE-WEST-230

Last reviewed: 2026-06-16.
