[English](ASSUMPTIONS.md) | [中文](ASSUMPTIONS_zh.md) | [Deutsch](ASSUMPTIONS_de.md)

# docs/ASSUMPTIONS.md

Jede Zahl, auf die dieses Projekt angewiesen ist, lebt hier mit einer Quelle, einem Wert/Bereich und einer Unsicherheitsnotiz. **Wenn Sie eine neue Konstante, einen Koeffizienten, ein Verhältnis oder einen Regionsfaktor einführen, fügen Sie einen Eintrag im selben Commit hinzu.** Diese Datei ist das Rückgrat des Methodik-Kapitels / der Thesis.

Jeder Eintrag: `ID · Aussage · Wert(Bereich) · Quelle · Unsicherheit · wo verwendet · zuletzt geprüft`.

**Maschinell erzwungen seit Phase 6G:** Jede Zahl in `data/**/*.yaml` muss eine `source_id` tragen, die in `data/provenance/sources.yaml` aufgelöst werden kann, geprüft durch `python -m pipeline.provenance` in CI und pytest. Die IDs in dieser Datei sind die menschenlesbaren Begleiter dieser Registry-Einträge — halten Sie beide synchron, wenn Sie eine Konstante hinzufügen.

---

## A — Modellierungsannahmen

### A1 — Modell-Teilmenge (MVP)
Beginnen Sie mit OpenRouter-Top-Listen-**open** Modellen sowie **closed** Modellen. Die Energie stammt aus einer direkten ML.ENERGY-Benchmark-Messung (`ml_energy`, sechs Modelle in `data/energy/evidence.yaml`), wo eine solche vorliegt, sonst aus einer Parameterschätzung nach Gesamtparametern (`parameter_class_fallback`). Gelistet in `model_crosswalk.yaml`. Wird in späteren Phasen erweitert. `energy_source` hält fest, was gilt; `energy_measured_fraction` ist ein historischer Feldname (siehe Methodik §4a). Modelle ohne direkte Messung bleiben auf `parameter_class_fallback`. *Unsicherheit:* Abdeckung ist partiell; `totals.modeled_traffic_fraction` berichtet, wie viel des Tagesverkehrs tatsächlich modelliert wird.

### A2 — Input:Output-Token-Verhältnis
`rankings-daily` liefert **kombinierte** Prompt+Completion-Tokens; Inferenzenergie skaliert hauptsächlich mit **Output**-Tokens. Standardaufteilung **80:20 (Input:Output)** → `est_output_tokens = total_tokens × 0.20`.
- *Status:* Zuerst prüfen, ob die API ein Completion-only-Feld exponiert; falls ja, dieses verwenden und die Annahme aufgeben.
- *Quelle:* Standard basierend auf OpenRouter's veröffentlichter Nutzungsstudie (mit ihren berichteten Verhältnissen verfeinern). *Unsicherheit:* hoch; als Sensitivitätsanalyse-Achse in der Methodik behandeln. *Wo verwendet:* `pipeline/tokens.py`.

### A3 — Data-Center-Region pro Modell
Eine angenommene Region pro Provider (`closed_models.yaml`), um die Netzintensität abzurufen. *Quelle:* öffentliche Provider/Cloud-Offenlegungen + vernünftige Inferenz. *Unsicherheit:* hoch bei Closed-Providern (Standort nicht offengelegt). Zeilen mit `CLOSED_MODEL_ASSUMED` markieren.

### A4 — Power Usage Effectiveness (PUE)  *(überarbeitet v0.2: jetzt ein Band, kein Punkt)*
PUE wird als **Bereich `{low 1.1, mid 1.25, high 1.56}`** angewendet, nicht als flacher Skalar, weil OpenRouter zu einem *Mix* aus Hyperscaler- und Nicht-Hyperscaler-Backends routet und ein einzelnes Facility-PUE pro Request nicht bekannt ist.
- *Werte:* low **1.1** (Google/Hyperscaler-Flottenberichte); mid **1.25** (typische moderne Anlage); high **1.56** (Uptime Institute Global Data Center Survey 2024 Branchendurchschnitt, seit 5 Jahren flach).
- *Quelle:* Uptime Institute Global Data Center Survey 2024; Google Environmental/PUE-Berichte. *Unsicherheit:* reale Flotten-PUE 1.1–1.6+. Ein bekanntes Provider-PUE (aus `closed_models.yaml`) zentriert die Bandmitte; low/high halten die globalen Grenzen. *Wo verwendet:* `methodology_factors.yaml` `pue`; `estimate.py`; `carbon.co2_kg` (akzeptiert einen Range). *Zuletzt geprüft:* 2026-06-16.

