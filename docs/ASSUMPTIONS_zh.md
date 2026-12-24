[English](ASSUMPTIONS.md) | [中文](ASSUMPTIONS_zh.md) | [Deutsch](ASSUMPTIONS_de.md)

# docs/ASSUMPTIONS.md

本项目所依赖的每一个数字都记录在此，附带来源、数值/范围以及不确定性说明。**每当引入任何新的常数、系数、比率或区域因子时，必须在同一提交中添加条目。** 本文件是方法学章节/论文的支柱。

每个条目格式：`ID · 说明 · 数值(范围) · 来源 · 不确定性 · 使用位置 · 最后审核日期`。

**自 Phase 6G 起机器强制执行：** `data/**/*.yaml` 中的每一个数字必须携带一个 `source_id`，该 ID 可解析到 `data/provenance/sources.yaml` 中的条目，由 CI 和 pytest 中的 `python -m pipeline.provenance` 进行检查。本文件中的 ID 是这些注册表条目的人类可读伴随物——添加常数时请保持两者同步。

---

## A — 建模假设

### A1 — 模型子集 (MVP)
从 OpenRouter 热门列表中的 **开源** 模型以及 **闭源** 模型开始。有直接 ML.ENERGY 基准测量时（`ml_energy`，`data/energy/evidence.yaml` 中的六个模型），能耗取自该测量，否则取自按总参数划分的类别估算（`parameter_class_fallback`）。列于 `model_crosswalk.yaml`。后续阶段将扩展。`energy_source` 记录使用哪一种；`energy_measured_fraction` 是历史字段名（见方法学 §4a）。没有直接测量的模型仍留在 `parameter_class_fallback`。*不确定性：* 覆盖率是部分的；`totals.modeled_traffic_fraction` 报告实际建模的当日流量占比。

### A2 — 输入:输出 token 比率
`rankings-daily` 返回的是 **合并** 的 prompt+completion token；推理能耗主要随 **输出** token 变化。默认拆分 **80:20 (input:output)** → `est_output_tokens = total_tokens × 0.20`。
- *状态：* 首先验证 API 是否暴露仅 completion 字段；若有则使用之并废弃此假设。
- *来源：* 默认参考 OpenRouter 发布的用量研究（将用其报告的比率细化）。*不确定性：* 高；将其作为方法学中的敏感性分析轴处理。*使用位置：* `pipeline/tokens.py`。

### A3 — 每个模型的数据中心区域
每个提供商假设一个区域（`closed_models.yaml`），用于获取电网强度。*来源：* 公开的提供商/云披露 + 合理推断。*不确定性：* 对于闭源提供商较高（位置未披露）。用 `CLOSED_MODEL_ASSUMED` 标记行。

### A4 — 电能利用效率 (PUE)  *(修订 v0.2：现为区间而非单点)*
PUE 作为 **范围 `{low 1.1, mid 1.25, high 1.56}`** 应用，而非固定标量，因为 OpenRouter 路由到 *混合* 的超大规模和非超大规模后端，且每个请求的单一设施 PUE 不可知。
- *数值：* low **1.1**（Google/超大规模机群报告）；mid **1.25**（典型现代设施）；high **1.56**（Uptime Institute 全球数据中心调查 2024 行业平均值，连续 5 年持平）。
- *来源：* Uptime Institute Global Data Center Survey 2024；Google 环境/PUE 报告。*不确定性：* 实际机群 PUE 1.1–1.6+。已知提供商 PUE（来自 `closed_models.yaml`）作为区间中值中心；low/high 保留全球边界。*使用位置：* `methodology_factors.yaml` `pue`；`estimate.py`；`carbon.co2_kg`（接受 Range）。*最后审核：* 2026-06-16。

### E-PREFILL — 输入 (prefill) token 能耗
推理能耗取决于 **输入和输出** token。预填充阶段（处理提示）是 **计算密集且并行**（硬件利用率高），因此每 token 比内存带宽受限的解码阶段 *更便宜* —— 但 **并非零**。
- *数值：* `wh_per_input_token = alpha × wh_per_output_token`，其中 **alpha = {low 0.1, mid 0.2, high 0.3}**。`input_tokens = total − est_output_tokens`。
- *来源：* LLM 推理能耗研究中的预填充/解码能耗分解 —— arXiv:2507.11417 (Quantifying Energy & Carbon of LLM Inference via Simulations)；TokenPowerBench arXiv:2512.03024。DeepSeek 的官方披露（E-FLEET-DEEPSEEK）隐含节点时间中的 0.20，包含 56% 缓存命中——这是时间代理，不是能耗测量。*不确定性：* 非常高（无公开的按模型预填充:解码能耗拆分）。
- *限制：* ML.ENERGY 的每输出 token 能耗已经包含其自身的提示，因此应用该因子会部分重复计算（偏高，幅度未知）。将 alpha 视为敏感性轴。*使用位置：* `methodology_factors.yaml` `prefill_alpha`；`tokens.input_tokens`；能耗链。*最后审核：* 2026-12-24。
---

