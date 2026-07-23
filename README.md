# api-blackbox-tester

> Codex / Claude Code 双平台接口黑盒测试插件：从真实代码范围形成测试策略，执行真实 HTTP/gRPC 验证，并以机器事实给出可复算的测试校验结果。

[![许可证：MIT](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF%E8%AF%81-MIT-yellow.svg)](LICENSE)
[![版本](https://img.shields.io/badge/version-0.10.0-0F766E.svg)](.codex-plugin/plugin.json)

## 当前协议

流程固定为 `planner -> reviewer -> executor -> reporter`：

1. planner 从 `base_commit` 到当前真实 Git 工作区重算 `base..HEAD`、暂存、未暂存、删除和未跟踪路径；八类 discovery planes 覆盖入口、调用图、数据、状态、基础设施、异步、消费方契约和运行历史，并从两份机器事实生成必需的 `测试方案.md`。
2. 候选全集是 `planner_candidate_ids`、`business_coverage_candidate_ids`、`code_impact_candidate_ids`、`security_evidence_candidate_ids` 四个集合的并集。关键候选和关键前沿未闭合时不得执行。
3. T0-T4 都要求 `business_coverage_reviewer`、`code_impact_reviewer`、`security_evidence_reviewer` 三类职责记录；结论写入 `review_state`，仅 `executor_allowed=true` 可以进入 executor。
4. executor 记录独立请求、活动、可复算断言、DB/副作用和类别事实。运行时发现新影响必须回到 planner/reviewer 扩圈，并把 `scope_version` 恰好增加一版。
5. reporter 必须先从三个 JSON 生成或刷新必需的 `测试报告.md`，再运行 Contract、Semantic、Review、Validation 四层校验。`validation_result` 只能是 `VALIDATION_PASS` 或 `VALIDATION_REJECT`，表示测试事实的一致性校验，不是组织发布审批。

业务决策规则必须引用具体 `assertion_ids` 或 `db_check_ids`。断言仅支持校验器可独立重算的 `status` 和类型敏感 `equals`；未知类型失败关闭。`max_search_combinations` 是所有必需交互组的全局累计搜索上限。

三类评审记录是协议必需事实，实际执行时应由隔离上下文分别产生。`agent_id`、`context_id` 和本地 JSON 只能作为审计标签及去重依据，不能以密码学方式证明真实身份或上下文独立性。

## Artifact 契约

同一 `tests/【需求】_YYYYMMDD/` 目录只包含三份机器事实和两份 Markdown 视图：

```text
代码影响分析.json
测试策略.json
执行证据.json
测试方案.md
测试报告.md
```

前三份 JSON 是门禁事实源并共享 `scope_version`。`测试方案.md` 和 `测试报告.md` 是必需的人类视图，只能由 JSON 生成且不参与门禁判断。

## Skills 与命令

| Skill | 职责 |
| --- | --- |
| `api-blackbox-tester` | 编排完整流程和四层校验。 |
| `api-blackbox-test-planner` | 生成真实 Git 范围、八类发现、R0-R4、T0-T4、覆盖义务和测试方案。 |
| `api-blackbox-test-reviewer` | 完成三类职责评审和四来源候选对账。 |
| `api-blackbox-test-executor` | 执行选中用例并记录机器证据与扩圈事件。 |
| `api-blackbox-test-reporter` | 从三个 JSON 生成报告并解释 `validation_result`。 |

Codex 示例：

```text
使用 $api-blackbox-tester 为当前接口需求执行完整黑盒测试流程。
```

Claude Code 对应命令为 `/blackbox`、`/blackbox-plan`、`/blackbox-review`、`/blackbox-exec`、`/blackbox-report`。

## 本地依赖与验证

数据库准备或校验使用 [`db-mcp`](https://github.com/xiu86/db-mcp)。`.mcp.json` 默认连接本机 `http://127.0.0.1:8080/mcp`：

```bash
claude mcp add --transport http db-mcp http://127.0.0.1:8080/mcp
python3 scripts/validate_all.py tests/【需求】_YYYYMMDD
python3 scripts/validate_docs_sync.py
python3 scripts/run_quality_benchmark.py benchmarks/manifest.json
```

质量基准只报告 `mutation_score`、`false_reject_rate`、`critical_escape_rate` 及对应样本数量。它只证明内置合成样本和变异算子的当前行为，不证明真实项目的未知影响为零。

更多细节见 [架构说明](docs/architecture.md)、[使用指南](docs/usage.md) 和 [发布流程](docs/release.md)。