### E-PREFILL — Input (Prefill) Token Energie
Inferenzenergie hängt von **sowohl Input- als auch Output**-Tokens ab. Die Prefill-Phase (Verarbeitung des Prompts) ist **rechenintensiv und parallel** (hohe Hardware-Auslastung), daher pro Token *günstiger* als die speicherbandbreitenbeschränkte Decode-Phase — aber **nicht null**.
- *Wert:* `wh_per_input_token = alpha × wh_per_output_token`, mit **alpha = {low 0.1, mid 0.2, high 0.3}**. `input_tokens = total − est_output_tokens`.
- *Quelle:* Prefill/Decode-Energie-Zerlegung in LLM-Inferenz-Energiestudien — arXiv:2507.11417 (Quantifying Energy & Carbon of LLM Inference via Simulations); TokenPowerBench arXiv:2512.03024. DeepSeeks offizielle Offenlegung (E-FLEET-DEEPSEEK) impliziert 0.20 in Knotenzeit, einschließlich 56 % Cache-Treffern — ein Zeit-Proxy, keine Energiemessung. *Unsicherheit:* sehr hoch (kein öffentlicher Per-Modell-Prefill:Decode-Energie-Split).
- *Grenzen:* Die ML.ENERGY-Energie pro Output-Token enthält bereits die eigenen Prompts, daher zählt dieser Faktor teilweise doppelt (nach oben verzerrt; Größe unbekannt). Alpha als Sensitivitätsachse behandeln. *Wo verwendet:* `methodology_factors.yaml` `prefill_alpha`; `tokens.input_tokens`; Energiekette. *Zuletzt geprüft:* 2026-12-24.
---

## E — Energieintensität (Wh pro Output-Token)

Status (geprüft am 24.12.2026): Methodik 0.11.0 ersetzt die frühere Projektschätzungs-Basis. Die Energie pro Output-Token stammt jetzt aus dem ML.ENERGY-Benchmark (gemessene GPU-Energie auf H100/B200 mit vLLM über viele Nebenläufigkeitsstufen; arXiv:2601.22076, arXiv:2505.06371), gepinnt auf Leaderboard-Commit 2bdd007. AI Energy Score wird nicht mehr für Werte verwendet: eine feste einzelne Anfrage mit 10 Output-Tokens und inkonsistente Zeilen für Modelle über 80 GB. „Gemessen“ bedeutet in einer Benchmark-Umgebung gemessen, nicht beim Provider.

**Quellenalter-Richtlinie:** Die Quellen von E-MLENERGY-MEASURED und E-CLASS-T-\* werden alle 90 Tage geprüft; für Paper gilt kein Alterslimit.

**Lizenz:** Die ML.ENERGY-Leaderboard-Dateien tragen keine Weiterverbreitungslizenz; dieses Repository enthält daher nur abgeleitete Werte, Links, Checksummen und Abrufschritte — niemals die Original-Leaderboard-Dateien. Handgepflegte abgeleitete Werte und gepinnte Quellen liegen in `data/energy/evidence.yaml`; `data/energy/intensity.yaml` wird von `python -m pipeline.energy_evidence --write` erzeugt (`--fetch DIR` lädt die gepinnten Originale herunter, prüft sha256 und rechnet neu).

Diese speisen `data/energy/intensity.yaml`. Jeder Modell-/Klassen-Eintrag muss zitieren, wie sein Wh/Output-Token-Bereich abgeleitet wurde. Die Werte unten sind **IT-Energie des gesamten Servers einschließlich des Server-Overhead-Faktors, vor PUE**.

### E-MLENERGY-MEASURED (Methodik 0.11.0)
- **E-MLENERGY-MEASURED** — Direkte Benchmark-Werte pro Output-Token für nur sechs Modelle: gpt-oss-20b, gpt-oss-120b, Qwen3-235B-A22B, Qwen3-Coder-480B, Gemma 3 27B, Llama 3.1 8B. Diese tragen `energy_source: ml_energy`; alles andere ist eine Klassenschätzung (`parameter_class_fallback`). *Ableitung:* pro Modell **mid** = effizienteste Konfiguration mit medianer Inter-Token-Latenz ≤ 50 ms, Median über GPU-Typen; **low** = effizienteste bei ≤ 100 ms; **high** = ineffizienteste Konfiguration mit maximalem Batch-Setting ≤ 8 (Stellvertreter für niedrige Auslastung). Die gewählte GPU-Energie pro Output-Token wird zu `wh_per_output_token = GPU J pro Output-Token / 3600 × overhead_factor` (E-OVERHEAD-GOOGLE), einmalig berechnet in `pipeline.energy_evidence`. *Quelle:* ML.ENERGY Leaderboard (gepinnter Commit 2bdd007; arXiv:2601.22076, arXiv:2505.06371). *Grenzen:* „gemessen“ heißt in der Benchmark-Umgebung (H100/B200, vLLM) gemessen, **nicht beim Provider**. Am 22.12.2026 hat keines der 50 veröffentlichten Modelle eine direkte Messung. *Wo verwendet:* `data/energy/evidence.yaml` → erzeugte `data/energy/intensity.yaml`; Modellzeilen. *Zuletzt geprüft:* 2026-12-24.