## E — 能耗强度（每输出 token 的 Wh）

状态（2026-12-24 检查）：方法学 0.11.0 替换了旧的项目估算基础。每输出 token 能耗现在来自 ML.ENERGY 基准（在 H100/B200 上用 vLLM 在多种并发级别下测量的 GPU 能耗；arXiv:2601.22076、arXiv:2505.06371），固定于排行榜提交 2bdd007。AI Energy Score 不再用于取值：它使用固定的单次请求、10 个输出 token，且对超过 80 GB 的模型行不一致。这里的“测量”指在基准环境中测量，而非在提供商处测量。

**来源时效政策：** E-MLENERGY-MEASURED 和 E-CLASS-T-\* 的来源每 90 天检查一次；论文没有时效限制。

**许可：** ML.ENERGY 排行榜文件不附带再分发许可，因此本仓库只保留派生值、链接、校验和与抓取步骤——从不保留原始排行榜文件。手工维护的派生值与固定来源位于 `data/energy/evidence.yaml`；`data/energy/intensity.yaml` 由 `python -m pipeline.energy_evidence --write` 生成（`--fetch DIR` 下载固定的原始文件，校验 sha256 并重新计算）。

这些数据馈入 `data/energy/intensity.yaml`。每个模型/类别条目必须引用其每输出 token Wh 范围的推导方式。以下数值是**包含服务器开销因子、在 PUE 之前的服务器整体 IT 能耗**。

### E-MLENERGY-MEASURED（方法学 0.11.0）
- **E-MLENERGY-MEASURED** — 仅六个模型的直接基准每输出 token 值：gpt-oss-20b、gpt-oss-120b、Qwen3-235B-A22B、Qwen3-Coder-480B、Gemma 3 27B、Llama 3.1 8B。这些携带 `energy_source: ml_energy`；其余都是类别估算（`parameter_class_fallback`）。*推导：* 对每个模型，**mid** = 中位 token 间延迟 ≤ 50 ms 的最高效配置，对 GPU 类型取中位数；**low** = ≤ 100 ms 时最高效；**high** = 最大批设置 ≤ 8 时最低效的配置（代表低利用率）。选定的 GPU 每输出 token 能耗按 `wh_per_output_token = GPU J per output token / 3600 × overhead_factor`（E-OVERHEAD-GOOGLE）换算，在 `pipeline.energy_evidence` 中一次计算完成。*来源：* ML.ENERGY 排行榜（固定提交 2bdd007；arXiv:2601.22076、arXiv:2505.06371）。*限制：* “测量”指在基准环境（H100/B200、vLLM）中测量，**不是在提供商处**。2026-12-22 当天，50 个已发布模型均无直接测量。*使用位置：* `data/energy/evidence.yaml` → 生成的 `data/energy/intensity.yaml`；模型行。*最后审核：* 2026-12-24。

### E-CLASS-T-SMALL（方法学 0.11.0）
- **E-CLASS-T-SMALL** — 总参数 **≤ 40B** 的模型（11 个家族），每输出 token 0.0000126 / 0.0000571 / 0.000753 Wh（含服务器开销因子、PUE 之前的服务器整体 IT 能耗）。*推导：* 按**总**参数（而非激活参数）划分家族；类别中值取家族值的中位数，low/high 取家族的极值——这是**包络，不是置信区间**。家族值采用与 E-MLENERGY-MEASURED 相同的逐模型规则。*来源：* ML.ENERGY 排行榜（固定提交 2bdd007；arXiv:2601.22076、arXiv:2505.06371）。*限制：* 类别区间，不是逐模型测量；基准硬件/软件（H100/B200、vLLM）及 ≤ 50 ms / ≤ 100 ms / 批 ≤ 8 的选择是生产环境的代理。*使用位置：* `data/energy/intensity.yaml` `parameter_class_fallback`（`min_total_params_b` 0，`max_total_params_b` 40）。*最后审核：* 2026-12-24。

