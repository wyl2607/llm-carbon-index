[English](methodology.md) | [中文](methodology_zh.md) | [Deutsch](methodology_de.md)

# Methodik & Unsicherheit

> Dieses Dokument dient zugleich als methodischer Abschnitt der Projektarbeit. Jede darin zitierte Zahl lässt sich auf einen Eintrag in [`ASSUMPTIONS.md`](ASSUMPTIONS.md) zurückführen; jede Form auf [`DATA_SCHEMAS.md`](DATA_SCHEMAS.md).

## 1. Anwendungsbereich (unverhandelbar)

Dieses Projekt schätzt den CO₂-Fußabdruck der **über OpenRouter sichtbaren LLM-Inferenz** — ein *repräsentativer, aber partieller* Ausschnitt der globalen KI-Nutzung. Verbraucher-Apps (ChatGPT, Gemini, Claude-Apps) sind **nicht** enthalten. Es handelt sich **NICHT** um eine Messung der globalen Rechenzentrumsemissionen. **Alle Zahlen sind Schätzungen mit expliziten Unsicherheitsbereichen, keine Messungen**, insbesondere bei Closed-Source-Modellen, deren Parameter, Hardware und Rechenzentrumsstandorte nicht offengelegt sind. Der veröffentlichte `totals.modeled_traffic_fraction` gibt exakt an, wie viel des täglichen OpenRouter-Verkehrs wir tatsächlich modellieren.

Die genaue **Systemgrenze** — was einbezogen wird, was ausgeschlossen ist und warum — ist in [`BOUNDARY.md`](BOUNDARY.md) dokumentiert. Grundsätze für unparteiische Quervergleiche zwischen Modellen (Open- vs. Closed-Asymmetrie, Nicht-Vergleichbarkeit von Tokenizern, Herkunftsneutralität, Rangstabilität unter alternativen Annahmen) finden sich in [`FAIRNESS.md`](FAIRNESS.md).

## 2. Die Schätzkette

```
total_tokens (OpenRouter rankings-daily)
   └─ × 0.20  ──────────────▶ est_output_tokens          [A2, 80:20 input:output]
        └─ × wh_per_output_token (Range) ─▶ energy_Wh     [E-series; aus ML.ENERGY abgeleitet]
             └─ / 1000 ─────────────────▶ energy_kWh      [Wh→kWh guard]
                  └─ × PUE ──────────────▶ facility_kWh   [A4, default 1.2]
                       └─ × grid_gCO2/kWh ▶ gCO2           [C-GRID-* / Electricity Maps live]
                            └─ / 1000 ────▶ co2_kg         [g→kg guard]
```

Formal pro Modell pro Tag (**v0.2**):

```
energy_kwh   = (wh_per_output_token × est_output_tokens
              + α × wh_per_output_token × est_input_tokens) / 1000   [E-PREFILL]
co2_kg       = energy_kwh × PUE × carbon_intensity_gco2_kwh / 1000   [PUE is a band, A4]
co2_embodied = co2_kg × embodied_ratio                                [C-EMBODIED]
co2_total    = co2_kg + co2_embodied
water_L      = energy_kwh × PUE × (onsite_WUE + offsite_EWIF)         [W-WATER]
```

Output- (Decode-) Tokens dominieren den Energieverbrauch pro Token, aber v0.2 behandelt die ~80 % Input-Tokens nicht mehr als kostenlos: Die Prefill-Phase ist rechenintensiv und pro Token günstiger (α = 0.1–0.2–0.3 der Decode-Rate, E-PREFILL), aber nicht null. Die 80:20-Aufteilung (A2) und α sind dokumentierte Sensitivitätsachsen, keine gemessenen Verhältnisse.

**Änderungen in v0.2 (vs. v0.1):** (1) Input/Prefill-Energie wird mitgezählt; (2) PUE ist ein Band `{1.1, 1.25, 1.56}` statt eines flachen 1.2 (A4); (3) ein amortisierter **embodied** (Herstellungs-)CO₂-Term wird neben dem operationalen hinzugefügt (C-EMBODIED); (4) Wasser wird in On-Site-Kühlung + Off-Site-Erzeugung aufgeteilt (W-WATER). Die Schlagzeile `co2_kg` bleibt **operational, standortbasiert**; `co2_kg_total` ist die vollständige Lebenszykluszahl. Diese Änderungen heben die zentrale Schätzung an und *erweitern* das Band — mehrere unabhängige Unsicherheiten, endpoint-weise multipliziert, ergeben eine bewusst konservative Einhüllende (siehe §4).

## 2a. Energieintensitäts-Basis (Methodik 0.11.0)

**Was sich geändert hat und warum.** Methodik 0.11.0 ersetzt die frühere Energiebasis aus Projektschätzungen, die nicht reproduzierbar waren. Die Energie pro Output-Token stammt jetzt aus dem ML.ENERGY-Benchmark: gemessene GPU-Energie auf H100/B200 mit vLLM über viele Nebenläufigkeitsstufen (arXiv:2601.22076, arXiv:2505.06371), gepinnt auf Leaderboard-Commit `2bdd007`. „Gemessen“ heißt hier in einer Benchmark-Umgebung gemessen, nicht beim Provider.