### E-CLASS-T-SMALL (Methodik 0.11.0)
- **E-CLASS-T-SMALL** — 0.0000126 / 0.0000571 / 0.000753 Wh pro Output-Token (IT-Energie des gesamten Servers inkl. Server-Overhead-Faktor, vor PUE) für Modelle mit **≤ 40B Gesamtparametern** (11 Familien). *Ableitung:* Familien nach **Gesamtparametern** gruppiert, nicht nach aktiven Parametern; Klassenmitte ist der Median der Familienwerte, low/high sind die Extreme der Familien — eine **Einhüllende, kein Konfidenzintervall**. Familienwerte nutzen dieselbe Regel wie E-MLENERGY-MEASURED. *Quelle:* ML.ENERGY Leaderboard (gepinnter Commit 2bdd007; arXiv:2601.22076, arXiv:2505.06371). *Grenzen:* Klassenband, keine Modellmessung; Benchmark-Hardware/-Software (H100/B200, vLLM) und die Auswahl ≤ 50 ms / ≤ 100 ms / Batch ≤ 8 sind Produktions-Stellvertreter. *Wo verwendet:* `data/energy/intensity.yaml` `parameter_class_fallback` (`min_total_params_b` 0, `max_total_params_b` 40). *Zuletzt geprüft:* 2026-12-24.

### E-CLASS-T-MID (Methodik 0.11.0)
- **E-CLASS-T-MID** — 0.0000174 / 0.000184 / 0.00230 Wh pro Output-Token (IT-Energie des gesamten Servers inkl. Server-Overhead-Faktor, vor PUE) für Modelle mit **40–200B Gesamtparametern** (3 Familien). *Ableitung:* dieselbe Familienregel nach Gesamtparametern wie E-CLASS-T-SMALL; Mitte = Median der Familien, low/high = Extreme (Einhüllende, kein Konfidenzintervall). *Quelle:* ML.ENERGY Leaderboard (gepinnter Commit 2bdd007; arXiv:2601.22076, arXiv:2505.06371). *Grenzen:* Klassenband, kleine Familiengruppe (3), Benchmark-Umgebung statt Produktion. *Wo verwendet:* `data/energy/intensity.yaml` `parameter_class_fallback` (`min_total_params_b` 40, `max_total_params_b` 200). *Zuletzt geprüft:* 2026-12-24.

### E-CLASS-T-LARGE (Methodik 0.11.0)
- **E-CLASS-T-LARGE** — 0.0000953 / 0.000571 / 0.0150 Wh pro Output-Token (IT-Energie des gesamten Servers inkl. Server-Overhead-Faktor, vor PUE) für Modelle mit **> 200B Gesamtparametern** (5 Familien). *Ableitung:* dieselbe Familienregel nach Gesamtparametern wie E-CLASS-T-SMALL; Mitte = Median der Familien, low/high = Extreme (Einhüllende, kein Konfidenzintervall). Unbekannte Modellgröße wird per Annahme dieser Klasse zugewiesen, mit Flag `UNKNOWN_SIZE_ASSUMED_LARGE`. *Quelle:* ML.ENERGY Leaderboard (gepinnter Commit 2bdd007; arXiv:2601.22076, arXiv:2505.06371). *Grenzen:* Klassenband, keine Modellmessung; die Gegenprüfung in E-FLEET-DEEPSEEK legt nahe, dass die Mitte für stark optimierte Provider noch hoch sein kann; die Klassenregel wurde von aktiven auf Gesamtparameter umgestellt, weil der Verkehr der 15–30B-Aktivklasse (alles MoE, mindestens 320B Gesamtparameter) nicht zu ihren Referenzen (darunter ein 27B-dichtes Modell) passte, und das Ergebnis hängt stark von dieser Wahl ab (am 22.12.2026 etwa 2.717 t gegenüber 6.518 t Headline-CO₂). *Wo verwendet:* `data/energy/intensity.yaml` `parameter_class_fallback` (`min_total_params_b` 200; offene Obergrenze); Standard für unbekannte Größe und `sensitivity.json`-Default-Choice `energy_unknown_size`. *Zuletzt geprüft:* 2026-12-24.