### E-CLASS-T-MID（方法学 0.11.0）
- **E-CLASS-T-MID** — 总参数 **40–200B** 的模型（3 个家族），每输出 token 0.0000174 / 0.000184 / 0.00230 Wh（含服务器开销因子、PUE 之前的服务器整体 IT 能耗）。*推导：* 同 E-CLASS-T-SMALL 的总参数家族规则；中值 = 家族中位数，low/high = 极值（包络，不是置信区间）。*来源：* ML.ENERGY 排行榜（固定提交 2bdd007；arXiv:2601.22076、arXiv:2505.06371）。*限制：* 类别区间，家族数少（3），基准环境而非生产环境。*使用位置：* `data/energy/intensity.yaml` `parameter_class_fallback`（`min_total_params_b` 40，`max_total_params_b` 200）。*最后审核：* 2026-12-24。

### E-CLASS-T-LARGE（方法学 0.11.0）
- **E-CLASS-T-LARGE** — 总参数 **> 200B** 的模型（5 个家族），每输出 token 0.0000953 / 0.000571 / 0.0150 Wh（含服务器开销因子、PUE 之前的服务器整体 IT 能耗）。*推导：* 同 E-CLASS-T-SMALL 的总参数家族规则；中值 = 家族中位数，low/high = 极值（包络，不是置信区间）。未知模型大小按假设归入此类，并标记 `UNKNOWN_SIZE_ASSUMED_LARGE`。*来源：* ML.ENERGY 排行榜（固定提交 2bdd007；arXiv:2601.22076、arXiv:2505.06371）。*限制：* 类别区间，不是逐模型测量；E-FLEET-DEEPSEEK 的交叉检查表明，对高度优化的提供商，该中值仍可能偏高；类别规则从激活参数改为总参数，是因为 15–30B 激活类别中的流量（全部是 MoE，总参数至少 320B）与其参考值（包含一个 27B 稠密模型）不匹配，且结果强烈依赖这一选择（2026-12-22 约 2,717 t 对 6,518 t 主指标）。*使用位置：* `data/energy/intensity.yaml` `parameter_class_fallback`（`min_total_params_b` 200；无上限）；未知大小的默认值，以及 `sensitivity.json` 默认选项 `energy_unknown_size`。*最后审核：* 2026-12-24。

### E-OVERHEAD-GOOGLE（方法学 0.11.0）
- **E-OVERHEAD-GOOGLE** — 服务器开销因子 **1.43（low）** 和 **1.57（mid, high）**，在 `pipeline.energy_evidence` 中一次应用于每输出 token 的 GPU 能耗：`Wh = GPU J per output token / 3600 × overhead_factor`，在 PUE 之前。low 覆盖加速器 + CPU/DRAM；mid/high 加上空闲机器。*来源：* Google，arXiv:2508.15734 表 1：0.14 加速器、0.06 CPU+DRAM、0.02 空闲；另有单独的 0.02 数据中心开销是 PUE，**不计入**，因为流水线自行应用 PUE（A4）。取代单独的待机项。*限制：* 这是 Google 的机群比例；将其应用于其他提供商是一个假设。*使用位置：* `data/energy/evidence.yaml` 与 `pipeline.energy_evidence`；得到的 `wh_per_output_token` 数值已包含该因子，流水线不会再次应用。*最后审核：* 2026-12-24。

### E-FLEET-DEEPSEEK（方法学 0.11.0）
- **E-FLEET-DEEPSEEK** — DeepSeek 机群披露，用作预填充输入和交叉检查。DeepSeek 平均 **226.75 个节点**，每天服务 **168B 输出 token 和 608B 输入 token**；其官方披露隐含预填充因子为**节点时间中的 0.20**，包含 **56% 缓存命中**——这是时间代理，不是能耗测量（E-PREFILL）。*交叉检查：* 若每节点功耗不超过 **10.2 kW（假设）**，机群每个输出 token（含提示）至多约 **1.19 J**。计算为 **0.000571 Wh = 2.06 J** 的 LARGE 中值，加上 **0.2 × 608/168 × 2.06 = 1.49 J** 提示能耗，合计 **3.55 J**，约为 1.19 J 上界的 **3 倍**。*限制：* 每节点 10.2 kW 是假设的上界；节点时间不是能耗；单一提供商机群平均值。对高度优化的提供商，新值仍可能偏高。*使用位置：* E-PREFILL 合理性检查与 E-CLASS-T-LARGE 交叉检查。*最后审核：* 2026-12-24。
## R — 动态工况 / 批处理 / 提示长度（P6）
P6 引入可调工况乘子（取代固定 Wh/token 假设），以捕捉批大小、利用率、KV 缓存压力以及静态每输出 token 数字忽略的 prefill/decode 非线性。现有的 prefill_alpha (E-PREFILL) 现在是更广义工况中的一个轴。

