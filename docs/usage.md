# 使用指南

本文说明如何在接口开发和验证过程中使用 `api-blackbox-tester` 插件。插件同时支持 Codex 和 Claude Code 两个平台，Skill 主体、references 模板和门禁脚本完全通用。

## v0.10 风险分层与约束组合要点

planner 先拆 Change Atom，沿传播边识别 R0-R4 爆炸范围，再选择 T0-T4 策略等级和硬触发器下限。测试目标不是“用例越多越好”，而是每个必测影响节点都有覆盖义务、每个覆盖义务都有最小充分用例集和真实证据。

圈层不是分析人员直接指定，也不是简单调用跳数。planner 先固定 `analysis_baseline`，完成入口、调用图、数据、状态、基础设施、异步、消费方契约、运行历史八类 `discovery_planes`，登记全部 `impact_candidates`，再按路径证据和可观察影响处置候选、闭合 `frontier_closure`，由 reviewer 独立二次发现并在 `reconciliation` 中对账。最终圈层按 `required_test_ring = max(confirmed_max_ring, mandatory_search_ring)` 复算。

这是一种有界完整性：只证明声明的系统边界、依赖模型和证据范围内已闭合，不宣称未知影响绝对为零。候选影响不直接生成测试；只有 required 候选形成必测节点和覆盖义务。策略 Schema 3 再按 `coverage_mode + impact_ids` 派生落地目标：共享实现用 `any_impact`，确有独立可观察合同时用 `each_impact`。最小充分用例只按这些目标选择，唯一 rule/interaction ID、fingerprint 或冗余理由不能扩张用例集。

参数组合采用约束驱动的风险交互组，禁止接口级全局 pairwise。只有具备共享规则、状态、权限、数据、副作用、历史缺陷或本次影响证据的 factor 才进入同组；先用 `forbidden`/`requires` 排除不可达组合，再按组使用 one-wise、pairwise、three-wise、decision-table 或受限 full-cartesian。必测有效交互覆盖率和必测决策规则覆盖率必须为 100%，可达但预期拒绝的业务组合不能从分母中删除。

同一测试目录包含 `代码影响分析.json`、`测试策略.json`、`执行证据.json`，三个机器事实源以 `scope_version` 绑定。reviewer 用 `frozen_target_ids` 冻结派生目标；执行义务结果必须逐目标由通过用例支撑，`efficiency_metrics.valueless_selected_cases` 使用相同目标口径。执行中发现新影响必须自适应扩圈并升级版本。reporter 分别给出测试活动状态和发布决定，失败或阻塞活动可以结束取证，但只能拒绝发布。

仓库级质量基准分别计算 `mutation_score`、`false_reject_rate`、`critical_escape_rate`。公开基准只验证内置合成样本和变异算子的门禁行为，不能据此宣称已经完成真实项目验证。

非通过闭环保留为问题移交和复验机制，不包含业务系统修改。

## 平台调用方式

两个平台共用同一套 Skill 与门禁脚本，只是触发语法不同：

| 平台 | 触发方式 |
| --- | --- |
| Codex | 在会话中用 `$api-blackbox-tester`、`$api-blackbox-test-planner` 等显式调用，或由 Codex 依据 Skill description 自动选择。 |
| Claude Code | 用斜杠命令 `/blackbox`、`/blackbox-plan`、`/blackbox-review`、`/blackbox-exec`、`/blackbox-report`，或直接描述需求由 Claude Code 依据 Skill description 自动触发。 |

下文示例以 Codex 的 `$skill` 语法书写；在 Claude Code 中把 `$api-blackbox-tester` 换成 `/blackbox`、`$api-blackbox-test-planner` 换成 `/blackbox-plan`，其余阶段以此类推，行为一致。

### Claude Code 安装

1. 把本仓库作为插件加载到 Claude Code（插件清单为 `.claude-plugin/plugin.json`，Skill、commands 会被自动发现）。
2. 需要数据库准备或校验时，先启动 db-mcp 的 HTTP 服务。仓库根目录已提供 `.mcp.json`，默认连接 `http://127.0.0.1:8080/mcp`；地址不同时可修改其中的 `url`，或运行 `claude mcp add --transport http db-mcp <实际 MCP URL>` 手动注册。
3. 门禁脚本调用方式不变：`python3 scripts/validate_all.py <tests/需求目录>`。

## 选择 Skill

如果希望 Codex 自动判断当前需要哪个阶段，使用统一入口：

