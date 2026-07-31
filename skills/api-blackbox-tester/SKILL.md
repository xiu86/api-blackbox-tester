---
name: api-blackbox-tester
description: 作为接口黑盒测试插件的统一编排入口使用。当用户需要完整接口黑盒测试流程，或不确定应该做编码前测试方案、测试用例评审、编码后接口执行还是最终覆盖率报告时使用本技能。
---

# 接口黑盒测试编排入口

## 目标

在 `planner -> reviewer -> executor -> reporter` 四阶段中，以“影响覆盖完整、测试集合最小充分、证据真实一致”为核心完成接口黑盒测试。必须同时防止漏测和过度测试，不能用用例数量代替风险覆盖。

既有质量对象继续保留：结构化路由影响分析、变更代码影响接口清单、风险驱动用例生成矩阵、断言计划、证据审计和非通过闭环都必须映射到新的机器事实源与覆盖义务。

## 阶段选择

- `api-blackbox-test-planner`：把代码改动拆为 Change Atom，形成影响图、R0-R4 圈层、爆炸范围、T0-T4 策略、硬触发器、覆盖义务和最小充分用例集。
- `api-blackbox-test-reviewer`：由证据审计、证伪、独立裁判三个隔离 Agent 审议原子主张，并把争议状态和 executor 许可写入 `测试策略.json.review_state`。
- `api-blackbox-test-executor`：执行当前 `scope_version` 选中的真实 HTTP/gRPC 用例，记录请求、断言、证据包、DB/副作用和自适应扩圈事实。
- `api-blackbox-test-reporter`：从机器事实源推导覆盖可信度、证据可信度、综合可信度、测试活动状态和发布决定。

用户明确只要某个阶段时，只运行该阶段并复用已有事实；完整流程才按四阶段顺序推进。

## 机器事实源

同一 `tests/【需求】_YYYYMMDD/` 目录必须包含：

- `代码影响分析.json`：Change Atom、影响节点/传播边、R0-R4、爆炸半径和未解决影响。
- `测试策略.json`：T0-T4、最大圈层、硬触发器、覆盖义务、正常/边界/异常/权限类别、约束驱动的风险交互组、候选/选中/排除用例、覆盖证明、停止条件和 `review_state`。
- `执行证据.json`：请求、活动退出码与状态、断言、DB 校验、类别结果、义务与 `interaction_results`、`efficiency_metrics`、扩圈事件、测试活动状态、发布决定、报告数字和可信度。

三个 JSON 是唯一权威事实源，必须使用相同 `scope_version`；四个 Markdown 文件只能由 JSON 生成，修改、缺失或冲突都不参与门禁决策。范围变化或运行时扩圈必须递增 `scope_version`，旧证据不得为新范围背书。

风险识别采用有界完整性，不承诺**绝对不存在未知影响**。它只能证明在声明的系统边界、依赖模型和证据范围内闭合：变更基线完整映射，八类发现平面已完成或有证据地不适用，候选影响全部处置，适用搜索前沿已闭合，并通过独立二次发现完成对账。任何边界、工具、证据或运行时事实变化都会使原结论失效并触发新 `scope_version`。

## 风险圈层策略

圈层决定“测到哪里”，策略等级决定“测多深”：

| 圈层 | 可观察影响 |
| --- | --- |
| R0 | 改动文件、符号、配置、Schema 等 Change Atom |
| R1 | 直接暴露或直接使用改动的接口、任务、消费者 |
| R2 | 共享规则、DB、缓存、消息、逻辑类似接口 |
| R3 | 上下游业务旅程、状态机、异步链路、客户端 |
| R4 | 跨服务、第三方、全局配置、多租户/多区域和回滚面 |

| 策略 | 默认最大圈层 | 适用范围 |
| --- | --- | --- |
| T0 | R0 | 已证明无运行时语义变化 |
| T1 | R1 | 局部低风险只读变化 |
| T2 | R2 | 校验、写接口、局部状态、查询/缓存变化 |
| T3 | R3 | 共享组件、状态机、异步、兼容性、跨接口链路 |
| T4 | R4 | 全局权限、公共协议、核心迁移、发布关键变化 |

至少 T3 的硬触发器：`auth`、`tenant_isolation`、`money_asset`、`public_contract`、`shared_global`、`async_consistency`、`irreversible_write`、`low_confidence_high_fanout`。至少 T4：`schema_migration`、`global_permission`、`breaking_public_contract`。预算、时间或用例数量都不能降低硬触发器下限。

## 防漏测与防过测门禁