- **R-REGIME-\*** — 六个离散工况区间（短/中/长提示 × 高/低批）。每个是参考每输出 token 能耗（来自 intensity，参考 ≈ 中提示 + 高批/利用率）的 {low,mid,high} 乘子。在 `energy_kwh(regime_multiplier=...)`（Range 相乘，端到端）和 web `scenario.ts` what-if 数学中应用。*来源：* 以 Jegham et al. (arXiv:2505.09598: 长提示工作负载达 ~29 Wh/query 而短 ~0.42 Wh，>30 模型) + prefill/decode 不对称（arXiv:2507.11417 Quantifying Energy & Carbon...; TokenPowerBench arXiv:2512.03024）+ 推理基准的利用率观测为锚点的合成。乘子设置保守，使缩放后的查询能耗保持在已发表极值内/接近，而不编造。*单调性（必需）：* 严格更长提示类或更低批类产生更高乘子区间（无重叠反转）。*不确定性：* 非常高（工作负载相关；非按模型）。*使用位置：* `data/assumptions/regime_factors.yaml`；`pipeline/energy.py`；`web/src/lib/scenario.ts` + `scenario.test.ts`；WhatIfSimulator 工况/提示滑块。*最后审核：* 2026-06-16。

### R-REGIME-SHORT-HIGH
- 短提示（小输入，轻 KV/prefill）+ 高批（良好摊销，高利用）→ 乘子接近或低于 1.0（略优于参考基准混合）。R-REGIME-SHORT-HIGH。

### R-REGIME-SHORT-LOW / MED-LOW / LONG-HIGH / LONG-LOW
- 渐进增加：低批通过利用率下降提高成本；长提示通过 KV 缓存驻留 + prefill 份额（输入/输出比率非线性）提高成本。LONG-LOW 最高（最坏情况低利用长上下文）。确切区间见 regime_factors.yaml；sources.yaml 中的所有 R-* 条目。

---

## C — 物理 / 电网常数（自 Phase 0 种子；持续引用）

- **C-ENERGY-LUCCIONI** — 每查询 / 每 token 推理能耗参考数据。*来源：* Luccioni et al., 2024（推理能耗基准测试）。*使用位置：* 能耗强度合理性检查。
- **C-ENERGY-DEVRIES** — AI/数据中心能耗需求框架。*来源：* de Vries, 2023。*使用位置：* 量级合理性检查，方法学上下文。
- **C-PUE** — 见 A4（Google / Uptime）。
- **C-GRID-EGRID** — 美国电网排放因子。*来源：* EPA eGRID2022。*使用位置：* `annual_factors.yaml` 美国区域；Phase 0 电网常数。
- **C-GRID-US-EAST-380** (Phase 2 seed) — "us-east" 区域键的年均 380 gCO₂eq/kWh。*来源：* EPA eGRID2022（美国平均输出排放率）。*不确定性：* 年均值；实时值依小时/燃料组合在 ~150-700+ 波动；有实时 EM 数据时优先使用。*使用位置：* annual_factors.yaml us-east；电网回退路径；测试夹具。*最后审核：* 2026-06-15。
- **C-GRID-EUROPE-WEST-230** (Phase 2 seed) — "europe-west" 的 230 gCO₂eq/kWh。*来源：* Ember 2024 Europe West 年均。*不确定性：* 年均；冬季小时波动更大。*使用位置：* annual_factors.yaml；europe-west 模型。*最后审核：* 2026-06-15。
- **C-GRID-CN-NORTH-537** (Phase 2 seed) — "cn-north" 的 537 gCO₂eq/kWh。*来源：* Ember 2023 China（全国年均）。*不确定性：* 高（中国煤炭份额依省份/年份变化）；中国电网通常比美欧高碳。*使用位置：* annual_factors.yaml；A1 种子中所有 CN 来源模型。*最后审核：* 2026-06-15。
- **C-GRID-EU-27-242** (Phase 2 seed) — "eu-27" 的 242 gCO₂eq/kWh。*来源：* Ember 2023 EU-27 年均。*不确定性：* 年均聚合；实际服务区（DE/FR/NL）可能低得多。*使用位置：* annual_factors.yaml 作为可能回退。*最后审核：* 2026-06-15。
- **C-GRID-DEFAULT-400** (Phase 2 seed) — 保守复合 400 gCO₂eq/kWh。*来源：* 受 Ember 全球 2023 混合（种子中的美/欧/中因子）的数量级复合启发（非单一官方统计）。*不确定性：* 非常高；仅在 annual_factors 表中缺少区域键时使用。*使用位置：* annual_factors.yaml "default" 条目；grid.py 最后手段路径。*最后审核：* 2026-06-15。
- **C-GRID-UNMAPPED-ANNUAL** (methodology 0.10.0) — 未知服务位置的年度区域区间。*数值：* low = 所有已知区域的最小值，high = 最大值，mid = default。*原因：* 未知/假设位置不能借用默认区域的实时电网读数，因为其真实区域未知。*使用位置：* grid.py unmapped_annual_intensity 回退。*最后审核：* 2026-09-30。
- **C-GRID-\*** — 额外区域（例如 Ember / IEA 用于欧盟/亚洲）随 `annual_factors.yaml` 增长而添加。优先 Electricity Maps 实时数据；这些是文档化的回退。