### E-OVERHEAD-GOOGLE (Methodik 0.11.0)
- **E-OVERHEAD-GOOGLE** — Server-Overhead-Faktor **1.43 (low)** und **1.57 (mid, high)**, einmalig auf die GPU-Energie pro Output-Token in `pipeline.energy_evidence` angewendet als `Wh = GPU J pro Output-Token / 3600 × overhead_factor`, vor PUE. Low umfasst Beschleuniger + CPU/DRAM; mid/high fügen Leerlaufmaschinen hinzu. *Quelle:* Google, arXiv:2508.15734 Tabelle 1: 0.14 Beschleuniger, 0.06 CPU+DRAM, 0.02 Leerlauf; ein separater 0.02-Rechenzentrums-Overhead ist PUE und ist **nicht enthalten**, weil die Pipeline PUE selbst anwendet (A4). Ersetzt den separaten Leerlauf-Term. *Grenzen:* Googles Flottenverhältnis; die Anwendung auf andere Provider ist eine Annahme. *Wo verwendet:* `data/energy/evidence.yaml` und `pipeline.energy_evidence`; die resultierenden `wh_per_output_token`-Werte enthalten ihn bereits, und die Pipeline wendet den Faktor nicht erneut an. *Zuletzt geprüft:* 2026-12-24.

### E-FLEET-DEEPSEEK (Methodik 0.11.0)
- **E-FLEET-DEEPSEEK** — DeepSeek-Flottenoffenlegung als Prefill-Eingabe und Gegenprüfung. DeepSeek mittelt **226.75 Knoten** und bedient **168B Output- und 608B Input-Tokens pro Tag**; die offizielle Offenlegung impliziert einen Prefill-Faktor von **0.20 in Knotenzeit**, einschließlich **56 % Cache-Treffern** — ein Zeit-Proxy, keine Energiemessung (E-PREFILL). *Gegenprüfung:* wenn ein Knoten höchstens **10.2 kW** zieht (Annahme), liegt die Flotte bei höchstens etwa **1.19 J pro Output-Token inkl. Prompts**. Die Rechnung: **0.000571 Wh = 2.06 J** LARGE-Mitte, plus **0.2 × 608/168 × 2.06 = 1.49 J** Prompts, zusammen **3.55 J** — etwa das **3-Fache** der Grenze von 1.19 J. *Grenzen:* 10.2 kW pro Knoten sind eine angenommene Obergrenze; Knotenzeit ist keine Energie; einzelner Provider-Durchschnitt. Der neue Wert kann für stark optimierte Provider noch hoch sein. *Wo verwendet:* E-PREFILL-Plausibilitätsprüfung und E-CLASS-T-LARGE-Gegenprüfung. *Zuletzt geprüft:* 2026-12-24.
## R — Dynamisches Regime / Batching / Prompt-Länge (P6)
P6 führt einen einstellbaren Regime-Multiplikator ein (ersetzt die Annahme fester Wh/Token), um Batch-Größe, Auslastung, KV-Cache-Druck und die Nichtlinearität von Prefill/Decode zu erfassen, die eine statische pro-Output-Token-Zahl ignoriert. Das bestehende prefill_alpha (E-PREFILL) ist nun eine Achse innerhalb eines breiteren Regimes.

- **R-REGIME-\*** — Sechs diskrete Regime-Bänder (kurz/mittel/lang Prompt × hoch/niedrig Batch). Jedes ist ein {low,mid,high}-Multiplikator auf die Referenz-Energie pro Output-Token aus intensity (Referenz ≈ mittleres Prompt + hohes Batch/Util). Angewendet in `energy_kwh(regime_multiplier=...)` (Range-Multiplikation, end-to-end) und in web `scenario.ts` What-If-Mathematik. *Quelle:* Synthese verankert an Jegham et al. (arXiv:2505.09598: Long-Prompt-Workloads erreichen ~29 Wh/Query vs. short ~0.42 Wh über >30 Modelle) + Prefill/Decode-Asymmetrie (arXiv:2507.11417 Quantifying Energy & Carbon...; TokenPowerBench arXiv:2512.03024) + Util-Beobachtungen aus Inference-Benchmarking. Multiplikatoren konservativ gesetzt, sodass skalierte Query-Energie innerhalb/nahe publizierter Extreme bleibt, ohne Erfindung. *Monotonie (erforderlich):* strikt längere Prompt-Klasse oder niedrigere Batch-Klasse erzeugt höheres Multiplikator-Band (keine Überlappungsinversion). *Unsicherheit:* sehr hoch (workload-abhängig; nicht pro-Modell). *Wo verwendet:* `data/assumptions/regime_factors.yaml`; `pipeline/energy.py`; `web/src/lib/scenario.ts` + `scenario.test.ts`; WhatIfSimulator Regime/Prompt-Schieberegler. *Zuletzt geprüft:* 2026-06-16。