```text
使用 $api-blackbox-tester 编排接口黑盒测试的方案、评审、执行和报告。
```

Claude Code 用户可用 `/blackbox` 达到相同效果。

如果已经明确需要某个阶段，可以直接使用对应 Skill：

| 需求 | Skill |
| --- | --- |
| 结构化路由影响分析、变更代码影响接口清单、测试范围、业务场景拆解、用例、边界测试、安全测试、接口编排方案 | `$api-blackbox-test-planner` |
| 原子主张审议、证据审计、证伪、独立裁判、争议状态和 executor 许可 | `$api-blackbox-test-reviewer` |
| 真实 HTTP/gRPC 执行、curl 证据、数据库校验 | `$api-blackbox-test-executor` |
| 用例汇总、测试成果汇报、覆盖率、测试结论、失败汇总、发布建议 | `$api-blackbox-test-reporter` |

## 阶段一：测试方案

示例提示词：

```text
使用 $api-blackbox-test-planner 根据这个需求和当前项目代码输出接口黑盒测试方案：
<粘贴需求或变更说明>
```

planner 应输出：

- 结构化路由影响分析，优先选择当前项目可用的结构化路由分析工具，不限定具体工具；没有可用工具时退回代码 diff、路由定义、API 文档、代码搜索、项目约定和 Agent 推理。
- `analysis_baseline`、八类 `discovery_planes`、`impact_candidates`、`frontier_closure`、`reconciliation` 与三个可复算圈层值。
- 变更代码影响接口清单，包含变更文件/符号、直接影响接口、间接受影响接口、逻辑类似接口、调用方/消费者/任务和覆盖方式。
- 测试范围和假设。
- 风险驱动用例生成矩阵。
- 约束驱动的风险交互组、显式约束、必测交互、决策规则和覆盖证明。
- 断言计划和证据采集计划。
- 业务场景拆解。
- 兼容性验证。
- 测试数据计划。
- 正常和异常测试用例。
- 场景 x 边界/异常覆盖矩阵。
- 边界测试。
- 安全测试。
- 多接口编排或集成链路。
- 补充验证项。
- 性能测试评估与建议。

本阶段必须写入两份权威机器事实；Markdown 为可选生成视图：

```text
tests/【需求】_YYYYMMDD/代码影响分析.json
tests/【需求】_YYYYMMDD/测试策略.json
tests/【需求】_YYYYMMDD/测试方案.md  # 可选生成视图
```

## 阶段二：测试用例评审

示例提示词：

```text
使用 $api-blackbox-test-reviewer 评审下面测试方案，判断是否允许进入 executor。
测试方案:
<粘贴 planner 输出>
```

reviewer 只由证据审计 Agent、证伪 Agent、独立裁判 Agent 三个上下文隔离的角色完成。

reviewer 必须先拆分原子主张，让证据审计与证伪 Agent 在隔离上下文中独立形成先验判断，再围绕稳定争议 ID 交叉质询；独立裁判必须亲自复核决定性证据。角色、争议、最终结论和 `executor_allowed` 写入 `测试策略.json.review_state`。只有 Review 层通过且 `executor_allowed=true` 才能进入 executor。

reviewer 会按风险分级做变更代码影响接口清单评审、业务场景拆解评审、场景 x 边界/异常覆盖矩阵评审、覆盖矩阵、需求追踪、可执行性 preflight、安全建模、证据包完整性和 Anti-Happy-Path 检测。影响点关联到接口、回调、消息入口、前后置接口或逻辑类似接口时，必须确认该接口已经纳入测试范围、矩阵、跨接口一致性用例或编排链路；未纳入且无明确豁免依据时不得通过。核心、写入、鉴权、敏感数据等高风险接口会触发更严格门禁；低风险接口允许说明不适用或豁免原因，避免机械套用固定配额。

本阶段必须更新权威评审事实；Markdown 为可选生成视图：

```text
tests/【需求】_YYYYMMDD/测试策略.json  # 更新 review_state
tests/【需求】_YYYYMMDD/测试用例评审.md  # 可选生成视图
```

## 阶段三：执行验证

示例提示词：

```text
使用 $api-blackbox-test-executor 按下面测试方案和评审结论执行真实接口请求。
base URL: http://127.0.0.1:10008
鉴权方式: Bearer token，token 已在环境中准备
测试方案:
<粘贴 planner 输出>
测试用例评审:
<粘贴 reviewer 输出>
```

executor 需要以下信息：

