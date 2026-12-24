[English](DATA_SCHEMAS.md) | [中文](DATA_SCHEMAS_zh.md) | [Deutsch](DATA_SCHEMAS_de.md)

# docs/DATA_SCHEMAS.md

每个工件形状的单一事实来源。如果某个阶段需要更改形状，请在同一提交中编辑此文件。以下所有字段名称均为规范名称 — 逐字使用。

## 约定

- **Range** 始终为 `{"low": number, "mid": number, "high": number}` 且 `low ≤ mid ≤ high`。
- Token 计数为整数。能量单位 **kWh**。碳强度单位 **gCO₂eq/kWh**。排放单位 **kg CO₂eq**。
- `origin` ∈ `{ "CN", "US", "EU", "OTHER" }`。`open_or_closed` ∈ `{ "open", "closed" }`。
- `flags` 词汇表：`UNKNOWN_MODEL`、`FALLBACK_ENERGY_CLASS`、`FALLBACK_GRID_ANNUAL`、`CLOSED_MODEL_ASSUMED`、`UNMAPPED_SLUG`、`ASSUMED_REGION`、`MARKET_RESIDUAL_FLOOR`、`UNKNOWN_SIZE_ASSUMED_LARGE`（未披露模型大小按最大总参数类别 E-CLASS-T-LARGE 假设）、`ON_FRONTIER`、`FALLBACK_CAPABILITY`、`LOW_CONFIDENCE_GAP`、`NO_FRONTIER_REFERENCE`。0.11.0 已移除：`FALLBACK_ENERGY_BAND_GAP` 和 `IDLE_INCLUDED`。（`ILLUSTRATIVE_SAMPLE` 仅可能出现在 scratch/dev 中 —— **绝不** 出现在已发布工件中。）

---

## 1. `data/output/latest.json`（以及 `data/output/history/{date}.json`）

