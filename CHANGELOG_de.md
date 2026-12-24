# Änderungsprotokoll (Changelog)

[English](CHANGELOG.md) | [中文](CHANGELOG_zh.md) | [Deutsch](CHANGELOG_de.md)

Alle bemerkenswerten Änderungen an diesem Projekt werden in dieser Datei dokumentiert.

## [Unreleased]

### Hinzugefügt
- `sensitivity.json` enthält jetzt `headline_co2_kg_mid` und `default_choices`: Sie zeigen den Anteil des Headline-CO₂-Mittelwerts aus dem `E-CLASS-GAP`-Energieband und dem Standardwert für nicht zugeordnete Netze sowie den Headline-Mittelwert bei Austausch nur dieses Standardwerts (#149).
- Die Übersichts- und Methodikseiten zeigen einen Hinweis „Standardwerte hinter dem Headline-Wert“ mit Anteil und Sensitivität beider Standardwerte (#149).
### Geändert
- Energieangaben in `data/energy/intensity.yaml` werden in Dokumentation, Provenienz und Web-UI als Projektschätzungen, nicht als Benchmark-Messungen beschrieben; Datenfeldnamen (`energy_measured_fraction`, `models_measured`, Tier-Wert `measured`) und Registry-Titel bleiben aus Kompatibilitätsgründen unverändert.
- Eingabelisten (Crosswalk, Closed Models, Vendor Claims) und der Marktrest-Floor schlagen jetzt fehl (fail closed), statt still auf leere Listen oder Standardwerte zurückzufallen (#149).
- Der `Q-AAII-V41`-Fähigkeits-Snapshot (Artificial Analysis Intelligence Index v4.3.2) ist in `data/provenance/sources.yaml` und `data/model_capability.yaml` seit 2026-12-23 als `frozen` markiert, weil AA auf v5.1 umgestiegen ist und für diese Modelle keine Scores mehr veröffentlicht; das Freshness-Gate schlägt weiter für alle `E-*`-Quellen an, und die Frontier-Seite zeigt einen Hinweis zum eingefrorenen Snapshot (#285).
- Keine veröffentlichten Zahlen ändern sich.

## [0.10.0] - 2026-09-30 (Energiebandlücke & nicht zugeordneter Netz-Fallback)
### Geändert
- **Neues `E-CLASS-GAP` Fallback-Band für 15 < aktive Parameter ≤ 30B** (0.0005 / 0.00245 / 0.012 Wh pro Ausgabe-Token), eingeklammert von den Klassen SMALL und LARGE; Bänder enthalten jetzt `min_active_params_b`. Zuvor fielen Modelle mit 16B/18B aktiven Parametern in E-CLASS-LARGE, das für 30–100B bestimmt ist (#149).
- **Nicht zugeordnete Slugs verwenden einen breiten jährlichen Netzfaktor** (`C-GRID-UNMAPPED-ANNUAL`), der alle benannten Regionen umfasst, anstatt standardmäßig das Live-Netz für US-Ost zu verwenden. Nicht zugeordnete Modelle erhalten die Flags `ASSUMED_REGION` und `CLOSED_MODEL_ASSUMED`, und ihr Datenverkehr wird von `grid_live_fraction` ausgeschlossen (#149).

## [0.6.2] - 2026-06-16 (Phase 7 - Deutsch)
### Hinzugefügt
- Dreisprachige Unterstützung (EN, ZH, DE) mit Deutsch als Standard im Dashboard.
- Hinzufügen von `CHANGELOG_de.md` und `README_de.md`, um die Anforderung zu erfüllen, dass alle drei Sprachen bei Updates synchronisiert sein müssen.
- Sprachumschalter in der Benutzeroberfläche von Schaltflächen zu einem Dropdown-Menü (`<select>`) geändert.

## [0.7.0] - 2026-06-16 (vNext: Genauigkeit & Abdeckung)
### Hinzugefügt
- **Gemessene Energie + Idle (6J)**: Die Pipeline nutzt nun gemessene Intensitäten von AI Energy Score / EcoLogits vor dem Fallback, plus einen optionalen `E-IDLE`-Always-on-Term. `energy_measured_fraction` steigt von 0,0 auf ≈0,29 (3 von 50 Modellen, token-gewichtet).
- **Ranking → Stufen (6M)**: Modelle mit überlappenden `{low,high}`-CO₂-Bereichen werden zu nicht unterscheidbaren `totals.tiers` gruppiert; Stufen stehen im Vordergrund, exakte Ränge sind zweitrangig.
- **Physischer Embodied-Schätzer (6N)**: LLMCarbon-Stil `Die-Fläche × CPA × GPU-Stunden/Lebensdauer/Auslastung` (`pipeline/embodied.py`), neben dem Verhältnis-Proxy berichtet, mit Methodenspanne.
- **Literatur-Kreuzvalidierung (6P)**: `validate_literature.py` + `literature_anchors.yaml` → `validation.json`; BLOOM/Gemini bestehen, OpenAI 0,34 Wh nur als Report (Blog), Jegham-Langprompt geflaggt.
- **MoE-bewusste Energie (6Q)**: Parameterklassen-Fallback auf `active_params_b` (nicht Gesamt) geschlüsselt.
- **Dynamisches Regime / Batching (6O)**: belegter Regime-Multiplikator (`regime_factors.yaml`) + What-If-Schieberegler für Prompt-Länge/Batch.
- **ESG- / CSRD-Scope-2-Export (6R)**: `esg_export.json` + Web-Download, der standort-/marktbasierte Summen auf GHG-Protocol-Scope-2-Dual-Reporting + ESRS-E1 abbildet, mit unentfernbarem Hinweis.
- Vollständige zh/de-Lokalisierung der neuen Stufen-, Regime- und ESG-UI-Oberflächen + Methodik §14–§15.

## [0.6.1] - 2026-06-16 (Phase 7)
### Hinzugefügt
- Vollständige chinesische (ZH) Lokalisierung für die Benutzeroberfläche (`web/src/lib/i18n.ts`).

### Geändert
- Textkontrast für bessere Lesbarkeit auf der Website erhöht.
- Das Theming der Benutzeroberfläche wurde in Richtung „Premium Dark ESG“ weiterentwickelt.

## [0.6.0] - 2026-06-16 (Phase 6)
### Hinzugefügt
- „What If“-Simulator (Was-wäre-wenn-Simulator) für Sensitivitätsanalysen.
- Strengere Versionsverfolgung und Methodik-Richtlinien.

## [0.5.0] - 2026-06-15 (Phase 5)
### Hinzugefügt
- Thesis-grade `docs/methodology.md` mit detaillierten Formeln, Konstanten und Quellen.
- GitHub Actions CI für tägliches Datenabrufen und automatisiertes Deployment zu GitHub Pages.

## [0.4.0] - 2026-06-15 (Phase 4)
### Hinzugefügt
- Vite + React statisches Frontend-Dashboard.
- `build_outputs.py` zum Aggregieren der Pipeline-Ausgabe in `latest.json` und `timeseries.json`.

## [0.3.0] - 2026-06-15 (Phase 3)
### Hinzugefügt
- Integration der Kohlenstoffintensität des Stromnetzes (Electricity Maps und jährliche Fallbacks).
- What-If-Szenario-Simulator für räumliche Workload-Verschiebung.

## [0.2.0] - 2026-06-15 (Phase 2)
### Hinzugefügt
- Energie-Schätzlogik (`estimate_energy.py`) mit Fallback-Mechanismen basierend auf Modell-Parameterklassen.

## [0.1.0] - 2026-06-15 (Phase 1)
### Hinzugefügt
- Daten-Ingestion-Pipeline (`fetch_openrouter.py`) für OpenRouter-Rankings.

## [0.0.1] - 2026-06-15 (Phase 0)
### Hinzugefügt
- Projekt-Gerüst, `PLAN.md`, `CLAUDE.md` und initiale strukturelle Constraints.
