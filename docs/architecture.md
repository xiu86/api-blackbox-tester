# 架构说明

`api-blackbox-tester` 是一个由多个独立 Skill 组成的插件，可同时在 Codex 和 Claude Code 中使用。各 Skill 按测试生命周期拆分，使测试方案、测试用例评审、执行验证和最终报告可以独立审查、重复执行，并保持清晰的证据链。

Skill 主体（`skills/*/SKILL.md`）、references 模板和 `scripts/` 门禁脚本在两个平台完全复用；平台差异只体现在插件清单和 MCP 声明层：

- **Codex**：`.codex-plugin/plugin.json` 提供插件元数据，各 Skill 的 `agents/openai.yaml` 提供默认提示词和 `db-mcp` 依赖声明。
- **Claude Code**：`.claude-plugin/plugin.json` 提供插件元数据，根目录 `.mcp.json` 声明 `db-mcp` MCP Server，`commands/` 提供斜杠命令。Claude Code 只读取 `SKILL.md`，不解析 Skill 子目录下的 `agents/openai.yaml`，因此两套清单互不干扰。

## 核心数据流

```text
analysis_baseline -> 八类 discovery_planes -> impact_candidates
            -> 影响节点/传播边 -> frontier_closure -> reconciliation
            -> confirmed_max_ring + mandatory_search_ring -> required_test_ring
            -> R0-R4 -> 硬触发器/T0-T4
            -> 覆盖义务 -> coverage_mode + impact_ids -> grounded targets
            -> 约束驱动的风险交互组 -> 必测有效交互/决策规则(target_id)
            -> 按 grounded target 选择最小充分用例集 -> interaction_results + efficiency_metrics
            -> 当前 scope_version 执行 -> 自适应扩圈 -> 测试活动状态 + 发布决定
```

`代码影响分析.json`、`测试策略.json`、`执行证据.json` 是机器事实源，Markdown 是人类视图。圈层决定测到哪里，策略等级决定测多深，覆盖义务定义必须证明的事实。策略 Schema 3 将义务确定性派生为 grounded target；最小充分选择、效能复算、review 冻结和发布证据都使用同一目标集合，rule/interaction ID 与自由文本不能改变集合。任何范围变化都递增 `scope_version`。

## 风险圈层的有界完整性

圈层识别不声明风险世界已经被穷尽，而是提供可复核的**有界完整性**证明：在固定的变更基线、系统边界、依赖模型、八类发现平面和证据范围内，候选影响已经完整登记、逐项处置、搜索前沿闭合，并经独立二次发现对账。它不能证明绝对不存在未知影响；工具、代码、配置、依赖或运行时事实变化后，必须创建新 `scope_version` 重新证明。

八类发现平面分别覆盖入口、调用图、数据、状态、基础设施、异步、消费方契约和运行历史。每个平面必须完成、有证据地不适用或明确阻塞；不能因某种代码分析工具没有结果就视为闭合。发现的每个对象先进入 `impact_candidates`，再根据传播路径、可达性、可观察影响和证据处置为 required、excluded 或 unresolved。

圈层由路径上的语义边界复算：传播边记录 `boundary_ring` 与 `active`，节点圈层取有效路径跨越的最高边界。每个节点继续声明适用的传播边类型，并通过 `frontier_closure` 证明已展开、已闭合、有证据排除或尚未解决。`reconciliation` 对账主分析和独立二次分析；未合并候选非空时不得进入执行。

三个范围值解决“发现到哪里”与“实际测到哪里”的混淆：

- `confirmed_max_ring`：required 候选实际证实到达的最高圈层。
- `mandatory_search_ring`：硬触发器要求至少完成搜索的圈层。
- `required_test_ring`：两者最大值，也是策略必须采用的最终测试圈层。

因此，候选影响不等于必测节点，必测节点也不等于测试用例。候选全集与闭合前沿防漏测；候选处置、覆盖义务、约束交互组和最小充分用例集防过测。reporter 分别报告发现平面完成率、搜索前沿闭合率、候选影响处置率，以及三个范围值的声明/复算一致性；这些前置门禁不能被普通覆盖率或总分抵消。