### R-REGIME-SHORT-HIGH
- Kurzes Prompt (kleiner Input, leichter KV/Prefill) + hohes Batch (gute Amortisation, hohe Util) → Multiplikator nahe oder unter 1.0 (etwas besser als Referenz-Benchmark-Mix). R-REGIME-SHORT-HIGH。

### R-REGIME-SHORT-LOW / MED-LOW / LONG-HIGH / LONG-LOW
- Progressiver Anstieg: niedriges Batch erhöht Kosten durch Util-Abfall; langes Prompt erhöht durch KV-Cache-Residency + Prefill-Anteil (Input/Output-Ratio-Nichtlinearität). LONG-LOW ist höchstes (Worst-Case niedrige Util, langer Kontext). Siehe regime_factors.yaml für exakte Bänder; alle R-* Einträge in sources.yaml.

---

## C — Physikalische / Netz-Konstanten (seit Phase 0 gesetzt; weiter zitieren)

- **C-ENERGY-LUCCIONI** — Pro-Query / Pro-Token Inferenzenergie-Referenzwerte. *Quelle:* Luccioni et al., 2024 (Inferenzenergie-Benchmarking). *Wo verwendet:* Energieintensitäts-Sanity-Checks.
- **C-ENERGY-DEVRIES** — AI/Data-Center-Energiebedarfs-Rahmen. *Quelle:* de Vries, 2023. *Wo verwendet:* Größenordnungs-Sanity-Checks, Methodik-Kontext.
- **C-PUE** — siehe A4 (Google / Uptime).
- **C-GRID-EGRID** — US-Netz-Emissionsfaktoren. *Quelle:* EPA eGRID2022. *Wo verwendet:* `annual_factors.yaml` US-Regionen; Phase 0 Netz-Konstante.
- **C-GRID-US-EAST-380** (Phase 2 seed) — 380 gCO₂eq/kWh jährlich für "us-east" Regionsschlüssel. *Quelle:* EPA eGRID2022 (U.S. average output emission rate). *Unsicherheit:* Jahresdurchschnitt; Echtzeit schwankt ~150-700+ je nach Stunde/Fuel-Mix; Live-EM bevorzugt, wenn verfügbar. *Wo verwendet:* annual_factors.yaml us-east; Netz-Fallback-Pfad; Test-Fixtures. *Zuletzt geprüft:* 2026-06-15。
- **C-GRID-EUROPE-WEST-230** (Phase 2 seed) — 230 gCO₂eq/kWh für "europe-west". *Quelle:* Ember 2024 Europe West annual. *Unsicherheit:* jährlich; stündliche Schwankungen im Winter größer. *Wo verwendet:* annual_factors.yaml; europe-west Modelle. *Zuletzt geprüft:* 2026-06-15。
- **C-GRID-CN-NORTH-537** (Phase 2 seed) — 537 gCO₂eq/kWh für "cn-north". *Quelle:* Ember 2023 China (national annual). *Unsicherheit:* hoch (Chinas Kohleanteil variiert je Provinz/Jahr); CN-Netz oft kohlenstoffintensiver als US/EU. *Wo verwendet:* annual_factors.yaml; alle CN-Herkunftsmodelle in A1-Seed. *Zuletzt geprüft:* 2026-06-15。
- **C-GRID-EU-27-242** (Phase 2 seed) — 242 gCO₂eq/kWh für "eu-27". *Quelle:* Ember 2023 EU-27 annual. *Unsicherheit:* jährliches Aggregat; tatsächliche Servicezone (DE/FR/NL) kann viel niedriger sein. *Wo verwendet:* annual_factors.yaml als möglicher Fallback. *Zuletzt geprüft:* 2026-06-15。
- **C-GRID-DEFAULT-400** (Phase 2 seed) — 400 gCO₂eq/kWh konservatives Komposit. *Quelle:* Größenordnungs-Komposit, informiert durch Ember global 2023 Mix der gesetzten US/EU/CN-Faktoren (keine einzelne offizielle Statistik). *Unsicherheit:* sehr hoch; nur verwendet, wenn Regionsschlüssel in annual_factors-Tabelle fehlt. *Wo verwendet:* annual_factors.yaml "default" Eintrag; grid.py Last-Resort-Pfad. *Zuletzt geprüft:* 2026-06-15。
- **C-GRID-UNMAPPED-ANNUAL** (methodology 0.10.0) — Jährlicher regionaler Bereich für einen unbekannten Serverstandort. *Wert:* low = min(alle benannten Regionen), high = max(alle benannten Regionen), mid = default. *Warum:* Unbekannte/angenommene Standorte können keine Live-Werte einer Standardregion verwenden, da ihre wahre Region unbekannt ist. *Wo verwendet:* grid.py unmapped_annual_intensity Fallback. *Zuletzt geprüft:* 2026-09-30.
- **C-GRID-\*** — Zusätzliche Regionen (z. B. Ember / IEA für EU/Asien) werden hinzugefügt, während `annual_factors.yaml` wächst. Bevorzugen Sie Electricity Maps Live; diese sind die dokumentierten Fallbacks.