**Pro-Modell-Regel.** Pro Modell ist **mid** die effizienteste Konfiguration mit medianer Inter-Token-Latenz ≤ 50 ms, Median über GPU-Typen; **low** ist die effizienteste bei ≤ 100 ms; **high** ist die ineffizienteste Konfiguration mit maximalem Batch-Setting ≤ 8 (Stellvertreter für niedrige Auslastung).

**Ableitung von `wh_per_output_token`.** `pipeline.energy_evidence` berechnet jeden Wh-Wert pro Output-Token einmalig als `Wh = GPU J pro Output-Token / 3600 × overhead_factor`, wobei `overhead_factor` 1.43 (low) oder 1.57 (mid, high) aus E-OVERHEAD-GOOGLE ist. Die resultierenden Werte sind IT-Energie des gesamten Servers einschließlich des Server-Overhead-Faktors und schließen nur PUE aus; die Pipeline verwendet sie unverändert und wendet den Faktor nicht erneut an.

**Klassen nach Gesamtparametern.** Modelle werden nach **Gesamtparametern** gruppiert, nicht nach aktiven Parametern: E-CLASS-T-SMALL (≤ 40B, 11 Familien), E-CLASS-T-MID (40–200B, 3 Familien), E-CLASS-T-LARGE (> 200B, 5 Familien). Die Klassenmitte ist der Median der Familien; low/high sind die Extreme der Familien — eine **Einhüllende, kein Konfidenzintervall**. Werte sind Wh pro Output-Token an **IT-Energie des gesamten Servers einschließlich des Server-Overhead-Faktors, vor PUE**:

| Klasse | Gesamtparameter | Familien | low | mid | high |
|---|---|---|---|---|---|
| E-CLASS-T-SMALL | ≤ 40B | 11 | 0.0000126 | 0.0000571 | 0.000753 |
| E-CLASS-T-MID | 40–200B | 3 | 0.0000174 | 0.000184 | 0.00230 |
| E-CLASS-T-LARGE | > 200B | 5 | 0.0000953 | 0.000571 | 0.0150 |

Unbekannte Größe wird per Annahme E-CLASS-T-LARGE zugewiesen, mit Flag `UNKNOWN_SIZE_ASSUMED_LARGE`.

**Direkte Messungen vs. Klassenschätzungen.** Genau sechs Modelle haben eine direkte Messung (`energy_source: ml_energy`, Quellen-ID E-MLENERGY-MEASURED): gpt-oss-20b, gpt-oss-120b, Qwen3-235B-A22B, Qwen3-Coder-480B, Gemma 3 27B und Llama 3.1 8B. Alles andere nutzt eine Klassenschätzung (`parameter_class_fallback`). Am 2026-12-22 hat keines der 50 veröffentlichten Modelle eine direkte Messung.

**Server-Overhead.** E-OVERHEAD-GOOGLE wendet einen Faktor von 1.43 (low: Beschleuniger + CPU/DRAM) und 1.57 (mid, high: plus Leerlaufmaschinen) einmalig auf die GPU-Energie pro Output-Token bei der Ableitung von `wh_per_output_token` in `pipeline.energy_evidence` an; die Energiekette der Pipeline multipliziert nicht erneut damit. Quelle: Google, arXiv:2508.15734 Tabelle 1 (0.14 Beschleuniger, 0.06 CPU+DRAM, 0.02 Leerlauf; ein separater 0.02-Rechenzentrums-Overhead ist PUE und **nicht** enthalten, weil die Pipeline PUE selbst anwendet). Googles Flottenverhältnis auf andere Provider anzuwenden ist eine Annahme. Dieser Faktor ersetzt den separaten Leerlauf-Term.

**Prefill.** Der Prefill-Faktor bleibt 0.1 / 0.2 / 0.3 (E-PREFILL). DeepSeeks offizielle Offenlegung (E-FLEET-DEEPSEEK) impliziert 0.20 in Knotenzeit, einschließlich 56 % Cache-Treffern: ein Zeit-Proxy, keine Energiemessung. Die Benchmark-Energie pro Output-Token enthält bereits die eigenen Prompts, daher zählt der Faktor teilweise doppelt (nach oben verzerrt, Größe unbekannt).

**Gegenprüfung und bekannte Grenze.** DeepSeeks Flotte (durchschnittlich 226.75 Knoten, 168B Output- und 608B Input-Tokens pro Tag) nutzt bei höchstens 10.2 kW pro Knoten (Annahme) höchstens etwa 1.19 J pro Output-Token inkl. Prompts. Die Rechnung lautet: Die neue LARGE-Mitte **0.000571 Wh = 2.06 J** pro Output-Token; Prompts addieren **0.2 × 608/168 × 2.06 = 1.49 J**, zusammen **3.55 J**, also etwa das **3-Fache** der Grenze von 1.19 J. Der neue Wert kann für stark optimierte Provider noch hoch sein.