### C-EMBODIED — 嵌入式（制造）碳  *(新增 v0.2)*
v0.1 仅报告 **运营** 碳。v0.2 增加 **摊销嵌入式** 项（硬件制造，硬件生产的 LCA 组件）。
- *数值：* `co2_embodied = co2_operational × embodied_ratio`，其中 **embodied_ratio = {low 0.28, mid 0.39, high 0.54}**。源自文献将嵌入式碳置于 **总 LLM 碳的 ~22–35 %**，通过 `share/(1−share)` 转换为运营碳的分数（22 %→0.28，28 %→0.39，35 %→0.54）。`co2_total = operational + embodied`。
- *来源：* BLOOM LCA（~22 % 嵌入式，Luccioni et al.）；CarbonScaling arXiv:2508.06524；老化感知嵌入式摊销 arXiv:2501.15829。*不确定性：* 高；嵌入式随运营能耗缩放是硬件小时数的文档化代理，而非按模型测量的值。*警示：* 隐含碳是运营 CO₂ 的固定比例，因此随运营 CO₂ 一起下降。硬件制造并不会变得更便宜，所以这种下降很可能是比例代理的假象。水耗随能耗缩放。
- *使用位置：* `methodology_factors.yaml` `embodied_ratio`；`carbon.embodied_co2_kg` / `carbon.total_lca_co2_kg`；作为 `co2_kg_embodied` + `co2_kg_total` 发出。*最后审核：* 2026-12-24。

---

## W — 水足迹  *(新增 v0.2)*

### W-WATER — 现场 + 场外水拆分
v0.1 使用扁平 **1.5 L/kWh** WUE，将场外水混为一谈并低估。
v0.2 拆分足迹，两者均随 **设施** 能耗（IT × PUE）缩放：
`water_L = facility_energy_kWh × (onsite_WUE + offsite_EWIF)`。
- *数值：* **现场 WUE {0.3, 0.9, 1.8} L/kWh**（数据中心冷却蒸发）+ **场外 EWIF {2.0, 3.14, 4.35} L/kWh**（发电蒸发的水；美国均值 3.14）。
- *来源：* Li et al., *"Making AI Less Thirsty"*（arXiv:2304.03271 / CACM 2025）；其中的 EWIF 美国发电水因子。*不确定性：* 高；WUE 随空间/时间和冷却技术变化。*使用位置：* `methodology_factors.yaml` `water`；`water.water_liters`；作为 `water_liters`（+ 代表性 `wue`）发出。*最后审核：* 2026-06-16。

---

## DC — 闭源模型数据中心假设（Phase 2）

这些数据馈入 `data/assumptions/closed_models.yaml`。每个闭源模型行接收 `CLOSED_MODEL_ASSUMED` 标志。区域 + PUE 是驱动不透明提供商方差的主要因素。

