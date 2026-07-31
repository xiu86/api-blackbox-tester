# api-blackbox-tester

> 用于阶段化接口黑盒测试的 Codex / Claude Code 双平台插件：编码前出方案，执行前评审测试用例，编码后执行真实 HTTP/gRPC 验证，最后生成基于证据的测试报告。

[![许可证：MIT](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF%E8%AF%81-MIT-yellow.svg)](LICENSE)
[![版本](https://img.shields.io/badge/version-0.10.2-0F766E.svg)](.codex-plugin/plugin.json)

## 项目定位

接口变更经常能通过单元测试，却仍然破坏客户端契约、数据库副作用或多接口业务链路。`api-blackbox-tester` 为 Codex 和 Claude Code 提供一套可重复的接口黑盒测试流程，把测试方案、用例评审、执行证据、最终报告和非通过后的修复复验闭环串联起来。

同一套 Skill、模板和门禁脚本在两个平台复用：Codex 使用 `.codex-plugin/plugin.json` 和各 Skill 的 `agents/openai.yaml`；Claude Code 使用 `.claude-plugin/plugin.json`、根目录 `.mcp.json` 和 `commands/` 斜杠命令。两套清单并列存在，互不影响。

它适合用于需要验证兼容性、边界条件、安全输入、数据库状态或跨多个接口编排链路的接口需求。

## 风险圈层策略

v0.10 在 Change Atom、R0-R4 爆炸范围、T0-T4、硬触发器和覆盖义务基础上，引入可复算的有界完整性与约束驱动风险交互组。风险发现固定变更基线，覆盖入口、调用图、数据、状态、基础设施、异步、消费方契约和运行历史八类平面，登记并处置候选影响、闭合搜索前沿，再由独立二次发现对账；最终测试圈层取已确认影响圈层与硬触发器强制搜索圈层的最大值。

候选影响不等于必测节点，必测节点也不等于测试用例。候选发现与搜索前沿负责防漏测，候选处置、覆盖义务和最小充分选择负责防过测。该模型只证明声明边界、依赖模型和证据范围内闭合，不承诺未知影响绝对为零。

禁止接口级全局 pairwise：只有共享规则、状态、权限、数据、副作用、历史缺陷或本次影响证据关联的参数才进入同一约束驱动的风险交互组，组内再按风险选择 one-wise、pairwise、three-wise、decision-table 或受限 full-cartesian。单字段非法采用单故障用例，业务不可达组合必须以约束和证据排除。

防漏测口径是必测有效交互、必测决策规则和派生落地目标均由通过用例支撑，而不是覆盖所有原始参数二元组合。策略 Schema 3 由覆盖义务的 `coverage_mode + impact_ids` 机械派生落地目标；防过测只按落地目标判断每个选中用例的独有增益，唯一 rule/interaction ID、fingerprint 或冗余理由不能让用例自证必要。`efficiency_metrics` 使用同一口径记录无价值用例和执行成本。

同一测试目录只使用三个门禁事实源：`代码影响分析.json`、`测试策略.json`、`执行证据.json`。它们通过 `scope_version` 绑定；运行时发现新影响必须自适应扩圈并升级范围版本。Markdown 只由机器事实生成，修改或缺失不参与门禁决策。

## 功能组成

本仓库包含 5 个 Codex Skill：

| Skill | 作用 |
| --- | --- |
| `api-blackbox-tester` | 统一入口，根据用户意图选择并串联四个测试阶段；报告非通过时按共享闭环状态机继续修复、验证、复验和再报告。 |
| `api-blackbox-test-planner` | 输出编码前或执行前的接口黑盒测试方案，优先使用当前项目可用的结构化路由分析工具生成结构化路由影响分析；没有可用工具时退回代码 diff、路由定义、API 文档、代码搜索和 Agent 推理。方案写入 `代码影响分析.json` 与 `测试策略.json`；`测试方案.md` 是可选生成视图。 |
| `api-blackbox-test-reviewer` | 把重大结论拆为原子主张，由证据审计、证伪、独立裁判三个隔离 Agent 核验，使用稳定争议 ID 保存状态，并把最终结论与 `executor_allowed` 写入 `测试策略.json.review_state`。 |
| `api-blackbox-test-executor` | 执行真实接口请求，使用 [`db-mcp`](https://github.com/xiu86/db-mcp) 准备或校验数据；请求、断言、DB/副作用和执行状态写入 `执行证据.json`，`执行记录.md` 是可选生成视图。 |
| `api-blackbox-test-reporter` | 汇总方案、评审结论和执行证据，输出用例汇总、测试成果汇报、覆盖率、业务场景覆盖、覆盖可信度、证据可信度、综合可信度、根因分析、解决建议、非通过闭环状态、复验计划、风险和发布建议，写入 `测试报告.md` 并在终端同步摘要。 |

## 快速开始

将本插件安装或复制到支持本地插件和 Skill 的 Codex 环境中，然后在 Codex 会话中调用：

```text
使用 $api-blackbox-tester 为当前接口需求编排完整黑盒测试流程。
```

如果只需要某个阶段：

```text
使用 $api-blackbox-test-planner 输出接口黑盒测试范围、影响范围初判、用例、数据计划和编排链路。
使用 $api-blackbox-test-reviewer 对 planner 输出的测试用例做执行前评审。
使用 $api-blackbox-test-executor 在评审通过后按已有测试用例执行真实接口请求并用 db-mcp 校验。
使用 $api-blackbox-test-reporter 根据测试方案、评审结论和执行证据输出用例汇总、覆盖率评估和测试报告。
```

### 在 Claude Code 中使用

把仓库作为插件加载（放入 Claude Code 的插件目录，或用 `/plugin` 安装本地插件）。Claude Code 会自动发现根目录下的 `skills/` 和 `commands/`。可直接用斜杠命令：

```text
/blackbox 为当前接口需求编排完整黑盒测试流程
/blackbox-plan <需求或代码变更说明>
/blackbox-review <评审对象>
/blackbox-exec <执行范围与环境信息>
/blackbox-report <补充说明>
```

也可以不带命令直接描述需求，Claude Code 会按 Skill 的 `description` 自动选择对应阶段。

执行阶段依赖的 `db-mcp` 通过根目录 `.mcp.json` 声明，默认连接本机 HTTP MCP 地址 `http://127.0.0.1:8080/mcp`。使用插件前请先启动 db-mcp 的 HTTP 服务。

```bash
claude mcp add --transport http db-mcp http://127.0.0.1:8080/mcp
```

如果服务地址不同，可修改 `.mcp.json` 中的 `url`，或用上面的命令手动注册实际地址。

## 标准流程

1. 使用 `api-blackbox-test-planner` 分析需求、技术方案、本次代码变更和项目上下文，优先选择当前项目可用的结构化路由分析工具，不限定具体工具；没有可用工具时退回代码 diff、路由定义、API 文档、代码搜索和 Agent 推理。随后把变更文件/符号映射到直接影响接口、间接受影响接口、逻辑类似接口和编排链路，再输出测试范围、直接影响、潜在扩散影响、证据来源、置信度、业务场景拆解和场景边界覆盖。
2. 使用 `api-blackbox-test-reviewer` 创建三个隔离 Agent，独立核验证据、证伪原子主张并由裁判复查决定性证据；争议未闭合、角色或 executor 许可冲突时不得执行。
3. 只有 `final_verdict=pass` 且 `executor_allowed=true` 时，使用 `api-blackbox-test-executor` 执行真实 HTTP 或 gRPC 请求；执行前发现范围缺口时回 planner/reviewer 补证并重新评审。
4. 将 planner 输出、reviewer 结论和 executor 证据提供给 `api-blackbox-test-reporter`。
5. reporter 独立输出测试活动状态和发布决定：活动可完成为通过、失败或阻塞；只有全部发布门禁通过才允许发布。
6. 非通过报告给出根因、责任阶段和复验范围。

## 闭环和模板

- `api-blackbox-tester` 和 `api-blackbox-test-reporter` 共用 `skills/api-blackbox-tester/references/loop-state.md`，统一闭环状态机和最新 artifact 判定算法。
- 测试活动完成与发布放行分离：`TEST_CAMPAIGN_COMPLETED_FAIL/BLOCKED` 是合法活动终态，但发布决定必须为 `RELEASE_REJECT`；只有满足停止条件时才是 `TEST_CAMPAIGN_COMPLETED_PASS + RELEASE_PASS`。
- `api-blackbox-test-reviewer` 使用 `skills/api-blackbox-test-reviewer/references/review-template.md` 生成隔离角色与争议状态的人类阅读视图。
- `api-blackbox-test-executor` 使用 `skills/api-blackbox-test-executor/references/execution-template.md` 维护执行记录模板。
- `api-blackbox-test-reporter` 使用 `skills/api-blackbox-test-reporter/references/report-template.md` 维护报告模板。
- reporter 写入报告前必须运行分层自动门禁脚本；写入后必须在终端同步输出报告路径、用例汇总、测试成果汇报、未通过根因、覆盖率摘要、覆盖可信度、证据可信度和综合可信度、最终结论、下一步动作和剩余风险，且与报告内容一致。

## 文件输出规范

三个机器事实源必须写入同一需求目录；四个 Markdown 文件是可选生成视图：

```text
tests/【需求】_YYYYMMDD/测试方案.md
tests/【需求】_YYYYMMDD/测试用例评审.md
tests/【需求】_YYYYMMDD/执行记录.md
tests/【需求】_YYYYMMDD/测试报告.md
tests/【需求】_YYYYMMDD/代码影响分析.json
tests/【需求】_YYYYMMDD/测试策略.json
tests/【需求】_YYYYMMDD/执行证据.json
```

- `【需求】` 使用用户需求的简短标题；未提供时由 Skill 根据需求内容提炼。
- `YYYYMMDD` 使用执行当天日期，例如 `20260428`。
- 同一需求的 planner、reviewer、executor、reporter 必须复用同一个目录。
- 每个阶段完成后必须在回复中说明已写入的权威 JSON；生成 Markdown 时同时说明视图路径。

## 使用要求

- 支持 Skill/plugin 的 Codex 环境，或支持 plugin/Skill 的 Claude Code 环境。
- 用于规划阶段的项目源码或 API 文档。
- 用于执行阶段的可访问测试环境。
- 受保护接口所需的凭证或 token。
- 需要数据库准备或校验时，配置 [`db-mcp`](https://github.com/xiu86/db-mcp)。
- HTTP 接口通常使用 `curl`，gRPC 接口通常使用 `grpcurl`。

## 仓库结构

```text
.
├── .codex-plugin/plugin.json      # Codex 插件清单
├── .claude-plugin/plugin.json     # Claude Code 插件清单
├── .mcp.json                      # Claude Code 的 db-mcp 声明
├── commands/                      # Claude Code 斜杠命令
├── skills/
│   ├── api-blackbox-tester/
│   ├── api-blackbox-test-planner/
│   ├── api-blackbox-test-reviewer/
│   ├── api-blackbox-test-executor/
│   └── api-blackbox-test-reporter/
│       （每个 Skill 含 agents/openai.yaml；Codex 读取，Claude Code 忽略；部分含 references/ 模板）
├── scripts/                       # 跨平台通用的门禁校验脚本
└── docs/
    ├── architecture.md
    ├── release.md
    └── usage.md
```

## 文档

- [使用指南](docs/usage.md)
- [架构说明](docs/architecture.md)
- [发布流程](docs/release.md)
- [贡献指南](CONTRIBUTING.md)
- [变更日志](CHANGELOG.md)

## 质量门禁

插件使用 `contracts/` 定义三份机器事实、隔离评审和门禁规则；`scripts/validate_all.py` 固定执行 Contract、Semantic、Review、Release 四层校验。报告结论为通过前，深层 Schema、`scope_version`、语义可复算、争议闭合、执行活动和发布条件必须全部通过。

`scripts/run_quality_benchmark.py benchmarks/manifest.json` 在临时副本上运行通用变异。公开基准只验证内置合成样本和变异算子的门禁行为，不能据此宣称已经完成真实项目验证。

## 开发说明

当前项目以文档和配置为主，没有应用构建步骤。

修改 Skill 时请检查：

1. `SKILL.md` 的 front matter 中 `name` 和 `description` 是否准确。
2. 对应 `agents/openai.yaml` 的默认提示词和依赖声明是否同步。
3. 面向用户的行为变化是否已经更新 README 或 docs。
4. planner -> reviewer -> executor -> reporter 的交付物是否仍能衔接。
5. 三份权威 JSON 是否仍写入同一需求目录，Markdown 是否只作为按需生成视图。

## 许可证

本项目使用 MIT 许可证，详见 [LICENSE](LICENSE)。