**Abgelöste Basis (Historie).** Vor 0.11.0 waren die Energiewerte Projektschätzungen, die als nicht reproduzierbar gekennzeichnet waren, und die Parameterklassen wurden auf aktive Parameter geschlüsselt, mit einem zusätzlichen 15–30B-Gap-Band (in 0.9.0 ergänzt; siehe historische Einträge in CHANGELOG). AI Energy Score wird nicht mehr für Werte verwendet: eine feste einzelne Anfrage mit 10 Output-Tokens und inkonsistente Zeilen für Modelle über 80 GB.

**Embodied- und Wasser-Hinweis.** Embodied Carbon (C-EMBODIED) ist ein fester Anteil der operativen CO₂ und sinkt daher mit ihr. Hardware wird nicht günstiger in der Herstellung, sodass dieses Absinken wohl ein Artefakt ist. Wasser skaliert mit Energie.

## 3. Annahmen (vollständiges Register in `ASSUMPTIONS.md`)

| ID | What | Value | Source |
|---|---|---|---|
| A1 | Model subset (MVP) | OpenRouter top open + closed models; direkte ML.ENERGY-Messung (`ml_energy`) für eines der sechs Modelle, sonst Schätzung nach Gesamtparameterklasse | `model_crosswalk.yaml` |
| A2 | Input:output token ratio | 80:20 → `est_output_tokens = total × 0.20`; input = total − output | OpenRouter usage study (refine) |
| A3 | DC region per model | one assumed region/provider; closed = `CLOSED_MODEL_ASSUMED` | DC-series |
| A4 | PUE | **band 1.1 / 1.25 / 1.56** (was flat 1.2) | Uptime Institute 2024 / Google |
| E-PREFILL | Input-token energy | `α·wh_out`, α = 0.1 / 0.2 / 0.3; zählt die Benchmark-Prompts teilweise doppelt | arXiv:2507.11417, 2512.03024; E-FLEET-DEEPSEEK |
| E-OVERHEAD-GOOGLE | Server-Overhead-Faktor | 1.43 low; 1.57 mid/high (ersetzt separaten Leerlauf-Term); einmalig in `pipeline.energy_evidence` angewendet, bereits in `wh_per_output_token` | Google arXiv:2508.15734 Tabelle 1 |
| C-EMBODIED | Embodied carbon | `op × {0.28,0.39,0.54}` (≈22–35 % of total) | BLOOM LCA; arXiv:2508.06524, 2501.15829 |
| W-WATER | Water (L/kWh) | on-site 0.3/0.9/1.8 + off-site EWIF 2.0/3.14/4.35 | Li et al. arXiv:2304.03271 |
| E-CLASS-T-* | Gesamtparameter-Fallback Wh/token (IT-Energie des gesamten Servers inkl. Overhead, vor PUE) | SMALL ≤40B 0.0000126/0.0000571/0.000753; MID 40–200B 0.0000174/0.000184/0.00230; LARGE >200B 0.0000953/0.000571/0.0150 (Familien-Einhüllende, kein KI) | ML.ENERGY Leaderboard, Commit 2bdd007 |
| E-MLENERGY-MEASURED | direkte Benchmark-Werte Wh/token | sechs Modelle (`ml_energy`), Benchmark-Umgebung nicht Provider | ML.ENERGY arXiv:2601.22076, 2505.06371 |
| C-GRID-* | Annual grid factors (gCO₂/kWh) | us-east 380 (EPA eGRID2022), europe-west 230 (Ember 2024), cn-north 537 (Ember 2023), eu-27 242, default 400 | EPA / Ember |

Die Bereiche sind bewusst breit: low/high einer Klasse sind die Extreme ihrer Familien, kein Konfidenzintervall. AI Energy Score wird nicht mehr für Werte verwendet (feste einzelne Anfrage, 10 Output-Tokens, inkonsistente Zeilen über 80 GB).

## 4. Umgang mit Unsicherheit (bitte vor Vertrauen in eine Zahl lesen)

Jede Energie-/CO₂-Größe ist ein **Range** `{low, mid, high}` mit `low ≤ mid ≤ high`, das end-to-end mitgeführt wird (`pipeline/ranges.py`). Die Propagation ist absichtlich einfach: Ein Range × positiver Skalar skaliert jeden Endpunkt; ein Range × Range multipliziert endpoint-weise.

**Dieses `{low, mid, high}`-Band ist ein KONSERVATIVES ENDPOINT-BAND, kein statistisches Konfidenzintervall.** Bei den E-CLASS-T-*-Bändern sind low und high die Extreme der Familien innerhalb der Klasse; auch sie sind eine Einhüllende, kein Konfidenzintervall. Es drückt die Spanne vertretbarer Annahmen aus, keine Wahrscheinlichkeitsverteilung. Wir beanspruchen kein 95%-KI oder eine probabilistische Abdeckung — das würde Daten implizieren, die wir nicht haben (insbesondere bei Closed-Source-Modellen). Eine nackte Punktzahl irgendwo in den JSON-Daten oder der UI ist ein Fehler.

### 4a. Schätzpräzision nach Tier (`totals.precision`, methodology v0.3.0)

Die Hauptkennzahl beruht auf Energie aus dem ML.ENERGY-Benchmark; die historischen Feldnamen unten bedeuten nicht, dass die Energie beim Provider gemessen wurde.