- **DC-OPENAI** (Phase 2 seed) — 提供商 "openai"，假设区域 "us-east"，pue 1.2，云 "azure"，GPU H100（代表性）。*来源：* OpenAI 工作负载的公开 Azure 区域使用披露 + 超大规模 PUE 报告（Google 1.10 机群；我们使用 1.2 保守值）。*不确定性：* 每个请求位置未披露；实际服务区域可能取决于客户延迟为 US-West、EU 或 Asia。*使用位置：* closed_models.yaml；estimate.py 对 gpt-4o 的 pue 覆盖 + 区域。*最后审核：* 2026-06-15。
- **DC-ANTHROPIC** (Phase 2 seed) — 提供商 "anthropic"，假设区域 "us-east"，pue 1.2，云 "aws"。*来源：* Anthropic AWS Bedrock / 直接推理合作伙伴关系；保守的东海岸安置。*不确定性：* 高（无公开按模型 DC 地图）。*使用位置：* closed_models.yaml 用于 claude-3.5-sonnet。*最后审核：* 2026-06-15。
- **DC-GOOGLE** (Phase 2 seed) — 提供商 "google"，假设区域 "us-east"，pue 1.25，云 "google"。*来源：* Gemini 的 Google Cloud 美国区域；Google 发布强劲机群 PUE（~1.10），但我们应用 1.25 以界定较旧/合作伙伴容量。*不确定性：* 高。*使用位置：* closed_models.yaml 用于 gemini-1.5-flash。*最后审核：* 2026-06-15。

### DC-TENCENT (Phase 3 expansion)
- **DC-TENCENT** — 提供商 "tencent"，假设区域 "cn-north"，pue 1.3，云 "tencent_cloud"。*来源：* 公开的 Tencent Cloud / 中国提供商 DC 特性；非超大规模 CN 冷却效率的 PUE 1.3（A4）。*不确定性：* 高（未披露确切位置和工作负载路由）。*使用位置：* closed_models.yaml。*最后审核：* 2026-06-15。

### DC-STEPFUN (Phase 3 expansion)
- **DC-STEPFUN** — 提供商 "stepfun"，假设区域 "cn-north"，pue 1.3，云 "unknown"。*来源：* StepFun（中国 AI 提供商）的有限公开披露；按 CN 非超大规模指南应用保守 PUE 1.3。*不确定性：* 非常高。*使用位置：* closed_models.yaml。*最后审核：* 2026-06-15。

### DC-OPENROUTER (Phase 3 expansion)
- **DC-OPENROUTER** — 提供商 "openrouter"，假设区域 "us-east"，pue 1.2，云 "unknown"。*来源：* OpenRouter 充当推理路由器/网关；底层容量通常为美国超大规模或合作伙伴；默认 PUE 按 A4。*不确定性：* 高（多提供商后端，客户选择）。*使用位置：* closed_models.yaml。*最后审核：* 2026-06-15。

### DC-MOONSHOTAI (Phase 3 expansion)
- **DC-MOONSHOTAI** — 提供商 "moonshotai"，假设区域 "cn-north"，pue 1.3，云 "unknown"。*来源：* Moonshot AI（中国）；稀疏的公开 DC / 区域数据；中国提供商的 PUE 1.3。*不确定性：* 高。*使用位置：* closed_models.yaml。*最后审核：* 2026-06-15。

### DC-ZAI (Phase 3 expansion)
- **DC-ZAI** — 提供商 "z-ai"，假设区域 "cn-north"，pue 1.3，云 "unknown"。*来源：* 智谱 AI（GLM 系列，中国）；对中国实验室规模/区域提供商冷却的保守 PUE 1.3。*不确定性：* 高。*使用位置：* closed_models.yaml。*最后审核：* 2026-06-15。

---

## V — 供应商可再生能源声明

- **V-GOOGLE** — 100% 年可再生能源匹配。*来源：* Google Environmental Report（自 2017 年起）。*不确定性：* 低（对于年度匹配，但不意味着 24/7 CFE）。*使用位置：* vendor_claims.yaml。
- **V-OPENAI** — 100% 年可再生能源匹配。*来源：* Microsoft Azure Environmental Sustainability Report（自 2014 年起匹配）。*不确定性：* 低。*使用位置：* vendor_claims.yaml。
- **V-ANTHROPIC** — 100% 年可再生能源匹配。*来源：* 基于通过 Google Cloud 和 AWS 托管的假设，两者均声称 100% 可再生能源匹配。*不确定性：* 中（假设所有推理基础设施均被主机声明覆盖）。*使用位置：* vendor_claims.yaml。
- **V-META** — 100% 年可再生能源匹配。*来源：* Meta Sustainability Report（自 2020 年起匹配）。*不确定性：* 低。*使用位置：* vendor_claims.yaml。

