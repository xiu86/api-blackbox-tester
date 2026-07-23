# 使用指南

## 1. 调用完整流程

Codex：

```text
使用 $api-blackbox-tester 为当前需求执行 planner、reviewer、executor、reporter 完整流程。
```

Claude Code：

```text
/blackbox 为当前需求执行完整接口黑盒测试流程
```

也可分别调用 `$api-blackbox-test-planner`、`$api-blackbox-test-reviewer`、`$api-blackbox-test-executor`、`$api-blackbox-test-reporter`，或对应 `/blackbox-*` 命令。

## 2. Planner

planner 必须从 `base_commit` 到当前真实 Git 工作区重算提交、暂存、未暂存、删除和未跟踪范围，不能信任自报 changed paths。随后完成入口、调用图、数据、状态、基础设施、异步、消费方契约、运行历史八类 discovery planes，并形成 R0-R4 影响圈层和 T0-T4 策略。

`代码影响分析.json.reconciliation` 使用四来源字段：

- `planner_candidate_ids`
- `business_coverage_candidate_ids`
- `code_impact_candidate_ids`
- `security_evidence_candidate_ids`

四者并集必须等于 `impact_candidates`。`max_search_combinations` 约束所有必需风险交互组的累计搜索总量。业务决策规则必须预先绑定 `assertion_ids` 或 `db_check_ids`。

planner 必须生成：

```text
tests/【需求】_YYYYMMDD/代码影响分析.json
tests/【需求】_YYYYMMDD/测试策略.json
tests/【需求】_YYYYMMDD/测试方案.md
```

## 3. Reviewer

T0-T4 都必须有三类记录：

- `business_coverage_reviewer`
- `code_impact_reviewer`
- `security_evidence_reviewer`

三类职责分别核验业务覆盖、代码传播、安全与结果证据，并把新候选合并到四来源并集。记录、争议和最终结论写入 `测试策略.json.review_state`；仅 `executor_allowed=true` 可继续执行。

三条记录应在隔离上下文中分别产生。`agent_id`、`context_id` 与本地 JSON 是审计标签，不是身份签名，也不能密码学证明上下文独立。

## 4. Executor

executor 读取同一 `scope_version` 的 `代码影响分析.json` 与 `测试策略.json`，只执行选中用例，并写入 `执行证据.json`。必须记录独立请求、活动 `exit_code`、`category_results`、可复算断言、DB/副作用、覆盖义务、交互目标和客观计数。

断言只使用 `status` 或类型敏感 `equals`。发现计划外依赖、副作用、接口差异或传播失败时，先记录运行时影响，再回 planner/reviewer 生成结构化扩圈事件并把 `scope_version` 恰好增加一版。

## 5. Reporter

reporter 读取三个 JSON，必须先生成或刷新必需的 `测试报告.md`，再运行：

```bash
python3 scripts/validate_all.py tests/【需求】_YYYYMMDD
```

该入口依次执行 Contract、Semantic、Review、Validation。校验器独立重算范围、覆盖、断言、DB/副作用、统计和 `validation_result`；报告不得手工覆盖事实。Contract 执行时两份 Markdown 必须已经存在，因此不能把报告生成推迟到校验之后。

`VALIDATION_PASS` 表示当前测试事实无阻断，`VALIDATION_REJECT` 表示存在失败、阻塞、范围缺口、证据缺口或事实冲突。两者都不是发布审批。

## 6. 完整目录

```text
tests/【需求】_YYYYMMDD/
├── 代码影响分析.json
├── 测试策略.json
├── 执行证据.json
├── 测试方案.md
└── 测试报告.md
```

三个 JSON 是机器事实；两个 Markdown 是必需的人类视图，但不参与门禁。执行中任何范围变化都要求三份 JSON 使用同一个新 `scope_version`。

## 7. 本地质量检查

```bash
python3 scripts/validate_docs_sync.py
python3 scripts/run_quality_benchmark.py benchmarks/manifest.json
```

benchmark 在临时 Git 仓库内运行合成变更，只报告 `mutation_score`、`false_reject_rate`、`critical_escape_rate` 和样本数量。它不访问外部系统，也不证明真实项目没有未知影响。