Über das Unsicherheits*band* hinaus veröffentlichen wir auch, auf welcher **Eingabe-Tier** jede Zahl beruht. Jede Zeile trägt bereits eine `energy_source` (`ml_energy` → direkte Benchmark-Messung in der ML.ENERGY-Umgebung; `parameter_class_fallback` → Schätzung nach Gesamtparameterklasse) und eine `grid_source` (`electricity_maps_live` → Live-Netzintensität; `annual_factor` → ein Jahresdurchschnitt). `totals.precision` aggregiert diese Flags zu vier Anteilen:

- **`energy_measured_fraction`** — historischer Feldname für den Anteil des modellierten Verkehrs mit direkter Benchmark-Messung (`ml_energy`), und sein Komplement **`energy_class_fallback_fraction`** (Fallback nach Gesamtparameterklasse). Die beiden summieren sich zu 1.0. „Gemessen“ heißt in der Benchmark-Umgebung gemessen, nicht beim Provider. Am 2026-12-22 beträgt dieser Anteil 0.0: keines der 50 veröffentlichten Modelle hat eine direkte Messung.
- **`grid_live_fraction`** — Anteil, dessen Netzintensität von Live Electricity Maps stammt, und sein Komplement **`grid_annual_fallback_fraction`** (Jahrestabelle). Die beiden summieren sich zu 1.0.

Diese Anteile sind **token-gewichtet nach `total_tokens`**, nicht nach Anzahl gewichtet, und werden nur über die modellierten Zeilen berechnet (die `other`/nicht abgedeckte Aggregation ist ausgeschlossen). Die Token-Gewichtung ist bewusst: Sie zeigt, wie viel des veröffentlichten Fußabdrucks auf direkten Benchmark-Messungen gegenüber Parameterklassenbändern beruht, und auch eine direkte Messung ist ein Benchmark-Wert, keine Provider-Messung — ein einzelnes hochfrequentes Fallback-Modell zählt weit mehr als mehrere winzige modellspezifische Modelle. Ein Zähl-Begleiter (`models_measured` / `models_total`, `grid_live_models`) wird ebenfalls für lesbare UI-Texte veröffentlicht. Dieser Block führt **keine neuen Quellen-Zahlen** ein; er berichtet nur, was die pro-Zeile-Flags bereits implizieren.

### 4b. Provenienz & Verifizierbarkeit (`sources.yaml` + gate, methodology v0.4.0)

Die „no magic numbers“-Regel aus CLAUDE.md wird jetzt **maschinell durchgesetzt**. `data/provenance/sources.yaml` ist ein strukturiertes Register — ein Eintrag pro Quelle (`id`, `title`, `publisher`, `url`, `version`, `accessed`, `locator`, `license`, `claim`) — und **jeder** numerische Datensatz in `data/**/*.yaml` trägt eine `source_id` (oder `source_ids`), die zu einer Register-`id` aufgelöst werden muss. Das Build-Gate `pipeline/provenance.py` (`python -m pipeline.provenance`, ebenfalls ein pytest-Test und ein CI-Schritt) **schlägt bei jeder unquellengestützten Zahl fehl**, sodass spätere Phasen keine Zahl stillschweigend einführen können. Dies ist das Rückgrat des *可被验证 / 溯源* (verifiable / traceable) Ziels des Projekts.

Die veröffentlichte `latest.json` ist selbstbeschreibend: Sie trägt ein Top-Level-Array `sources[]` — die kompakte Teilmenge des Registers, die an diesem Tag tatsächlich referenziert wurde — und jede Modellzeile trägt `energy_source_id` und `grid_source_id`, sodass jede Zahl bis zu ihrer Quelle zurückverfolgt werden kann. Um das Urheberrecht der Quelle zu respektieren, ist jeder Register-`claim` eine **kurze Paraphrase plus Locator**, niemals reproduzierter Quellentext (das Gate begrenzt die Claim-Länge).

## 5. Umfang & Limitationen

- **Abdeckung ist partiell.** Nur über OpenRouter sichtbarer API-Verkehr; `modeled_traffic_fraction` quantifiziert den modellierten Anteil pro Tag (die `other`-Aggregatzeile ist der nicht modellierte Nenner, wird nie verworfen oder zusammengeführt).
- **Nicht-Vergleichbarkeit von Tokenizern (L-TOKENIZER).** Token-Zahlen stammen vom jeweiligen Provider-eigenen Tokenizer und sind **nicht direkt über Zeilen vergleichbar**; jede Quersummenbildung oder Effizienz pro Token trägt diesen Vorbehalt.
- **Undurchsichtigkeit von Closed-Source-Modellen.** Parameter, Hardware und DC-Standorte sind nicht offengelegt; Closed-Zeilen verwenden dieselben Bänder nach Gesamtparametern, wobei unbekannte Größe als größte Klasse angenommen wird (`UNKNOWN_SIZE_ASSUMED_LARGE`), und tragen das Flag `CLOSED_MODEL_ASSUMED`.
- **Embodied und Wasser.** Embodied Carbon ist ein fester Anteil der operativen CO₂ und sinkt mit ihr; Hardware wird nicht günstiger in der Herstellung, sodass dieses Absinken wohl ein Artefakt ist. Wasser skaliert mit Energie.
- **Netz-Timing.** Jahresfaktoren sind Durchschnitte; Echtzeit-Intensitäten schwanken stark je nach Stunde und Fuel-Mix. Live Electricity Maps wird bevorzugt; die Jahrestabelle ist der gekennzeichnete Fallback (`grid_source`).