### C-EMBODIED — Embodied (Manufacturing) Carbon  *(neu v0.2)*
v0.1 berichtete nur **operational** Carbon. v0.2 fügt einen **amortisierten embodied**-Term hinzu (Hardware-Herstellung, der LCA-Anteil der Hardwareproduktion).
- *Wert:* `co2_embodied = co2_operational × embodied_ratio`, mit **embodied_ratio = {low 0.28, mid 0.39, high 0.54}**. Abgeleitet aus Literatur, die Embodied bei **~22–35 % des *total* LLM Carbon** ansetzt, umgewandelt in einen Anteil von operational via `share/(1−share)` (22 %→0.28, 28 %→0.39, 35 %→0.54). `co2_total = operational + embodied`.
- *Quelle:* BLOOM LCA (~22 % embodied, Luccioni et al.); CarbonScaling arXiv:2508.06524; aging-aware embodied-amortisation arXiv:2501.15829. *Unsicherheit:* hoch; embodied-Skalierung mit operationaler Energie ist ein dokumentierter Proxy für Hardware-Stunden, kein gemessener Wert pro Modell. *Grenze:* Embodied Carbon ist ein fester Anteil der operativen CO₂ und sinkt daher mit ihr. Hardware wird nicht günstiger in der Herstellung, sodass dieses Absinken wohl ein Artefakt des Verhältnis-Proxys ist. Wasser skaliert mit Energie.
- *Wo verwendet:* `methodology_factors.yaml` `embodied_ratio`; `carbon.embodied_co2_kg` / `carbon.total_lca_co2_kg`; ausgegeben als `co2_kg_embodied` + `co2_kg_total`. *Zuletzt geprüft:* 2026-12-24.

---

## W — Wasser-Fußabdruck  *(neu v0.2)*

### W-WATER — On-site + Off-site Wasser-Aufteilung
v0.1 verwendete einen flachen **1.5 L/kWh** WUE, der Off-site-Wasser vermischte und unterschätzte.
v0.2 teilt den Fußabdruck auf, beide skalieren mit **Facility**-Energie (IT × PUE):
`water_L = facility_energy_kWh × (onsite_WUE + offsite_EWIF)`.
- *Werte:* **On-site WUE {0.3, 0.9, 1.8} L/kWh** (Data-Center-Kühlungsverdunstung) + **Off-site EWIF {2.0, 3.14, 4.35} L/kWh** (Wasser, das bei der Stromerzeugung verdunstet; US-Mittel 3.14).
- *Quelle:* Li et al., *"Making AI Less Thirsty"* (arXiv:2304.03271 / CACM 2025); EWIF US Power-Generation-Wasserfaktoren darin. *Unsicherheit:* hoch; WUE variiert räumlich/temporal und je nach Kühltechnik. *Wo verwendet:* `methodology_factors.yaml` `water`; `water.water_liters`; ausgegeben als `water_liters` (+ repräsentatives `wue`). *Zuletzt geprüft:* 2026-06-16。

---

## DC — Closed-Model Data-Center-Annahmen (Phase 2)

Diese speisen `data/assumptions/closed_models.yaml`. Jede Closed-Model-Zeile erhält das `CLOSED_MODEL_ASSUMED`-Flag. Region + PUE sind die dominanten Treiber der Varianz bei opaken Providern.

- **DC-OPENAI** (Phase 2 seed) — Provider "openai", assumed_region "us-east", pue 1.2, cloud "azure", GPU H100 (repräsentativ). *Quelle:* öffentliche Azure-Region-Nutzungs-Offenlegungen für OpenAI-Workloads + Hyperscaler-PUE-Berichte (Google 1.10 Flotte; wir verwenden 1.2 konservativ). *Unsicherheit:* Standort pro Request nicht offengelegt; tatsächliche Serving-Region kann je nach Kundenlatenz US-West, EU oder Asien sein. *Wo verwendet:* closed_models.yaml; estimate.py pue-Override + Region für gpt-4o. *Zuletzt geprüft:* 2026-06-15。
- **DC-ANTHROPIC** (Phase 2 seed) — Provider "anthropic", assumed_region "us-east", pue 1.2, cloud "aws". *Quelle:* Anthropic AWS Bedrock / direkte Inferenz-Partnerschaften; konservative East-Coast-Platzierung. *Unsicherheit:* hoch (keine öffentliche pro-Modell-DC-Karte). *Wo verwendet:* closed_models.yaml für claude-3.5-sonnet. *Zuletzt geprüft:* 2026-06-15。
- **DC-GOOGLE** (Phase 2 seed) — Provider "google", assumed_region "us-east", pue 1.25, cloud "google". *Quelle:* Google Cloud US-Regionen für Gemini; Google veröffentlicht starke Flotten-PUE (~1.10), aber wir wenden 1.25 an, um ältere/Partner-Kapazität zu begrenzen. *Unsicherheit:* hoch. *Wo verwendet:* closed_models.yaml für gemini-1.5-flash. *Zuletzt geprüft:* 2026-06-15。