- 测试环境。
- base URL 或 gRPC endpoint。
- 必需的 token 或凭证。
- 需要数据库准备或校验时的数据库实例信息。
- 创建或复用测试数据的方式。
- `测试策略.json.review_state` 满足 `final_verdict=pass` 且 `executor_allowed=true`。

executor 应记录：

- 测试环境和基础配置。
- 影响点与影响范围覆盖核对结果，以及关联接口是否已覆盖。
- 计划影响图与实际观察结果对照；计划外事实记录为 `runtime_impact`，触发范围变化时回到 planner/reviewer 生成 `scope_version + 1`。
- 测试数据准备记录。
- 可复现的 curl 或 grpcurl 命令。
- 断言执行记录和证据包。
- 实际响应状态码、响应头和响应体摘要。
- 数据库验证证据。
- 场景 x 边界/异常覆盖执行状态。
- 编排链路步骤、提取字段和传递值。
- 失败、阻塞、跳过和清理状态。

本阶段必须写入权威执行事实；Markdown 为可选生成视图：

```text
tests/【需求】_YYYYMMDD/执行证据.json
tests/【需求】_YYYYMMDD/执行记录.md  # 可选生成视图
```

## 阶段四：测试报告

示例提示词：

```text
使用 $api-blackbox-test-reporter 根据下面测试方案、评审结论和执行证据输出最终报告：

测试方案:
<粘贴 planner 输出>

测试用例评审:
<粘贴 reviewer 输出>

执行证据:
<粘贴 executor 输出>
```

reporter 必须基于真实执行证据给出最终结论。缺少实际请求和必要数据库验证时，只能给出阻塞或证据不足结论，不能标记为通过。报告前必须运行自动门禁脚本；报告和终端摘要都必须输出计划、已执行、通过、未通过、跳过、阻塞和未执行用例数量，并给出测试成果汇报、业务场景覆盖、场景边界覆盖、覆盖可信度、证据可信度和综合可信度和未通过根因简述。报告还必须给出有界完整性、发现平面完成率、搜索前沿闭合率、候选影响处置率，以及三个圈层值的声明/复算结果。测试成果汇报必须说明已执行测试用例、发现 Bug、已修复 Bug、复验通过 Bug、待修复 Bug、阻塞 Bug、疑似 Bug 和非 Bug 风险数量。

如果 reporter 结论不是通过，报告必须列出根因、解决建议、责任阶段、复验范围和发布拒绝原因。测试活动状态可为 `TEST_CAMPAIGN_COMPLETED_FAIL` 或 `TEST_CAMPAIGN_COMPLETED_BLOCKED`，发布决定必须为 `RELEASE_REJECT`。开发修复由对应开发流程处理。

本阶段从三份权威 JSON 生成可选的人类阅读视图：

```text
tests/【需求】_YYYYMMDD/测试报告.md
```

## 文件输出规范

四个阶段默认在项目根目录下使用同一个需求目录：

```text
tests/【需求】_YYYYMMDD/
```

目录和文件命名规则：

- `【需求】` 使用用户需求的简短标题；未提供标题时由 Skill 根据需求内容提炼 8 到 20 个中文字符。
- `YYYYMMDD` 使用执行当天日期，例如 `20260428`；如果用户明确指定日期，以用户指定日期为准。
- 文件名中的 `/`、空格、冒号、引号等不适合作为路径的字符应替换为 `_`。
- executor 和 reporter 应优先复用前序阶段已经创建的目录。
- reviewer 必须复用 planner 目录；executor 只能复用 `final_verdict=pass` 且 `executor_allowed=true` 的 reviewer 目录。
- 每个阶段完成后，回复中必须给出对应文件路径。

## 证据记录建议

- 每个已执行请求都保留可复现的 curl 或 grpcurl 命令。
- 记录 header 名称和鉴权方式。
- 写接口同时验证响应和数据库状态。
- 参数校验失败的用例需要验证没有产生意外数据库写入。
- 编排链路记录每一步，而不是只记录最终结果。
- 环境、凭证、数据或依赖缺失时，明确标记为阻塞。
- 报告中的失败、部分通过、阻塞和剩余风险必须包含根因分析和解决建议；只列问题不算有效报告。
- 修复后的复验要保留新的请求、响应和 DB/日志校验证据，并在新报告中区分首次执行证据和复验证据。

## 测试数据管理

- 生成的测试记录建议使用 `codex_api_test_` 等可识别前缀。
- 只清理明确由测试创建或归属测试的数据。