## 6. Sensitivitätsanalyse (PUE und Last)

Angesichts der Unsicherheit bei der Hardware-Bereitstellung ist eine Sensitivitätsanalyse erforderlich:
- **PUE (Power Usage Effectiveness)**: Ein erstklassiges Rechenzentrum (z. B. Google) kann mit PUE ~1.1 betrieben werden, während ältere oder weniger optimierte Anlagen näher an 1.5 liegen. Dies erzeugt eine Varianz von ca. 36 % in der Gesamt-CO₂-Schätzung.
- **Auslastung/Last**: Server, die bei hoher Auslastung laufen, sind pro Token energieeffizienter. Unsere Basisbereiche berücksichtigen Variationen von 50 % bis 100 % Last.

## 7. EU-Kontext & ESG-Reporting-Relevanz (CSRD / EU Taxonomy)

Dieses Projekt richtet sich an aufkommende europäische Nachhaltigkeitsrahmenwerke aus:
- **CSRD / ESRS (E1 Climate Change)**: Die hier bereitgestellten Schätzungen unterstützen die Berechnung von Scope-3-Emissionen (gekaufte Dienstleistungen/Cloud-Computing), die gemäß der Corporate Sustainability Reporting Directive erforderlich sind.
- **EU Taxonomy (DNSH)**: Die Bewertung, ob KI-Workloads den Umweltzielen „keinen erheblichen Schaden zufügen“ (Do No Significant Harm), erfordert eine granulare, workload-spezifische Transparenz der Energieintensität.
- **Energiewende & regionale Netze**: Durch die Nutzung von *Electricity Maps* erfasst der Index den starken Kontrast zwischen Netzzonen. Beispielsweise ergeben sich für exakt dieselbe LLM-Anfrage völlig unterschiedliche Fußabdrücke, je nachdem ob die Inferenz nach Frankreich (kernenergielastig, ~50gCO₂/kWh) oder Deutschland (Kohle/Erneuerbare-Mix, ~300gCO₂/kWh) geroutet wird.

## 8. Markt-basiert vs. standort-basiert (GHG Protocol Scope 2)

- **Standort-basiert** verwendet die physische Netzintensität der bedienenden Region (was dieses MVP berichtet).
- **Markt-basiert** spiegelt vertragliche Instrumente (PPAs/RECs) wider, die ein Provider kauft, was die berichtete Intensität auf null treiben kann — ein *buchhalterisches* Ergebnis, keine Änderung der tatsächlich verbrauchten Elektronen.

Die beiden können um eine Größenordnung differieren. Beide sowie die Substitutionsszenarien zu berichten, ist **Phase 6**-Arbeit; dieses MVP berichtet nur standort-basiert und kennzeichnet die Unterscheidung, damit sie nie als physische Realität missverstanden wird.

## 9. Electricity Maps Lizenzentscheidung (L-EM-FREE)

Das Electricity Maps Free-Tier ist **nicht-kommerziell**. Entscheidung für dieses Projekt: im **nicht-kommerziellen akademischen / Portfolio-Modus** betrieben werden und bei Nichtverfügbarkeit von Live-Daten oder nicht unterstützter Zone anmutig auf die committed Jahresfaktor-Tabelle (`data/grid/annual_factors.yaml`) zurückfallen — mit Aufzeichnung von `grid_source` pro Zeile. Sollte das Projekt jemals kommerziell genutzt werden, wäre ein kostenpflichtiger Electricity Maps-Plan (oder reiner Jahresfaktor-Modus) erforderlich. Diese Entscheidung wird in `README.md` wiederholt.

## 10. Erforderliche Attributionen

- `Source: OpenRouter (openrouter.ai/rankings), as of {data_date}` — gespeichert in `source_citation` und in der UI angezeigt (L-OR-CITATION).
- Netzintensität: Electricity Maps (live) + Ember / EPA eGRID (jährlicher Fallback), pro Zeile via `grid_source` aufgezeichnet.
- Energie: ML.ENERGY-Benchmark (`arXiv:2601.22076`, `arXiv:2505.06371`, gepinnter Commit `2bdd007`), pro Modell oder Gesamtparameterklasse abgeleitete Werte einschließlich des Google-Server-Overhead-Faktors, vor PUE (`arXiv:2508.15734`, E-OVERHEAD-GOOGLE).

## 11. Reproduktion & Verifizierung