### DC-TENCENT (Phase 3 expansion)
- **DC-TENCENT** — Provider "tencent", assumed_region "cn-north", pue 1.3, cloud "tencent_cloud". *Quelle:* Öffentliche Tencent Cloud / chinesische Provider-DC-Charakteristika; PUE 1.3 für Non-Hyperscaler-CN-Kühlungseffizienz (A4). *Unsicherheit:* hoch (genaue Standorte und Workload-Routing nicht offengelegt). *Wo verwendet:* closed_models.yaml. *Zuletzt geprüft:* 2026-06-15。

### DC-STEPFUN (Phase 3 expansion)
- **DC-STEPFUN** — Provider "stepfun", assumed_region "cn-north", pue 1.3, cloud "unknown". *Quelle:* Begrenzte öffentliche Offenlegungen für StepFun (CN AI Provider); konservatives PUE 1.3 pro CN Non-Hyperscaler-Richtlinie angewendet. *Unsicherheit:* sehr hoch. *Wo verwendet:* closed_models.yaml. *Zuletzt geprüft:* 2026-06-15。

### DC-OPENROUTER (Phase 3 expansion)
- **DC-OPENROUTER** — Provider "openrouter", assumed_region "us-east", pue 1.2, cloud "unknown". *Quelle:* OpenRouter fungiert als Inferenz-Router/Gateway; zugrunde liegende Kapazität typischerweise US-Hyperscaler oder Partner; default PUE per A4. *Unsicherheit:* hoch (Multi-Provider-Backend, kundenselektiert). *Wo verwendet:* closed_models.yaml. *Zuletzt geprüft:* 2026-06-15。

### DC-MOONSHOTAI (Phase 3 expansion)
- **DC-MOONSHOTAI** — Provider "moonshotai", assumed_region "cn-north", pue 1.3, cloud "unknown". *Quelle:* Moonshot AI (CN); spärliche öffentliche DC-/Regionsdaten; PUE 1.3 für CN-Provider. *Unsicherheit:* hoch. *Wo verwendet:* closed_models.yaml. *Zuletzt geprüft:* 2026-06-15。

### DC-ZAI (Phase 3 expansion)
- **DC-ZAI** — Provider "z-ai", assumed_region "cn-north", pue 1.3, cloud "unknown". *Quelle:* Zhipu AI (GLM-Familie, CN); PUE 1.3 konservativ für CN Lab-Scale-/Regional-Provider-Kühlung. *Unsicherheit:* hoch. *Wo verwendet:* closed_models.yaml. *Zuletzt geprüft:* 2026-06-15。

---

## V — Vendor Renewable Claims

- **V-GOOGLE** — 100 % jährlicher Renewable-Match. *Quelle:* Google Environmental Report (seit 2017). *Unsicherheit:* niedrig (für jährliches Matching, impliziert aber nicht 24/7 CFE). *Wo verwendet:* vendor_claims.yaml。
- **V-OPENAI** — 100 % jährlicher Renewable-Match. *Quelle:* Microsoft Azure Environmental Sustainability Report (matched seit 2014). *Unsicherheit:* niedrig. *Wo verwendet:* vendor_claims.yaml。
- **V-ANTHROPIC** — 100 % jährlicher Renewable-Match. *Quelle:* Angenommen basierend auf Hosting via Google Cloud und AWS, die beide 100 % Renewable-Matching claimen. *Unsicherheit:* mittel (nimmt an, dass die gesamte Inferenz-Infrastruktur durch Host-Claims abgedeckt ist). *Wo verwendet:* vendor_claims.yaml。
- **V-META** — 100 % jährlicher Renewable-Match. *Quelle:* Meta Sustainability Report (matched seit 2020). *Unsicherheit:* niedrig. *Wo verwendet:* vendor_claims.yaml。