```jsonc
{
  "methodology_version": "0.11.0",
  "generated_at": "2026-06-15T00:00:00Z",      // volatile; 排除在 golden-file 测试之外
  "data_date": "2026-06-14",                    // 其所反映的 OpenRouter 日
  "source_citation": "Source: OpenRouter (openrouter.ai/rankings), as of 2026-06-14",
  "scope_note": "Estimated CO2 footprint of LLM-inference traffic visible through OpenRouter. NOT global data-center emissions. All figures are estimates with uncertainty.",
  "assumptions": {                              // v0.2 跨领域因子的快照
    "input_output_ratio": "80:20",              // A2; 见 ASSUMPTIONS.md
    "pue_band": "1.1 / 1.25 / 1.56",            // A4（修订为区间）
    "prefill_alpha": "0.1 / 0.2 / 0.3",         // E-PREFILL
    "embodied_ratio_of_operational": "0.28 / 0.39 / 0.54", // C-EMBODIED
    "water_l_per_kwh": "onsite 0.3/0.9/1.8 + offsite EWIF 2.0/3.14/4.35"  // W-WATER
  },
  "sources": [                                    // Phase 6G: 当日数字引用的紧凑来源条目
    { "id": "C-GRID-EGRID", "title": "eGRID2022", "publisher": "US EPA", "url": "https://www.epa.gov/egrid", "version": "2022", "accessed": "2026-06-14" }
  ],
  "models": [
    {
      "slug": "vendor/model-x",
      "display_name": "Example Model",
      "origin": "CN",
      "open_or_closed": "open",
      "total_tokens": 0,                        // prompt + completion，由 OpenRouter 报告
      "est_output_tokens": 0,                   // 通过 input_output_ratio 推导
      "wh_per_output_token": { "low": 0.0000953, "mid": 0.000571, "high": 0.0150 },  // 示例 E-CLASS-T-LARGE 服务器整体 IT 区间（包含服务器开销因子，PUE 之前）
      "energy_kwh": { "low": 0, "mid": 0, "high": 0 },  // 预填充之后、PUE 之前（服务器开销已包含在 wh_per_output_token 中）
      "energy_source": "parameter_class_fallback",  // ml_energy | parameter_class_fallback
      "energy_source_id": "E-CLASS-T-LARGE",    // 此能耗数字的来源键 -> sources.yaml
      "region": "us-east",
      "carbon_intensity_gco2_kwh": 380,
      "grid_source": "electricity_maps_live",   // electricity_maps_live | eia_live | annual_factor
      "grid_source_id": "GRID-EM-LIVE",         // 此电网数字的来源键 -> sources.yaml
      "pue": 1.25,                              // 代表性标量（A4 区间的中值）
      "co2_kg": { "low": 0, "mid": 0, "high": 0 },                 // 运营，基于位置
      "co2_kg_embodied": { "low": 0, "mid": 0, "high": 0 },        // C-EMBODIED（摊销制造）
      "co2_kg_total": { "low": 0, "mid": 0, "high": 0 },           // 运营 + 嵌入式（全生命周期）
      "co2_kg_market": { "low": 0, "mid": 0, "high": 0 },          // 基于市场（供应商可再生匹配）
      "wue": 4.04,                              // 代表性合并 L/kWh（W-WATER）
      "water_liters": { "low": 0, "mid": 0, "high": 0 },
      "flags": []
    }
  ],
  "totals": {
    "total_tokens": 0,
    "uncovered_tokens": 0,                       // OpenRouter "other" 聚合，未单独建模
    "modeled_traffic_fraction": 0.0,             // (total_tokens - uncovered) / total_tokens；量化范围诚实度
    "precision": {                               // Phase 6F: 估算层级诚实度（报告现有 energy_source/grid_source 标志；无新来源数字）
      "energy_measured_fraction": 0.0,           // 历史字段名；旧输出表示模型特定的项目估算，新版表示 ml_energy 基准测量按 token 加权的份额
      "energy_class_fallback_fraction": 1.0,     // 与 energy_measured_fraction 合计为 1.0
      "grid_live_fraction": 0.0,                 // 按 token 加权；electricity_maps_live ÷ 已建模 token
      "grid_annual_fallback_fraction": 1.0,      // 与 grid_live_fraction 合计为 1.0
      "models_measured": 0, "models_total": 50, "grid_live_models": 0  // 计数伴随物；“测量” = ml_energy 基准值，不是在提供商处测量
    },
    "mapped_traffic_fraction": 0.0,              // Phase 6E: (total - uncovered - unmapped) / total；匹配到 crosswalk 条目的诚实比例
    "unmapped_tokens": 0,                        // Phase 6E: 热门列表中不在 model_crosswalk.yaml 的 slug 上的 token（标记 UNMAPPED_SLUG，绝不静默归桶）
    "unmapped_traffic_fraction": 0.0,            // Phase 6E: unmapped_tokens / total_tokens
    "unmapped_slugs": [ { "slug": "vendor/new-x", "total_tokens": 0 } ],  // Phase 6E 维护待办：将这些添加到 crosswalk（按 token 降序）
    "co2_kg": { "low": 0, "mid": 0, "high": 0 },
    "co2_kg_embodied": { "low": 0, "mid": 0, "high": 0 },   // C-EMBODIED 总计
    "co2_kg_total": { "low": 0, "mid": 0, "high": 0 },      // 运营 + 嵌入式总计
    "by_origin": { "CN": { "co2_kg": {"low":0,"mid":0,"high":0} } },
    "by_open_closed": { "open": { "co2_kg": {"low":0,"mid":0,"high":0} }, "closed": { "co2_kg": {"low":0,"mid":0,"high":0} } },
    "fairness": {                                 // Phase 6I
      "rank_stability": {
        "by_co2":        { "top_n": 10, "ranks_changed": 0, "max_displacement": 0 },
        "by_efficiency": { "top_n": 10, "ranks_changed": 0, "max_displacement": 0 }
      },
      "unweighted": { "co2_kg": { "low": 0, "mid": 0, "high": 0 } }  // 每模型等权重均值 = totals.co2_kg / N（“平均已建模模型足迹”）；与流量加权总数不同的数字，因此标题不会被读作某一个热门模型的工件（FAIRNESS.md §4）
    }
  }
}
```