Ein veröffentlichter Lauf für das Datum `D` wird von einem eingefrorenen Snapshot seiner Roh-Eingaben unter `data/raw/snapshots/{D}/` begleitet (die exakte OpenRouter-Rankings-Antwort, jede Netzregions-Antwort oder der verwendete Jahresfaktor-Datensatz sowie ein `resolved.json`, das die Versionen der `data/**/*.yaml` über den Repo-Git-SHA zum Build-Zeitpunkt erfasst). Secrets und Auth-Header sind in Snapshots niemals vorhanden. `make verify {date}` führt die Pipeline strikt aus diesem Snapshot neu aus (kein Netzwerk) und stellt sicher, dass die ausgegebene `data/output/history/{date}.json` byte-identisch mit dem committed Golden-File ist (nur der volatile `generated_at`-Zeitstempel wird ignoriert). `data/output/manifest.json` zeichnet pro Datum `sha256:`-Checksummen über jede Snapshot-Eingabedatei plus die finale Ausgabe, den Code-Git-SHA, die Methodik-Version und Tool-Versionen auf; Dritte können daher die Integrität unabhängig bestätigen. Alle Abhängigkeiten sind über `uv.lock` gepinnt.

```bash
git clone https://github.com/wyl2607/llm-carbon-index.git
cd llm-carbon-index
uv sync
make verify 2026-06-14  # expect PASS
```

## 11a. Langfristigkeit der Pipeline (L4-Migrationsregel)

**L4 — Versionierung von Schema/Methodik + Migrationsregel.**
`METHODOLOGY_VERSION` ist die einzige Quelle in `pipeline/__init__.py`.
Methodik- oder ausgabeschema-relevante Änderungen (Phase-6J-Klasse: neue Pflichtfelder, Präzisionssemantik, Regeln zur Bereichsfortpflanzung, Quellenkennzeichnung usw.) **MÜSSEN**:
1. `METHODOLOGY_VERSION` passend erhöhen.
2. Die betroffenen `data/output/history/{D}.json` *und* ihre `data/raw/snapshots/{D}/` im *selben Commit* neu erzeugen.

`uv run python -m pipeline.regenerate` erledigt die Neuerzeugung offline. Der Vollhistorie-Vergleich für 0.11.0 liegt in `docs/evidence/energy-0.11.0/` (`comparison.md`, `comparison.csv`, `compare.py`).

`make verify` (und die explizite Prüfung in `pipeline/verify.py:verify_date`) schlägt bei Versionsabweichung fehl, weil `_strip_volatile` nur `generated_at` entfernt und das vollständige Dokument (inkl. `methodology_version`) verglichen wird. Diese Regel ist der Durchsetzungsmechanismus — Goldens beschreiben stets die Version, die sie erzeugt hat.

## 12. Verwandte Arbeiten und Einordnung in die Literatur

Strubell et al. (2019) lieferten die erste systematische Quantifizierung des Energie- und CO₂-Fußabdrucks beim NLP-Training und etablierten die wissenschaftliche Erwartung, dass der Energieverbrauch berichtet werden muss [1]. Dieses Projekt erweitert diese „Berichte deinen Energieverbrauch“-Norm vom Trainingsregime auf den Live-, disaggregierten *Inferenz*-Verkehr über ein von OpenRouter betriebenes öffentliches Dashboard.

Luccioni et al. (2023) erbrachten in der BLOOM-Volllaufzeitbewertung die erste detaillierte empirische Aufteilung dynamischer, Leerlauf- und embodied-Emissionen für ein öffentliches 176-Milliarden-Parameter-Modell und ermittelten embodied Carbon bei ~22 % der Gesamtmenge [2]. Der in v0.2 dieses Projekts eingeführte embodied-Term (C-EMBODIED) ist bewusst mit dem über diese Studie und Folgearbeiten berichteten 22–35 %-Bereich konsistent.

Faiz et al. (2023) stellten LLMCarbon vor, ein end-to-end operational-plus-embodied Projektionsmodell für Dense- und MoE-Architekturen, das eine Validierungsabweichung von ~8 % gegenüber gemessenen Workloads erreichte; embodied-Anteile lagen bei 24–35 % [3]. Die vorliegende Arbeit ist enger gefasst — auf Inferenzfluss und Echtzeit-Public-Rankings fokussiert — und daher komplementär; eine hybride Kreuzvalidierung zwischen den beiden Frameworks wird als künftige Möglichkeit identifiziert.

Hugging Faces AI Energy Score bietet einen standardisierten, CodeCarbon-gestützten Inferenz-Energie-Benchmark [4], wird aber nicht mehr für die Werte dieses Projekts verwendet: feste einzelne Anfrage mit 10 Output-Tokens und inkonsistente Zeilen für Modelle über 80 GB. EcoLogits liefert einen unabhängigen GenAI-API-Inferenz-Schätzer [5], ist hier aber keine Wertquelle. Methodik 0.11.0 leitet die Energie aus dem ML.ENERGY Leaderboard [9] ab: gemessene GPU-Energie auf H100/B200 mit vLLM über viele Nebenläufigkeitsstufen. CodeCarbon ist das gemeinsame lokale Mess-Substrat, das mehreren der zitierten Benchmarks zugrunde liegt [6].

Jegham et al. (2025) benchmarkten Energie, Wasser und Kohlenstoff über mehr als dreißig Modelle unter realistischen Infrastrukturbedingungen und dokumentierten, dass Workloads mit langen Prompts 30+ Wh pro Query überschreiten können [7]. Ihre Ergebnisse motivieren direkt die bewusst weiten Unsicherheitsbereiche, die in dieser Schätzpipeline durchgängig angewendet werden.