### C-MARKET-RESIDUAL — Market-based residual floor *(Phase 7)*
- **C-MARKET-RESIDUAL** — `market_factor = max(market_residual_floor, 1 − match%/100)` mit **market_residual_floor = 0.10**. Ein 100 % jährliches Renewable-Match eines Vendors würde market-based (Scope 2) CO₂ sonst exakt auf **0** treiben — eine durch die Projektregel „no silent zeros“ verbotene falsche Präzision. Jährliches Matching ist **nicht** 24/7 carbon-free: stündliche Erzeugungs-/Verbrauchsmismatch hinterlässt reale Residual-Emissionen (Google berichtete ~64 % global 24/7 CFE in 2023 **trotz** 100 % jährlichem Matching). 0.10 ist eine **konservative Untergrenze** für das Residual (tatsächlich wahrscheinlich höher); Zeilen, bei denen die Floor greift, werden als **MARKET_RESIDUAL_FLOOR** markiert. *Unsicherheit:* hoch (einzelne globale Floor; pro-Provider-Stundenprofile variieren). *Wo verwendet:* `methodology_factors.yaml` `market_residual_floor`; `estimate.py` market step; `data/provenance/sources.yaml#C-MARKET-RESIDUAL`. *Zuletzt geprüft:* 2026-06-16。

### C-AGG-CORRELATION — Aggregation of uncertainty *(Phase 7)*
- **C-AGG-CORRELATION** — Pro-Modell `{low,mid,high}`-Bereiche werden auf zwei Arten zu Ökosystem-Totals summiert. **`totals.co2_kg`** (Schlagzeile) summiert Endpunkte linear (low+low, high+high) — die konservative **perfect-correlation envelope**, gerechtfertigt, weil die dominanten Unsicherheiten (PUE-Band, Energieklassen-Intensität, Grid-Faktor) *shared systematic* Annahmen sind, die identisch auf jedes Modell angewendet werden, sodass ihre Fehler kohärent addieren. **`totals.co2_kg_independent`** kombiniert die Halbbreiten in **Quadratur** (√Σ der Quadrate), das schmalere Band, das gelten würde, wenn pro-Modell-Fehler statistisch *independent* wären und sich teilweise aufheben. Die Realität liegt dazwischen; die Schlagzeile verwendet das konservative `co2_kg`. *Wo verwendet:* `output._sum_co2` / `output._sum_co2_independent`; `totals.co2_kg` + `totals.co2_kg_independent`. *Zuletzt geprüft:* 2026-06-16。

---

## L — Lizenz- / Scope-Notizen

- **L-EM-FREE** — Electricity Maps Free Tier ist **non-commercial**. Entscheidung für öffentliche Deployment (akademisch/non-commercial use vs. akademischer Zugriff vs. annual-factor-heavy mode) wird in `methodology.md` und `README.md` vor Live-Gang festgehalten (Phase 5).
- **L-OR-CITATION** — OpenRouter erfordert den Citation-String in jedem republizierten Figure (siehe ENGINEERING_STANDARDS §6).
- **L-TOKENIZER** — Token-Zählungen kommen vom jeweiligen Provider-eigenen Tokenizer und sind **nicht direkt vergleichbar** über Zeilen hinweg; dies überall dort vermerken, wo Cross-Model-Token-Summen erscheinen.

---

*Wartung:* die datierten Einträge bei Datenaktualisierungen oder vor Thesis-Abgabe prüfen. Veraltete Netz-Faktoren und Energie-Koeffizienten sind am ehesten von Drift betroffen.

---

## A6 — Alternative Annahmen-Sets (nur Phase 6I)

`data/assumptions/alt_assumption_sets.yaml` liefert die vertretbaren Varianten, die ausschließlich an `pipeline.fairness.rank_stability` (via `build_output`) übergeben werden. Diese quantifizieren die Leaderboard-Robustheit auf den beiden Boards (total CO₂; CO₂ pro Output-Token), wenn wir variieren:

- A2 Input:Output-Split (70:30 vs. dokumentiert 80:20)
- A4 PUE (1.1 und 1.5 Skalare vs. das Band)
- Regions-Netz-Faktor ("best" = niedrigster gesetzter Jahreswert, europe-west 230 g, vs. jede Modell-assumed Region)

Jedes numerische Blatt trägt eine `source_id`, die in `sources.yaml` auflösbar ist (A2, A4, C-GRID-EUROPE-WEST-230). Die Sets beeinflussen niemals primär veröffentlichte Schätzungen oder die Kernkette; sie existieren nur für das `totals.fairness.rank_stability`-Begleitobjekt (und die ungewichtete Aggregat-Ansicht). Siehe `specs/phase-6i-fairness-and-boundary.md` (Tasks 3/4/6) und `DATA_SCHEMAS.md` §1.

Werte + Quellen (wiederverwendet; keine neuen Magic Numbers):
- "70:30" → A2
- PUE 1.1 / 1.5 → A4
- grid_gco2 230 → C-GRID-EUROPE-WEST-230

Zuletzt geprüft: 2026-06-16。