正式的 JSON Schema 位于 `schemas/output.schema.json`（Phase 3 创建），任何写入前均须验证。

---

## 2. `data/crosswalk/model_crosswalk.yaml`（仅身份）

```yaml
- openrouter_slug: "minimax/minimax-m2.5"
  display_name: "MiniMax M2.5"
  origin: "CN"
  open_or_closed: "open"
  energy_source: "parameter_class_fallback"   # ml_energy | parameter_class_fallback
  params_b: 230                       # 总参数（十亿），若已知；否则 null
  active_params_b: 10                 # MoE 活跃参数，若适用；否则 null
  assumed_provider: "minimax"         # 用于闭源模型的区域/PUE 查找
  assumed_region: "us-east"           # 进入 Electricity Maps 区域 / annual_factors.yaml 的键
```

规则：仅身份 + 分配。**此处无能耗数字** —— 这些位于 §3。

---

## 3. 能耗证据：`data/energy/evidence.yaml` 与 `data/energy/intensity.yaml`

**`data/energy/evidence.yaml`** 为手工维护。它保存派生值（六个直接测量模型的逐模型基准值，以及总参数类别值）和固定的 ML.ENERGY 来源、链接及原始排行榜文件的 sha256 校验和。只提交派生值、链接、校验和与抓取步骤——从不提交原始文件（见 ASSUMPTIONS.md §E）。

**`data/energy/intensity.yaml`** 由 `python -m pipeline.energy_evidence --write` 从证据文件**生成**。`python -m pipeline.energy_evidence --fetch DIR` 会把固定的原始文件下载到 `DIR`，校验 sha256 并重新计算派生值。不要手工编辑 `intensity.yaml`。

```yaml
models:                               # 仅直接测量的模型（energy_source: ml_energy）
  - openrouter_slug: "..."            # 六个模型；见 ASSUMPTIONS.md#E-MLENERGY-MEASURED
    wh_per_output_token: { low: ..., mid: ..., high: ... }
    source: "ML.ENERGY benchmark; see ASSUMPTIONS.md#E-MLENERGY-MEASURED"
    source_id: "E-MLENERGY-MEASURED"

parameter_class_fallback:             # 总参数类别；也是未知模型的回退
  - min_total_params_b: 0
    max_total_params_b: 40
    wh_per_output_token: { low: 0.0000126, mid: 0.0000571, high: 0.000753 }
    source: "ASSUMPTIONS.md#E-CLASS-T-SMALL"
    source_id: "E-CLASS-T-SMALL"
  - min_total_params_b: 40
    max_total_params_b: 200
    wh_per_output_token: { low: 0.0000174, mid: 0.000184, high: 0.00230 }
    source: "ASSUMPTIONS.md#E-CLASS-T-MID"
    source_id: "E-CLASS-T-MID"
  - min_total_params_b: 200
    max_total_params_b: null          # 开区间上界（总参数 > 200B）
    wh_per_output_token: { low: 0.0000953, mid: 0.000571, high: 0.0150 }
    source: "ASSUMPTIONS.md#E-CLASS-T-LARGE"
    source_id: "E-CLASS-T-LARGE"
```

类别键为 `min_total_params_b` / `max_total_params_b`（总参数，而非激活参数）。类别 low/high 是家族的极值：包络，不是置信区间。类别表中的 `wh_per_output_token` 数值是包含服务器开销因子（`E-OVERHEAD-GOOGLE`）、在 PUE 之前的服务器整体 IT 能耗。该因子在 `pipeline.energy_evidence` 中一次应用（`Wh = GPU J per output token / 3600 × overhead_factor`）；流水线不会再次应用。未披露模型大小选择 `E-CLASS-T-LARGE` 并添加标志 `UNKNOWN_SIZE_ASSUMED_LARGE`。不在六个直接测量模型中的使用 `energy_source: parameter_class_fallback`。