组合策略属于交互组而非整个接口，禁止接口级全局 pairwise。factor 只有在共享规则、状态、权限、数据、副作用、历史缺陷或本次影响证据下才组合；`forbidden`/`requires` 约束过滤不可达目标，validator 独立复算 `coverage_proof`。发布通过要求必测有效交互覆盖率和必测决策规则覆盖率均为 100%，但不要求覆盖无关参数的全部原始二元组合。

单次需求之外，独立 mutation benchmark 在临时 fixture 上计算 `mutation_score`、`false_reject_rate` 和 `critical_escape_rate`，验证门禁是否既能检出缺陷又不会误杀合法活动。该基准与需求级覆盖统计隔离，公开仓库只保存合成/匿名化语料。

非通过闭环负责根因、责任阶段和复验范围的交接，不再把测试活动完成错误地等同于发布通过。

## 组件关系

```text
api-blackbox-tester
        |
        | 根据用户意图选择阶段
        v
+-----------------------------+
| api-blackbox-test-planner   |
+-----------------------------+
        |
        | 测试方案、用例 ID、数据计划、编排链路
        v
+-----------------------------+
| api-blackbox-test-reviewer  |
+-----------------------------+
        |
        | 评审结论、退回项、执行关注项
        v
+-----------------------------+
| api-blackbox-test-executor  |
+-----------------------------+
        |
        | curl/grpcurl 证据、DB 校验、失败原因
        v
+-----------------------------+
| api-blackbox-test-reporter  |
+-----------------------------+
        |
        | 独立输出测试活动状态与发布决定
        v
+-----------------------------+
| RELEASE_PASS / RELEASE_REJECT|
+-----------------------------+
```

## Skill 职责

### `api-blackbox-tester`

统一编排入口。它判断用户需要测试方案、测试用例评审、执行验证、测试报告，还是完整的阶段化流程。

该 Skill 不承载具体测试细节，只负责阶段选择、流程串联和交付物衔接要求。

### `api-blackbox-test-planner`

测试方案阶段。它在可用时读取需求、代码变更、项目上下文、路由定义、DTO、中间件、已有测试、API 文档、配置和数据库访问逻辑。

它输出以下内容：

- 结构化路由影响分析，优先选择当前项目可用的结构化路由分析工具，不限定具体工具；没有可用工具时使用代码 diff、路由定义、API 文档、代码搜索和 Agent 推理兜底。
- 变更代码影响接口清单，把变更文件/符号映射到直接影响接口、间接受影响接口、逻辑类似接口、调用方/消费者/任务和接口编排链路。
- 测试范围和假设。
- 变更基线、八类发现平面、候选影响全集、搜索前沿闭合、独立复核对账和三个可复算范围值。
- 风险驱动用例生成矩阵。
- 断言计划和证据采集计划。
- 业务场景拆解。
- 兼容性验证。
- 测试数据计划。
- 功能测试用例。
- 场景 x 边界/异常覆盖矩阵。
- 边界测试。
- 安全测试。
- 集成或接口编排链路。
- 补充验证项。
- 性能测试建议。

### `api-blackbox-test-reviewer`

测试用例评审阶段。它在 planner 和 executor 之间提供执行前门禁，由证据审计、证伪、独立裁判三个隔离 Agent 分别形成先验判断、交叉质询并复核决定性证据。

它输出以下内容：

- 原子主张及其证据、推理、结论和影响。
- 三个不同 `agent_id`、不同 `context_id` 的隔离评审结论。
- 稳定争议 ID、证据引用、状态和解决结论。
- 独立裁判对决定性证据的复核结果。
- `final_verdict` 与 `executor_allowed`。

只有 Review 层通过且 `executor_allowed=true` 时，executor 才能执行。任一角色阻塞、争议未证据闭合、裁判冲突或许可冲突时必须回到 planner/reviewer 补证。

### `api-blackbox-test-executor`

