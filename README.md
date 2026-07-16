# api-blackbox-tester

> 用于阶段化接口黑盒测试的 Codex / Claude Code 双平台插件：编码前出方案，执行前评审测试用例，编码后执行真实 HTTP/gRPC 验证，最后生成基于证据的测试报告。

[![许可证：MIT](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF%E8%AF%81-MIT-yellow.svg)](LICENSE)
[![版本](https://img.shields.io/badge/version-0.8.0-0F766E.svg)](.codex-plugin/plugin.json)

## 项目定位

接口变更经常能通过单元测试，却仍然破坏客户端契约、数据库副作用或多接口业务链路。`api-blackbox-tester` 为 Codex 和 Claude Code 提供一套可重复的接口黑盒测试流程，把测试方案、用例评审、执行证据、最终报告和非通过后的修复复验闭环串联起来。

同一套 Skill、模板和门禁脚本在两个平台复用：Codex 使用 `.codex-plugin/plugin.json` 和各 Skill 的 `agents/openai.yaml`；Claude Code 使用 `.claude-plugin/plugin.json`、根目录 `.mcp.json` 和 `commands/` 斜杠命令。两套清单并列存在，互不影响。

它适合用于需要验证兼容性、边界条件、安全输入、数据库状态或跨多个接口编排链路的接口需求。

## 功能组成

本仓库包含 5 个 Codex Skill：

| Skill | 作用 |
| --- | --- |
| `api-blackbox-tester` | 统一入口，根据用户意图选择并串联四个测试阶段；报告非通过时按共享闭环状态机继续修复、验证、复验和再报告。 |
| `api-blackbox-test-planner` | 输出编码前或执行前的接口黑盒测试方案，优先使用当前项目可用的结构化路由分析工具生成结构化路由影响分析；没有可用工具时退回代码 diff、路由定义、API 文档、代码搜索和 Agent 推理。方案包含变更代码影响接口清单、风险驱动用例生成矩阵、断言计划、证据采集计划、影响范围初判、业务场景拆解、场景 x 边界/异常覆盖矩阵、字段语义矩阵和编排链路，并写入 `测试方案.md`。 |
| `api-blackbox-test-reviewer` | 由资深测试工程师、资深产品经理、资深软件工程师、安全工程师、测试证据审计员进行多角色评审，覆盖测试用例、业务场景拆解、变更代码影响接口清单、断言计划、证据包要求和场景边界覆盖；使用独立评审模板输出评分、门禁结论和退回项，并写入 `测试用例评审.md`。 |
| `api-blackbox-test-executor` | 执行真实接口请求，使用 [`db-mcp`](https://github.com/xiu86/db-mcp) 准备或校验数据；按执行模板记录请求、断言执行记录、证据包、矩阵回填、场景边界覆盖回填、跨接口一致性、编排链路和 DB 验证，并写入 `执行记录.md`。 |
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
2. 使用 `api-blackbox-test-reviewer` 组织多角色评审测试用例、变更代码影响接口清单、业务场景、数据计划、边界测试、安全测试和接口编排链路；低置信度影响项必须继续核实或补证，影响点关联接口未纳入测试范围且无豁免依据时不得通过。
3. 评审通过或有条件通过后，使用 `api-blackbox-test-executor` 执行真实 HTTP 或 gRPC 请求；执行前如果发现直接影响或扩散影响未覆盖，关键缺口回 planner，非关键补证项回 reviewer。
4. 将 planner 输出、reviewer 结论和 executor 证据提供给 `api-blackbox-test-reporter`。
5. 根据最终报告判断变更是通过、阻塞、部分通过还是失败。
6. 如果测试报告结论不是通过，当前流程不得完成：失败进入开发修复，部分通过补齐缺口，阻塞先自动解除；只有 agent 已尝试自动解除且缺口必须由用户或外部系统提供时，才进入 `WAIT_USER_INPUT` 暂停态。用户提供输入后必须回到 executor 复验，再由 reporter 重新评估。

## 闭环和模板

- `api-blackbox-tester` 和 `api-blackbox-test-reporter` 共用 `skills/api-blackbox-tester/references/loop-state.md`，统一闭环状态机和最新 artifact 判定算法。
- 只有测试报告结论为通过时闭环完成；阻塞不是完成态，`WAIT_USER_INPUT` 和 `FIXED_WAIT_RESTART` 都只是暂停态。
- `api-blackbox-test-reviewer` 使用 `skills/api-blackbox-test-reviewer/references/review-template.md` 维护评分模型、Must Pass、Reject If 和完整评审输出模板。
- `api-blackbox-test-executor` 使用 `skills/api-blackbox-test-executor/references/execution-template.md` 维护执行记录模板。
- `api-blackbox-test-reporter` 使用 `skills/api-blackbox-test-reporter/references/report-template.md` 维护报告模板。
- reporter 写入报告前必须运行分层自动门禁脚本；写入后必须在终端同步输出报告路径、用例汇总、测试成果汇报、未通过根因、覆盖率摘要、覆盖可信度、证据可信度和综合可信度、最终结论、下一步动作和剩余风险，且与报告内容一致。

## 文件输出规范

四个阶段必须生成对应 Markdown 文件，默认保存在项目根目录：

```text
tests/【需求】_YYYYMMDD/测试方案.md
tests/【需求】_YYYYMMDD/测试用例评审.md
tests/【需求】_YYYYMMDD/执行记录.md
tests/【需求】_YYYYMMDD/测试报告.md
```

- `【需求】` 使用用户需求的简短标题；未提供时由 Skill 根据需求内容提炼。
- `YYYYMMDD` 使用执行当天日期，例如 `20260428`。
- 同一需求的 planner、reviewer、executor、reporter 必须复用同一个目录。
- 每个阶段完成后必须在回复中说明已写入的文件路径。

## 使用要求

- 支持 Skill/plugin 的 Codex 环境，或支持 plugin/Skill 的 Claude Code 环境。
- 用于规划阶段的项目源码或 API 文档。
- 用于执行阶段的可访问测试环境。
- 受保护接口所需的凭证或 token。
- 需要数据库准备或校验时，配置 [`db-mcp`](https://github.com/xiu86/db-mcp)。
- HTTP 接口通常使用 `curl`，gRPC 接口通常使用 `grpcurl`。

执行阶段不得在未确认安全的环境中运行破坏性测试，也不得默认修改生产或疑似生产数据。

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
- [安全策略](SECURITY.md)
- [变更日志](CHANGELOG.md)

## 质量门禁

插件使用 `contracts/` 定义工作流、artifact、评审角色、证据包和门禁规则；使用 `scripts/validate_all.py` 执行结构、结构化路由影响分析、内容、多角色评审、追踪、证据、通过门禁和非通过闭环校验。报告结论为通过前，覆盖可信度和证据可信度都必须满足门禁要求。

## 开发说明

当前项目以文档和配置为主，没有应用构建步骤。

修改 Skill 时请检查：

1. `SKILL.md` 的 front matter 中 `name` 和 `description` 是否准确。
2. 对应 `agents/openai.yaml` 的默认提示词和依赖声明是否同步。
3. 面向用户的行为变化是否已经更新 README 或 docs。
4. planner -> reviewer -> executor -> reporter 的交付物是否仍能衔接。
5. 四个阶段是否仍按 `tests/【需求】_YYYYMMDD/阶段.md` 规则写入文件。

## 许可证

本项目使用 MIT 许可证，详见 [LICENSE](LICENSE)。