**精度字段的含义。** 0.11.0 之前，历史字段 `energy_measured_fraction` 统计的是模型特定的**项目估算**，不是直接测量。0.11.0 中 `energy_source: ml_energy` 表示 ML.ENERGY 基准环境中的直接测量，**不是在提供商处**测量；`energy_measured_fraction` 与 `models_measured` 保留旧名称，表示使用该基准的行的 token 加权份额与数量。其补集是 `energy_class_fallback_fraction`（`parameter_class_fallback`）。

---

## 3a. `data/output/sensitivity.json` — `default_choices`

`sensitivity.json` 携带 `headline_co2_kg_mid` 与 `default_choices`。在方法学 0.11.0 中，条目 `energy_band_gap` 被替换为 **`energy_unknown_size`**：`source_id` 为 `E-CLASS-T-LARGE`，即未披露大小模型的默认类别区间，备选为 `E-CLASS-T-SMALL` 与 `E-CLASS-T-MID`。每个条目报告模型数量、其占主指标 CO₂ 中值的份额（`co2_mid_share`），以及仅将该默认值换为各备选时的主指标中值。`unmapped_grid` 条目（`C-GRID-UNMAPPED-ANNUAL`）机制不变。
## 4. `data/assumptions/closed_models.yaml`（不透明提供商的假设）

```yaml
- provider: "openai"
  models: ["openai/gpt-..."]
  assumed_cloud: "azure"
  assumed_region: "us-east"
  assumed_gpu: "H100"
  pue: 1.2
  source: "ASSUMPTIONS.md#DC-OPENAI"
```

---

## 5. `data/grid/annual_factors.yaml`（回退电网强度）

```yaml
- region: "us-east"
  gco2_per_kwh: 380
  year: 2022
  source: "EPA eGRID2022"
- region: "europe-west"
  gco2_per_kwh: 230
  year: 2024
  source: "Ember 2024"
```

`region` 值在 §2/§4/§5 间共享键，必须与您查询实时的 Electricity Maps 区域匹配。

以上每个数值记录还携带一个 `source_id`（或 `source_ids`），可解析到 §6 —— 参见来源门禁。

---

## 6. `data/provenance/sources.yaml`（来源注册表 —— Phase 6G）

`data/**/*.yaml` 中每个数值记录的单一事实来源。

每个数值记录携带一个 `source_id`（字符串）或 `source_ids`（列表），**必须** 解析到此处的一个 `id`，否则构建失败（`pipeline/provenance.py` → `unsourced_numbers`，在 CI 和作为 pytest 门禁运行）。ID 在存在时复用 `docs/ASSUMPTIONS.md` 方案（`A*` / `E*` / `C*` / `DC*` / `V*`）。

```yaml
- id: "C-GRID-EGRID"
  title: "eGRID2022"
  publisher: "US EPA"
  url: "https://www.epa.gov/egrid"
  version: "2022"
  accessed: "2026-06-14"
  locator: "US average output emission rate"   # 页/表/节指针
  license: "public domain (US gov)"
  claim: "annual-average US grid emission factor"  # 简短释义，绝不逐字引用
```

**版权：** `claim` 始终为简短释义 + 定位器，绝不复制来源文本；门禁限制 `claim` 长度。实际被当日数字引用的条目的紧凑子集 `{id, title, publisher, url, version, accessed}` 被输出到 `latest.json` `sources[]`（§1），且每个模型携带 `energy_source_id` / `grid_source_id`，因此每个已发布数字均可端到端追溯。

---

## 7. `data/output/manifest.json`（运行清单 —— Phase 6H）

```jsonc
{ "runs": [ {
    "data_date": "2026-06-14",
    "code_git_sha": "abc123",
    "methodology_version": "0.5.0",
    "tool_versions": { "python": "3.11.x" },
    "inputs": { "openrouter.json": "sha256:...", "grid/us-east.json": "sha256:..." },
    "output_sha256": "sha256:..."
} ] }
```

快照（位于 `data/raw/snapshots/{data_date}/` 下）是运行的**输入**，而非已发布工件。保留策略：保留仓库中最近 N 天的快照；归档或丢弃更早的。每个 `sha256:` 值是对相应快照文件（或在电网响应位置使用的年因子回退记录）*精确*字节的摘要。