Die oben genannten Arbeiten liefern die empirische Grundlage und das methodische Vorbild für die hier verwendeten Gleichungen, Bereiche und Provenienzregeln. Wichtige Lücken bleiben ungeschlossen: dynamisches Batching und Echtzeit-Auslastungsregime, MoE-Routing-Overhead sowie eine standardisierte, auditierbare Beschaffungsmethodik für embodied-Carbon-Faktoren. Diese Limitationen werden als explizite künftige Arbeitsrichtungen anerkannt. Das Dashboard erzeugt Schätzungen mit Unsicherheitsbereichen; es erhebt keinen Anspruch auf direkte Messgenauigkeit.

## 13. Literaturverzeichnis

[1] Strubell, Ganesh, McCallum (2019). Energy and Policy Considerations for Deep Learning in NLP. https://arxiv.org/abs/1906.02243
[2] Luccioni, Viguier, Ligozat (2023). Estimating the Carbon Footprint of BLOOM. https://arxiv.org/abs/2211.02001
[3] Faiz et al. (2023). LLMCarbon: Modeling the End-to-End Carbon Footprint of LLMs. https://arxiv.org/abs/2309.14393 (code: https://github.com/SotaroKaneda/MLCarbon)
[4] Hugging Face AI Energy Score. https://huggingface.co/spaces/AIEnergyScore/Leaderboard
[5] EcoLogits. https://ecologits.ai/
[6] CodeCarbon. https://github.com/mlco2/codecarbon
[7] Jegham et al. (2025). How Hungry is AI? Benchmarking Energy, Water, and Carbon Footprint of LLM Inference. https://arxiv.org/abs/2505.09598
[8] Li et al. (2023). Making AI Less "Thirsty": Water Footprint of LLMs. https://arxiv.org/abs/2304.03271
[9] ML.ENERGY Leaderboard. https://arxiv.org/abs/2601.22076; https://arxiv.org/abs/2505.06371 (gepinnter Leaderboard-Commit 2bdd007)
[10] Elsworth et al. (2025). Measuring the environmental impact of delivering AI at Google Scale. https://arxiv.org/abs/2508.15734

## 14. Literatur-Kreuzvalidierung & Zitate (Phase 6P)

Dieses Projekt führt eine strukturierte, automatisierte Kreuzvalidierung seiner Energie-Bänder pro Anfrage (und der abgeleiteten CO₂-Bänder) gegen unabhängig veröffentlichte Literatur-Anker durch. Die Routine liegt in `pipeline/validate_literature.py` und wird vom maschinenlesbaren Register `data/validation/literature_anchors.yaml` gesteuert.

