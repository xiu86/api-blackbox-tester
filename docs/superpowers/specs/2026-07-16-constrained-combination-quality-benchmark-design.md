# 约束组合覆盖与质量基准设计

## 状态

已根据用户确认的优化方案进入实施。

## 目标

在现有 Change Atom、R0-R4、T0-T4、覆盖义务和最小充分选择基础上，补齐两项能力：

1. 用约束、风险交互组和覆盖证明替代接口级全局 pairwise，覆盖所有必测有效交互而不生成无意义组合。
2. 用独立变异基准和执行效能指标持续测量误放、误杀、变异杀死率、用例缩减率、耗时和 Token/工具成本。

## 核心原则

- 全覆盖必测风险事实，不全覆盖原始参数笛卡尔积。
- 组合覆盖分母只包含必测、有效、可达、有证据的交互。
- 业务不可达组合必须有约束和证据；可达但应拒绝的业务组合仍是必测目标。
- 单字段非法默认使用单故障用例，其他参数保持标准有效值。
- 组合策略属于风险交互组，不属于整个接口。
- 预算只能影响候选用例合并和执行顺序，不能删除必测目标。
- 仓库级质量基准与单次测试事实分离，避免全局质量指标污染需求级 Artifact。

## 数据流

```text
OpenAPI JSON / protobuf source / 人工业务约束
→ 统一 factor/level 模型
→ forbidden/requires 约束过滤
→ interaction group 按 T0-T4 选择 1-wise/2-wise/3-wise/decision/full
→ 必测有效交互与决策规则
→ 约束感知候选组合
→ 按覆盖增益/成本选择最小集合
→ 测试策略.json coverage_proof
→ 执行证据.json interaction_results + efficiency_metrics
→ benchmark runner 计算误放/误杀/变异杀死率
```

## 方案选择

### 不采用：接口级全局 pairwise

它能减少笛卡尔积，但仍会把无关参数、条件不生效参数和业务不可达组合放入覆盖分母，大接口仍产生大量无效用例。

### 不采用：完全依赖 Agent 风险判断

它比较节省用例，但缺少确定性覆盖证明，同一输入可能生成不同组合，也无法由 validator 独立复算。

### 采用：约束驱动的风险交互组

契约和业务规则先形成机器可读约束，只有存在共享规则、状态、权限、数据、副作用、历史缺陷或本次影响证据的 factor 才进入同一交互组。validator 独立复算组内必测目标和选中用例覆盖。

## 测试策略事实模型

`测试策略.json` 的 `schema_version` 升级到 2，增加 `combination_model`：

- `factors`：参数、来源和语义 level；每个 level 标明 `valid`、`boundary`、`business_invalid`、`format_invalid`、`security` 或 `inactive`。
- `constraints`：支持 `forbidden` 与 `requires`，必须有 reason；排除必测交互时还必须有 evidence_ref。
- `interaction_groups`：factor 集合、策略、强度、风险、必测性和依据。策略允许 `one-wise`、`pairwise`、`three-wise`、`decision-table`、`full-cartesian`。
- `required_interactions`：可由生成器确定性产生，也可由业务规则显式声明；每项包含 factor-level assignments、group、risk 和 required。
- `decision_rules`：明确条件、预期结果和必测性。
- `excluded_interactions`：不可达或不适用交互，包含 assignments、reason 和 evidence_ref。
- `coverage_proof`：必测目标总数、已覆盖数、排除数和未覆盖 ID，由 validator 复算。

`candidate_cases` 增加：

- `factor_levels`：该用例使用的 factor-level assignments。
- `interaction_ids`：覆盖的必测交互。
- `decision_rule_ids`：覆盖的决策规则。
- `estimated_cost`：非负整数，表示相对执行成本。
- `primary_fault`：负向用例的唯一主故障；多故障用例必须有安全或错误优先级依据。

旧的全局 `combination_strategy` 删除，避免同一接口只能声明一种组合方式。

## 覆盖生成与选择

新增标准库实现的组合模型库：

- 解析 factor、level、group 和 constraint。
- 按组生成 1-wise、2-wise、3-wise 或 constrained full-cartesian 目标。
- `decision-table` 只消费显式规则，不猜测业务条件。
- 对每个目标检查是否至少存在一个满足约束的完整 assignment；不存在且有证据时进入排除项，否则报错。
- 使用确定性贪心 set-cover：优先最大化未覆盖必测目标的风险权重，其次最小化 estimated_cost，再按稳定 ID 排序。
- 设置搜索上限；超过上限时要求拆分交互组，不退化为无约束全组合。