- 防漏测从候选发现与前沿闭合入手，防过测从候选处置、覆盖义务和最小充分选择入手；两者不能在同一层混为“发现一个就测一个”。候选影响、必测节点和测试用例是三个不同集合。
- 每个语义 Change Atom 必须到达影响节点；每个必测节点必须映射必测覆盖义务；每个必测义务必须被选中用例覆盖并有当前范围的通过证据。
- 策略 Schema 3 必须按覆盖义务的 `coverage_mode + impact_ids` 派生落地目标：`any_impact` 每个义务一个 `obligation:<id>`，`each_impact` 每个影响节点一个 `obligation:<id>:impact:<impact_id>`。
- 每个选中用例必须提供其他选中用例不能覆盖的独有落地目标。`decision_rule_ids`、`interaction_ids`、`fingerprint` 和 `redundancy_reason` 只能描述测试设计，不能制造用例价值或豁免无价值用例。
- 每条 required decision rule 必须通过 `target_id` 一对一绑定已有落地目标；同一目标不得绑定多条 required rule，承载该 rule 的用例必须同时覆盖其目标。
- 禁止接口级全局 pairwise。只把有共享规则、状态、权限、数据、副作用、历史缺陷或本次影响证据的 factor 放入同一约束驱动的风险交互组；组内按 T0-T4 选择 one-wise、pairwise、three-wise、decision-table 或受限 full-cartesian。
- 必测有效交互覆盖率和必测决策规则覆盖率都必须为 100%；不可达组合只有具备机器约束、理由和证据引用时才可移出分母，可达但预期拒绝的组合仍属于必测目标。
- `coverage_proof` 必须能由 validator 独立复算；执行结果必须由选中且通过的用例支撑 `interaction_results`，并通过 `efficiency_metrics` 证明候选、选中、执行、缩减率和工具成本一致。
- 排除用例必须写原因。预算不足只能合并用例、拆分变更或转人工决策，不能删除必测覆盖义务。
- 运行时发现计划外副作用、新依赖、等价类不一致或可传播失败时，沿传播边自适应扩圈并提高 `scope_version`。

独立质量基准使用 `mutation_score`、`false_reject_rate` 和 `critical_escape_rate` 衡量门禁的检出、误杀与关键逃逸。内置合成样本只验证已声明变异算子的门禁行为，不能替代真实项目验证。

## 四层门禁与阶段 Artifact

完整 `scripts/validate_all.py` 固定按 `Contract -> Semantic -> Review -> Release` 执行。Contract 负责三份事实源、深层 Schema 和 `scope_version`；Semantic 负责影响、选择、类别、证据、活动和效率可复算；Review 负责三名隔离 Agent、争议闭合和单调收敛；Release 负责最终放行。阶段内只运行对应门禁，不能因后续阶段事实尚未生成而回退当前阶段。

- planner：写入 `代码影响分析.json`、`测试策略.json`；`测试方案.md` 是生成视图。
- reviewer：按“一次发现、冻结问题集、一次批量修复、增量复核”写入 `测试策略.json.review_state`，运行 `scripts/validate_review.py`；通过后立即进入 executor，`测试用例评审.md` 是生成视图。
- executor：在 `executor_allowed=true` 后写入 `执行证据.json`；`执行记录.md` 是生成视图。
- reporter：从三份 JSON 生成 `测试报告.md`，并运行 `scripts/validate_all.py`。

所有阶段必须复用同一需求目录和 ID。门禁只读取三份 JSON；证据引用、报告数字、活动退出码和可信度必须能由机器事实复算。

## 测试活动与发布决定

执行前必须读取 `references/loop-state.md`。测试活动状态与发布决定独立：

- 测试活动可以完成为 `TEST_CAMPAIGN_COMPLETED_PASS`、`TEST_CAMPAIGN_COMPLETED_FAIL` 或 `TEST_CAMPAIGN_COMPLETED_BLOCKED`。
- 发布决定只能为 `RELEASE_PASS` 或 `RELEASE_REJECT`。
- 失败或阻塞的测试活动可以形成完整报告，但发布决定必须是 `RELEASE_REJECT`。
- 只有必测义务全部通过、策略圈层已到达、无未解决关键影响/运行时新影响、证据完整且报告一致时，才允许 `RELEASE_PASS`。

非通过报告必须给出根因、责任阶段、复验范围和发布拒绝原因。开发修复由对应开发流程处理；黑盒测试本身不得为了追求通过而改业务实现或缩减必测范围。

## 快速使用

```text
使用 $api-blackbox-test-planner 输出影响圈层和最小充分测试方案。
使用 $api-blackbox-test-reviewer 由三个隔离 Agent 审议原子主张并闭合争议。
使用 $api-blackbox-test-executor 执行当前 scope_version 的真实请求并记录机器证据。
使用 $api-blackbox-test-reporter 输出测试活动状态、发布决定和覆盖可信度报告。
```
