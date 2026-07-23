# 发布流程

本页描述仓库维护者在发布插件包前应验证的内容。插件产生的 `validation_result` 仅校验测试事实，不替代组织审批。

## 版本规则

- `MAJOR`：不兼容的 Skill 或 artifact 契约变化。
- `MINOR`：新增能力或流程变化。
- `PATCH`：修复与文档更新。

`.codex-plugin/plugin.json` 与 `.claude-plugin/plugin.json` 必须一致。本轮协议收敛不提升版本，仍为 `0.10.0`。

## 当前协议检查

发布包必须一致描述：

- `代码影响分析.json`、`测试策略.json`、`执行证据.json` 是三个机器事实源，共享 `scope_version`。
- `测试方案.md` 和 `测试报告.md` 是仅有的 Markdown 视图，必需但不参与门禁判断。
- planner 必须生成 `测试方案.md`；reporter 必须先从三个 JSON 生成或刷新 `测试报告.md`，再执行四层校验。
- planner 从真实 Git 重算 `base..HEAD`、暂存、未暂存、删除和未跟踪路径，并完成八类 discovery planes。
- `planner_candidate_ids`、`business_coverage_candidate_ids`、`code_impact_candidate_ids`、`security_evidence_candidate_ids` 的并集等于候选全集。
- T0-T4 均包含 `business_coverage_reviewer`、`code_impact_reviewer`、`security_evidence_reviewer` 三条记录，结论写入 `review_state`，执行许可为 `executor_allowed`。
- 三条记录应在隔离上下文中分别产生；本地 `agent_id/context_id` 只供审计，不能密码学证明身份或独立性。
- 运行时新影响触发结构化扩圈，并使 `scope_version` 恰好加一。
- 业务规则引用具体 `assertion_ids` 或 `db_check_ids`；未知断言类型失败关闭，状态和值比较可独立重算。
- `max_search_combinations` 是整个策略的全局累计组合搜索上限。
- `validation_result` 由阻断事实重算，只能是 `VALIDATION_PASS` 或 `VALIDATION_REJECT`。

## 四层检查

`scripts/validate_all.py` 按 Contract、Semantic、Review、Validation 顺序运行。任何层失败都要保留真实失败证据，不能用主观评分、总分阈值或 Markdown 文本绕过。

## 发布前命令

```bash
python3 scripts/validate_docs_sync.py
pytest -q tests
python3 scripts/run_quality_benchmark.py benchmarks/manifest.json
```

质量 benchmark 在隔离临时 Git 仓库内创建基线提交、忽略 artifact 目录，并生成本地 `api/user.go` 合成变化。检查指标只有 `mutation_score`、`false_reject_rate`、`critical_escape_rate` 及其样本数量；不使用主观综合分数。

发布前还应检查：

1. 两个平台清单、README 徽章、commands、contracts、Skills 和 references 口径一致。
2. 三个 JSON 和两个 Markdown 能在同一目录完成端到端验证。
3. 有效样本误拒数为零，关键变异逃逸数为零，所有非等价变异被检出。
4. 当前变更没有引入兼容模式、调度器、服务、额外 artifact、时间预算或身份签名。
