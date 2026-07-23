# 测试 Artifact 契约

## 文件

同一目录必须有三份机器事实和两份人类视图：

- `代码影响分析.json`
- `测试策略.json`
- `执行证据.json`
- `测试方案.md`
- `测试报告.md`

Markdown 不参与门禁事实判断，但必须能从 JSON 生成。证据引用只能使用 JSON 内部定位符，或 `测试方案.md#...`、`测试报告.md#...` 锚点。

## 四层校验

1. Contract：文件、Schema、证据引用和 `scope_version`。
2. Semantic：真实 Git 范围、影响、选择、组合、断言、DB/副作用和统计重算。
3. Review：三类职责、争议、最终结论和 `executor_allowed`。
4. Validation：从阻断条件重算 `validation_result`。

## 必要事实

- 真实 Git 范围包含 base 到 HEAD、暂存、未暂存、删除和未跟踪文件。
- 八类影响来源完成或有证据地不适用。
- `planner_candidate_ids`、`business_coverage_candidate_ids`、`code_impact_candidate_ids`、`security_evidence_candidate_ids` 并集等于候选全集。
- 关键影响和关键搜索前沿全部闭合。
- T0-T4 都有 `business_coverage_reviewer`、`code_impact_reviewer`、`security_evidence_reviewer` 三类评审记录；结论写入 `review_state`，执行许可为 `executor_allowed`。
- 组合搜索使用整个策略的累计上限。
- 未知断言失败关闭；业务规则绑定具体 `assertion_ids` 或 `db_check_ids`。
- 运行时扩圈连续增加 `scope_version`。
- `执行证据.json` 保存活动 `exit_code`、`category_results` 和可复算的 `validation_result`。

`agent_id/context_id` 是审计标签，不是身份签名或不可伪造证明。