执行验证阶段。它以真实接口行为为准，并在需要数据库准备或校验时优先使用 `db-mcp`。执行前必须确认 `review_state.final_verdict=pass` 且 `executor_allowed=true`。

它记录以下证据：

- 执行环境。
- 数据准备。
- 请求命令。
- 响应结果。
- 断言执行记录。
- 证据包。
- 场景 x 边界/异常覆盖执行状态。
- 数据库验证。
- 编排链路步骤。
- 清理状态。
- 计划影响图与实际观察结果对照、`runtime_impact` 和触发 `scope_version + 1` 的扩圈依据。

### `api-blackbox-test-reporter`

报告阶段。它汇总 planner 输出和 executor 证据，评估：

- 需求覆盖率。
- 用例执行覆盖率。
- 接口覆盖率。
- 业务场景覆盖率。
- 场景 x 边界/异常覆盖率。
- 边界测试覆盖率。
- 安全测试覆盖率。
- 集成链路覆盖率。
- 数据场景覆盖率。
- 兼容性覆盖率。
- 性能测试建议覆盖率。
- 覆盖可信度。
- 证据可信度。
- 综合可信度。
- 测试成果汇报，包括已执行测试用例、发现 Bug、已修复 Bug、复验通过 Bug、待修复 Bug、阻塞 Bug、疑似 Bug 和非 Bug 风险数量。
- 测试用例结果分布，包括计划、已执行、通过、未通过、跳过、阻塞和未执行数量。
- 必测有效交互覆盖率与必测决策规则覆盖率。
- `efficiency_metrics` 中的用例缩减率、无价值用例数和时间/Token/工具成本。
- 有界完整性、发现平面完成率、搜索前沿闭合率和候选影响处置率。

缺少真实执行证据时，reporter 不得将变更标记为通过。

当结论为失败、部分通过或阻塞时，reporter 输出问题根因、解决建议、责任阶段、复验范围和发布拒绝原因。测试活动可完成为 `TEST_CAMPAIGN_COMPLETED_FAIL` 或 `TEST_CAMPAIGN_COMPLETED_BLOCKED`，但发布决定必须为 `RELEASE_REJECT`。开发修复由对应开发流程处理。

## 阶段交付契约

阶段之间依赖稳定 ID 和明确证据：

| 生产方 | 输出 | 消费方 |
| --- | --- | --- |
| Planner | 写入 `代码影响分析.json`、`测试策略.json`；`测试方案.md` 是生成视图 | Reviewer |
| Reviewer | 写入 `测试策略.json.review_state`，包含三个隔离角色、争议状态、最终结论和 executor 许可；`测试用例评审.md` 是生成视图 | Executor |
| Executor | 写入 `执行证据.json`，记录真实请求、活动退出码、断言、DB/副作用、类别、交互目标、效能指标和扩圈事件；`执行记录.md` 是生成视图 | Reporter |
| Reporter | 从三份 JSON 生成 `测试报告.md`；门禁仍只读取 JSON | 用户与发布流程 |

四个阶段必须复用同一需求目录。`【需求】` 取用户需求的简短标题，`YYYYMMDD` 取执行当天日期或用户指定日期。

## 外部依赖

`db-mcp` 对规划阶段不是必需项，但在执行阶段需要数据库准备或校验时应使用。它可用于查看表结构、创建或复用测试数据、验证副作用，以及清理测试归属的数据。

HTTP 接口执行通常使用 `curl`。gRPC 接口执行通常使用 `grpcurl`。

## 设计约束

- 每个 Skill 聚焦单一阶段。
- 下游阶段可消费的输出格式必须保持清晰。
- planner、reviewer、executor 必须把结果写入三份权威 JSON；Markdown 只按需生成，不能替代机器事实。
- executor 必须受 reviewer 评审结果门禁约束。
- 结论以证据为准，不以推测为准。
- 测试活动状态与发布决定独立；失败或阻塞活动可以完成，但不能发布通过。
- 所有未通过、部分通过、阻塞和剩余风险必须包含根因分析、解决建议和复验范围。
- 环境、凭证或依赖缺失时，应判定为阻塞而不是通过。