OpenAPI 导入支持 JSON 格式的 OpenAPI 3.x：path/query/header 参数和 inline/local-ref object requestBody，提取 required、enum、minimum/maximum、minLength/maxLength 和数组边界。

protobuf 导入支持 `.proto` 的 message、scalar、enum、optional、repeated 和 oneof 结构。导入器只生成结构 level，不自动推断业务规则；权限、状态和跨字段业务约束仍必须显式提供证据。

## 组合覆盖门禁

新增 `validate_combination_coverage.py`，发布通过必须满足：

- factor、level、constraint、group、interaction、rule ID 唯一且引用存在。
- T0-T4 与组内最大覆盖强度一致；full-cartesian 仅允许关键小型交互组并受搜索上限约束。
- 必测有效交互覆盖率 100%。
- 必测决策规则覆盖率 100%。
- 不可达目标均有约束和证据。
- coverage_proof 与 validator 复算一致。
- 每个选中用例覆盖独有必测义务、交互或规则；否则必须有高风险冗余理由。
- 格式非法用例默认只有一个 primary_fault；多故障必须有明确依据。

执行证据增加 `interaction_results`，每个必测交互/规则必须由选中且通过的用例支撑。

## 执行效能事实

`执行证据.json` 的 `schema_version` 升级到 2，增加 `efficiency_metrics`：

- candidate_cases、selected_cases、executed_cases、baseline_cases。
- valueless_selected_cases、test_reduction_rate。
- duration_ms、input_tokens、output_tokens、model_calls。
- http_requests、grpc_requests、db_operations、mcp_calls。
- retry_count、expansion_count、manual_minutes。

validator 复算可由当前事实推导的计数和缩减率；外部采集的耗时、Token 和工具调用只能是非负数。发布通过时 valueless_selected_cases 必须为 0。

## 独立质量基准

新增 `benchmarks/manifest.json` 和 `scripts/run_quality_benchmark.py`。manifest 包含：

- 合法基准 fixture 及预期 PASS。
- 基于合法 fixture 的变异算子、严重级别和预期失败门禁。
- critical mutation escape、mutation score、false reject 的阈值。

首批通用变异算子：

- 删除必测交互。
- 伪造 coverage_proof。
- 加入不可达但未解释的交互。
- 执行被排除用例。
- 硬触发器漏报/降级。
- 使用旧 scope_version。
- 运行时新影响不扩圈。
- 伪造报告统计和可信度。
- 将失败活动改为发布通过。

runner 在临时目录复制 fixture、应用变异、执行 `validate_all.py`，输出机器 JSON：

- valid_total、false_rejects。
- mutations_total、killed、survived、critical_survived。
- mutation_score、false_reject_rate、critical_escape_rate。
- 每个样本的实际结果和命中的门禁。

等价变异不自动排除；必须在 manifest 中显式标记并写理由，且不进入分母。

## 分级执行

- PR：pytest、合法 fixture、快速通用变异、文档和双插件同步。
- Nightly：全量变异、OpenAPI/proto 导入样本、代表性契约基准和成本趋势。
- Release：PR + Nightly 全部门禁，关键变异逃逸必须为 0。

新增 GitHub Actions workflow 运行这些命令。仓库只提交合成契约样本，质量基准结论不得超出内置样本和变异算子的覆盖范围。

## 初始质量阈值

- 必测覆盖义务、有效交互、决策规则：100%。
- 无价值选中用例：0。
- 关键变异逃逸率：0。
- 当前内置 corpus 误杀率：0。
- 整体变异杀死率：100%（内置算子规模较小，阈值仅适用于当前公开基准）。
- P95 时间/Token 相对既有基线回退超过 20%时告警，不直接删除必测目标。

## 执行边界

- 导入契约和 benchmark 默认只读。
- benchmark 只操作临时副本，不修改基准 fixture。

## 非目标

- 不替代 Schemathesis、Pact、k6 等专业执行引擎。
- 不从 OpenAPI/protobuf 猜测业务权限、状态机或跨字段业务规则。
- 不为了达到测试缩减率删除必测目标。
- 不用内置合成基准代替真实项目有效性结论。

## 验收标准

- 声明 pairwise 但漏掉一个必测有效 pair 时失败。
- 不可达 pair 有 constraint + evidence 时不进入覆盖分母。
- 无关 factor 不会因全局 pairwise 生成交叉目标。
- decision-table 缺规则覆盖时失败。
- 选中无覆盖增益用例时失败。
- OpenAPI/proto 样本可确定性导入 factor/level 模型。
- 合法 fixture 通过，所有内置关键变异均被杀死。
- benchmark 输出误杀、变异杀死率、关键逃逸率和耗时。
- PR workflow、全量 pytest、插件校验和文档同步全部通过。
