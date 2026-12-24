# 更新日志 (Changelog)

[English](CHANGELOG.md) | [中文](CHANGELOG_zh.md) | [Deutsch](CHANGELOG_de.md)


本项目的所有显著变更均记录于此文件。格式参考 [Keep a Changelog](https://keepachangelog.com/)。

## [0.11.0] - 2026-12-24（ML.ENERGY 能耗基础）
### 变更
- **能耗基础替换。** 每输出 token 能耗现来自 ML.ENERGY 基准（六个直接测量模型，其余按总参数类别估算）；详情见 ASSUMPTIONS.md。这取代了此前无法复现的项目估算。
- **按总参数分类。** E-CLASS-T-SMALL、E-CLASS-T-MID 和 E-CLASS-T-LARGE 取代激活参数区间；未披露大小按 E-CLASS-T-LARGE 假设（`UNKNOWN_SIZE_ASSUMED_LARGE`）。数值为包含服务器开销因子、PUE 之前的整机 IT 能耗。
- **服务器开销与预填充。** Google 服务器开销因子（E-OVERHEAD-GOOGLE）在 `pipeline.energy_evidence` 中一次应用并已包含在 `wh_per_output_token` 中；流水线不会再次应用。E-PREFILL 保持 0.1/0.2/0.3，仍受基准提示部分重复计算的说明约束。DeepSeek 交叉检查的上界为：若每节点功耗不超过 10.2 kW（假设），每个输出 token 至多约 1.19 J。
- **类别规则在设计期间改过一次。** 按激活参数规则时，15–30B 激活参数类别中的流量全部是总参数至少 320B 的混合专家（MoE）模型，而该类别的参考模型包含一个 27B 稠密模型，因此参考值与流量不匹配，规则因而改为按总参数分类。影响很大：2026-12-22 的主指标在激活参数下约为 2,717 t，在总参数下约为 6,518 t，因此结果强烈依赖这一选择。
- **2026-12-22 的主指标** 从约 33,298 t（5,705–217,866）变为约 6,518 t（717–279,021）。历史已重新生成。
- **敏感度默认值替换。** `energy_band_gap` 在 `sensitivity.json` `default_choices` 中被 `energy_unknown_size`（`E-CLASS-T-LARGE`）替换；`sensitivity.json` 还包含 `headline_co2_kg_mid`（#149）。
- **能耗证据文件。** `data/energy/evidence.yaml` 保存带固定来源的手工维护派生值，`data/energy/intensity.yaml` 由 `python -m pipeline.energy_evidence --write` 生成（`--fetch DIR` 校验 sha256 并重新计算）；只提交派生值、链接、校验和与抓取步骤。
- **文档更新**至 0.11.0 基础（方法学、假设、模式、README）。
### 移除
- 旧能耗 ID（项目估算与激活参数类别条目，包括 E-CLASS-SMALL/GAP/LARGE、E-METHOD、E-IDLE、E-LLAMA-31-8B、E-QWEN25-72B、E-MISTRAL-7B、E-MINIMAX-*、E-DEEPSEEK-*、E-CLAUDE-35-SONNET）和标志 `FALLBACK_ENERGY_BAND_GAP`、`IDLE_INCLUDED`。
- AI Energy Score 不再用于取值：固定的单次请求、10 个输出 token、超过 80 GB 的模型行不一致。
### 此前未发布的变更
以下此前未发布的条目属于 0.11.0。

#### 新增
- `sensitivity.json` 新增 `headline_co2_kg_mid` 与 `default_choices`，展示主指标 CO₂ 中值有多少来自 `E-CLASS-GAP` 能耗区间（已在同一版本中被替换）与未映射模型电网默认值，以及在仅替换该默认值时的主指标中值 (#149)。
- 网页概览页和方法论页新增“主指标背后的默认值”说明，标出两项默认值的占比与敏感度 (#149)。
#### 变更
- `data/energy/intensity.yaml` 中的能耗数值在文档、溯源信息与网页中统一表述为本项目估算而非基准测量；数据字段名（`energy_measured_fraction`、`models_measured`、层级值 `measured`）与注册表标题保持不变以兼容。
- 输入列表（crosswalk、closed models、vendor claims）以及市场残差下限改为 fail closed：文件不可读、格式错误或缺少键时直接中止运行，不再静默回退为空列表或默认值 (#149)。
- `Q-AAII-V41` 能力快照（Artificial Analysis Intelligence Index v4.3.2）在 `data/provenance/sources.yaml` 与 `data/model_capability.yaml` 中标记为自 2026-12-23 起冻结，因为 Artificial Analysis 已升级至 v5.1 且不再为这些模型公布分数；新鲜度门禁仍对所有 `E-*` 来源告警，前沿页面显示冻结快照说明 (#285)。
- 这些较早的更改未改变已发布的数字。
## [0.10.0] - 2026-09-30 (能耗区间 Gap 与未映射模型电网 Fallback)
### 变更
- **新增 `E-CLASS-GAP` 15-30B 激活参数能耗区间**（0.0005 / 0.00245 / 0.012 Wh/输出 Token），介于 SMALL 和 LARGE 之间；原有的能耗阶梯现附带 `min_active_params_b`。在此之前，16B/18B 激活参数的模型会落入适用于 30–100B 的 E-CLASS-LARGE 区间 (#149)。
- **未映射模型（Unmapped slugs）改用宽泛的年度电网因子**（`C-GRID-UNMAPPED-ANNUAL`），区间涵盖所有已知地区，而不再默认使用美东实时电网（US-East live）。未映射模型将被附加 `ASSUMED_REGION` 和 `CLOSED_MODEL_ASSUMED` 标签，并且其流量将被排除在 `grid_live_fraction` 的计算之外 (#149)。

## [0.7.0] - 2026-06-16 (vNext：准确性与覆盖度)
### 新增
- **measured 能耗 + idle（6J）**：pipeline 现优先消费 AI Energy Score / EcoLogits 实测强度（高于 fallback），并加可选 `E-IDLE` always-on 项。`energy_measured_fraction` 从 0.0 升至 ≈0.29（50 个模型中 3 个、按 token 加权）。
- **排名 → 层级（6M）**：`{low,high}` CO₂ 区间重叠的模型归入不可区分的 `totals.tiers`；层级作头条，精确名次为次要。
- **物理 embodied 估算器（6N）**：LLMCarbon 式 `芯片面积 × CPA × GPU小时/寿命/利用率`（`pipeline/embodied.py`），与 ratio 代理并列报告并给出方法差值。
- **文献交叉验证（6P）**：`validate_literature.py` + `literature_anchors.yaml` → `validation.json`；BLOOM/Gemini 通过，OpenAI 0.34 Wh 仅作报告（博客），Jegham 长 prompt 被 flag。
- **MoE 感知能耗（6Q）**：参数类 fallback 以 `active_params_b`（非总参数）为键。
- **动态工况 / 批处理（6O）**：有出处的工况乘子（`regime_factors.yaml`）+ What-If 的 prompt 长度/批大小滑块。
- **ESG / CSRD 范围二导出（6R）**：`esg_export.json` + 网页下载，把基于位置/市场的总量映射为 GHG Protocol 范围二双重报告 + ESRS-E1，并嵌入不可移除的声明。
- 新的层级、工况、ESG UI 界面以及方法论 §14–§15 的完整 zh/de 本地化。

## [0.6.1] - 2026-06-16 (阶段 7)
### 新增
- 网页端仪表盘的完整中文（zh）本地化支持。
- UI 可读性增强（次要文本颜色的对比度从 `#717771` 提高至 `#9ba19b`）。
- 将未来的德语（de）本地化支持计划记录于 `PLANS.md` 中。

## [0.6.0] - 2026-06-16 (阶段 6A-6L)
### 新增
- **不确定性与敏感性分析框架**：正式确立了包含低/中/高范围的方法学，并追踪主要的不确定性驱动因素（例如 `PUE_UNCERTAINTY`）。
- **可复现性**：包含 `manifest.json` 校验和的每日快照，以及 `make verify` 黄金文件对比能力。
- **公允性与边界文档**：明确界定了仅覆盖 OpenRouter 可见流量的范围，避免对全球数据中心排放的误导性陈述。
- **UI 主题**：实现了 "Premium Dark ESG" 美学设计（现代风格、毛玻璃效果、翡翠绿高亮）。
- 网页 UI 动态拉取并显示 `methodology_version`（方法学版本）。

## [0.5.0] - 2026-06-15 (阶段 5)
### 新增
- 论文级别的 `docs/methodology.md`，详细说明了公式、常量及数据来源。
- GitHub Actions CI，用于每日数据抓取并自动部署至 GitHub Pages。

## [0.4.0] - 2026-06-15 (阶段 4)
### 新增
- 基于 Vite + React 的静态前端仪表盘。
- `build_outputs.py`，用于将管道输出聚合为 `latest.json` 和 `timeseries.json`。

## [0.3.0] - 2026-06-15 (阶段 3)
### 新增
- 电网碳强度集成（Electricity Maps 实时数据及年度回退数据）。
- “假设情景”模拟器（What-If Simulator），用于空间工作负载迁移分析。

## [0.2.0] - 2026-06-15 (阶段 2)
### 新增
- 能量估算逻辑 (`estimate_energy.py`)，带有基于模型参数量级的降级回退机制。

## [0.1.0] - 2026-06-15 (阶段 1)
### 新增
- 数据接入管道 (`fetch_openrouter.py`)，对接 OpenRouter 排名数据。

## [0.0.1] - 2026-06-15 (阶段 0)
### 新增
- 项目骨架、`PLAN.md`、`CLAUDE.md` 及初始结构约束。