### C-MARKET-RESIDUAL — 基于市场的残余下限 *(Phase 7)*
- **C-MARKET-RESIDUAL** — `market_factor = max(market_residual_floor, 1 − match%/100)` ，其中 **market_residual_floor = 0.10**。供应商 **100 % 年度** 可再生匹配否则会将基于市场（Scope 2）的 CO₂ 推至恰好 **0** —— 项目“无静默零”规则禁止的假精度零。年度匹配**不是** 24/7 无碳：每小时发电/消耗不匹配留下真实残余排放（Google 2023 报告尽管 100 % 年度匹配，全球 24/7 CFE 约 64 %）。0.10 是残余的**保守下界**（实际可能更高）；下限生效的行标记为 **MARKET_RESIDUAL_FLOOR**。*不确定性：* 高（单一全球下限；每提供商每小时配置文件变化）。*使用位置：* `methodology_factors.yaml` `market_residual_floor`；`estimate.py` market 步骤；`data/provenance/sources.yaml#C-MARKET-RESIDUAL`。*最后审核：* 2026-06-16。

### C-AGG-CORRELATION — 不确定性聚合 *(Phase 7)*
- **C-AGG-CORRELATION** — 每模型 `{low,mid,high}` 范围按两种方式求和为生态系统总量。**`totals.co2_kg`**（头条）线性求和端点（low+low, high+high）—— 保守的**完美相关包络**，理由是主导不确定性（PUE 区间、能耗类强度、电网因子）是*共享的系统*假设，对每个模型应用相同，因此其误差相干相加。**`totals.co2_kg_independent`** 以**平方和开根**（√Σ squares）组合半宽，即如果每模型误差统计上*独立*并部分抵消时应用的较窄区间。现实介于两者之间；头条使用保守的 `co2_kg`。*使用位置：* `output._sum_co2` / `output._sum_co2_independent`；`totals.co2_kg` + `totals.co2_kg_independent`。*最后审核：* 2026-06-16。

---

## L — 许可 / 范围说明

- **L-EM-FREE** — Electricity Maps 免费层级为 **非商业**。公开部署的决策（学术/非商业用途 vs 学术访问 vs 主要依赖年因子模式）在上线前记录于 `methodology.md` 和 `README.md`（Phase 5）。
- **L-OR-CITATION** — OpenRouter 要求在任何再发布图表中包含引用字符串（见 ENGINEERING_STANDARDS §6）。
- **L-TOKENIZER** — Token 计数来自各提供商自己的分词器，**跨行不可直接比较**；无论何处出现跨模型 token 总和，均须注明这一点。

---

*维护：* 在刷新数据或提交论文前审核带日期的条目。陈旧的电网因子和能耗系数最可能漂移。

---

## A6 — 替代假设集（仅 Phase 6I）

`data/assumptions/alt_assumption_sets.yaml` 仅向 `pipeline.fairness.rank_stability`（通过 `build_output`）提供可辩护的变体。这些量化在改变以下条件时两个排行榜（总 CO₂；每输出 token 的 CO₂）上的排行榜稳健性：

- A2 输入:输出拆分（70:30 vs 文档的 80:20）
- A4 PUE（1.1 和 1.5 标量 vs 区间）
- 区域电网因子（"best" = 最低的种子年均值，europe-west 230 g，vs 每个模型的假设区域）

每个数值叶子携带一个 `source_id`，可在 `sources.yaml` 中解析（A2、A4、C-GRID-EUROPE-WEST-230）。这些集合绝不影响主要发布的估算或核心链；它们仅为 `totals.fairness.rank_stability` 伴随物（以及未加权聚合视图）而存在。参见 `specs/phase-6i-fairness-and-boundary.md`（任务 3/4/6）和 `DATA_SCHEMAS.md` §1。

数值 + 来源（复用；无新魔法值）：
- "70:30" → A2
- PUE 1.1 / 1.5 → A4
- grid_gco2 230 → C-GRID-EUROPE-WEST-230

最后审核：2026-06-16。