### Anker und Herkunft
- Jeder Anker erfasst eine exakte veröffentlichte Zahl (oder einen Kurzprompt-Repräsentanten) als `{low, mid, high}`-Toleranzband, plus (falls verfügbar) einen `co2_g_per_query`-Mittelwert.
- Jeder Zahlenwert trägt eine `source_id`, die in `data/provenance/sources.yaml` unter dem eigenen `LIT-*`-Namensraum auflösbar sein **muss** (BLOOM, Gemini, OpenAI-Blogaussage, Jegham). Das Test-Gate `tests/test_literature_anchors.py` prüft die Auflösbarkeit aller Anker.
- `LIT-OPENAI` (0,34 Wh „durchschnittliche Anfrage", Altman-Blog vom 10.06.2025) ist ausdrücklich `verified: false` und wird nur als reiner Report-Anker geführt; bis eine peer-reviewte Quelle den Blogbeitrag ersetzt, wird keine harte Band-Assertion dagegen ausgeführt.

### Modellabgleich und Herleitung pro Anfrage
Für jeden Anker: Lokalisierung vergleichbarer Modelle in der `latest.json` des Tages über `model_match` (`params_b_gte`+`dense`/`family`), bei Bedarf via `model_crosswalk.yaml` (`params_b`/`active_params_b`); fehlt ein exaktes dichtes Hochparametermodell, Rückgriff auf das `parameter_class_fallback`-Band aus `intensity.yaml`; Skalierung von `wh_per_output_token` mit `query_output_tokens` ergibt das Wh/Anfrage-Band; bei `co2_g_per_query` paralleles CO₂-Band über `pue` und `carbon_intensity_gco2_kwh`; Containment-Prüfung `band.low <= anchor_mid <= band.high`, Out-of-Band (flag) als explizites Finding, nie still akzeptiert. Ausgabe: `data/output/validation.json`, ein Datensatz je Anker.

### Warum die Routine wichtig ist
Literaturzahlen unterscheiden sich aus gut verstandenen Gründen: BLOOM (arXiv:2211.02001) ist Vollkosten (dynamisch+idle+embodied) für ein 176-B-Modell auf französischer Netzhardware; dieses Projekt hat keinen separaten Leerlauf-Term — der Server-Overhead (E-OVERHEAD-GOOGLE) enthält Leerlaufmaschinen in mid/high, und Embodied Carbon ist ein separater Verhältnis-Term; der Gemini-Bericht (arXiv:2508.15734) nennt einen niedrigen Median (0,24 Wh) auf hochoptimierten Stacks, während unsere Closed-Modell-Zeilen `parameter_class_fallback`-Bänder nach Gesamtparametern (`E-CLASS-T-*`) nutzen, weil Parameter/Hardware/RZ-Effizienz nicht offengelegt sind; Jegham (arXiv:2505.09598) dokumentiert Kurzanfragen (0,42 Wh) und Langprompt-Extreme (29 Wh) — Ausreißer werden erwartungsgemäß geflaggt; Strubell (arXiv:1906.02243) begründete den ursprünglichen Aufruf zur Energieberichterstattung; LLMCarbon/Faiz (arXiv:2309.14393) lieferte mit dem 24–35-%-Embodied-Anteil die Grundlage für C-EMBODIED; die E-Serie stammt aus dem ML.ENERGY-Benchmark und Gesamtparameterklassen, AI Energy Score und EcoLogits sind keine Wertquellen mehr. Out-of-Band-Anker sind Designsignale, keine Fehler.

## 15. vNext-Vertiefungen (Stufen / physisches Embodied / MoE-Energie / Regime / ESG-Export)

**Nicht unterscheidbare Stufen (6m).** Da das CO₂-Ranking pro Modell unter plausiblen Alternativannahmen instabil ist (siehe `totals.fairness.rank_stability`), gruppiert der Index Modelle mit überlappenden `{low, high}`-CO₂-Bereichen zu nicht unterscheidbaren *Stufen* (`pipeline/fairness.py:indistinguishable_tiers` → `totals.tiers`). Stufe 1 ist der Bereich mit der geringsten Wirkung; Stufen stehen im Vordergrund, exakte Ränge sind zweitrangig. Mit den aktuellen reinen Fallback-Daten kollabieren alle Spitzenmodelle zu einer einzigen Stufe — eine ehrliche Widerspiegelung der veröffentlichten Low-to-High-Gesamtspanne von etwa **350–660× pro Datum**, die überwiegend vom Energieband getrieben wird, kein Mangel.

**Physische Embodied-Gegenprüfung (6n).** Neben dem Verhältnis-Proxy (C-EMBODIED) folgt ein zweiter, physisch fundierter Schätzer (`pipeline/embodied.py`) LLMCarbon: `embodied_kg = Die-Fläche_cm² × CPA_kgCO₂/cm² × (GPU-Stunden / Lebensdauer-Stunden) / Auslastung`, mit GPU-Stunden aus betrieblicher Energie ÷ GPU-Leistung. Hardware-Konstanten (Die-Fläche, CPA, TDP, Lebensdauer, Auslastung je GPU-Klasse) sind in `data/assumptions/hardware_embodied.yaml` im `H-*`-Namensraum belegt. Beide Schätzer werden berichtet; ihre Spanne ist die Embodied-Methodenunsicherheit.

**Energieklassen nach Gesamtparametern (Methodik 0.11.0).** Das Parameterklassen-Band wird auf **Gesamtparameter** geschlüsselt (`E-CLASS-T-*`, `min_total_params_b` / `max_total_params_b`), nicht auf aktive Parameter. Die Klassenregel wurde während des Entwurfs einmal geändert: Nach der Aktivparameter-Regel bestand der Verkehr in der alten 15–30B-Aktivklasse vollständig aus MoE-Modellen mit mindestens 320B Gesamtparametern, während die Referenzmodelle dieser Klasse ein 27B-dichtes Modell enthielten, sodass die Referenzen nicht zum Verkehr passten; stattdessen wurden Gesamtparameter gewählt. Das Ergebnis hängt stark von dieser Wahl ab: Am 22.12.2026 liegt die Headline bei etwa 2.717 t mit aktiven Parametern gegenüber etwa 6.518 t mit Gesamtparametern. Sechs Modelle haben eine direkte ML.ENERGY-Messung (`ml_energy`), alles andere nutzt das Klassenband. Die frühere Aktivparameter-Regel (6q) ist Historie.

**Dynamisches Regime / Batching (6o).** Fixes Wh/Token ignoriert Batchgröße, KV-Cache und Prefill/Decode-Nichtlinearität. Ein belegter Regime-Multiplikator (`data/assumptions/regime_factors.yaml`, `R-*`-Namensraum) macht kurz→lang Prompt und niedrig→hoch Batch einstellbar; die Beziehung ist monoton (längerer Prompt / kleinerer Batch → höhere Energie) und über die What-If-Simulator-Schieberegler interaktiv zugänglich.

**ESG / CSRD Scope-2-Export (6r).** `pipeline/output.py` erzeugt `data/output/esg_export.json` und bildet standortbasierte (`totals.co2_kg`) und marktbasierte (`totals.co2_kg_market`) Werte auf das GHG-Protocol-Scope-2-Dual-Reporting plus eine ESRS-E1-artige Position ab. Der Scope-/Unsicherheitshinweis des Projekts ist wortgetreu und unentfernbar in jedes Exportartefakt eingebettet; es werden keine neuen Zahlen erzeugt. Ein Download steht in der Web-UI bereit.
