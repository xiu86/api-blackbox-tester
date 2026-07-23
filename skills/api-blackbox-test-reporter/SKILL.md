---
name: api-blackbox-test-reporter
description: 接口黑盒测试报告 Skill。用于从三份机器事实生成测试报告、覆盖明细、失败根因、复验范围和非权威校验结果。
---

# 接口黑盒测试报告

## 输入与事实边界

读取同一 `scope_version` 的 `代码影响分析.json`、`测试策略.json` 和 `执行证据.json`。必须先从三份 JSON 生成或刷新必需的 `测试报告.md`，再运行 `scripts/validate_all.py` 的 Contract、Semantic、Review、Validation 四层校验。报告只能展示和解释机器事实，不能自由修改数字、覆盖项或结论；校验失败时保留真实失败结果并更新报告中的失败项，不得删除必需视图绕过 Contract。

## 报告内容

使用 `references/report-template.md`，至少输出：

- 真实 Git 基线与 changed paths 对账。
- 八类影响来源状态、候选处置、搜索前沿和四来源候选并集。
- R0-R4、T0-T4、覆盖义务、选中用例和未覆盖项。
- 必测有效交互和必测业务决策规则覆盖。
- 计划、执行、通过、失败、跳过、阻塞、未执行数量。
- 状态断言、值断言、DB/副作用检查及其内部证据定位符。
- 测试发现问题、根因、责任阶段、修复状态和复验范围。
- `mutation_score`、`false_reject_rate`、`critical_escape_rate` 等有实际样本支撑的客观指标。
- `test_campaign_status` 和 `validation_result`。

不输出主观分数或分数等级。指标不能掩盖未解决关键影响、缺失证据或失败断言。

## 结论规则

- `VALIDATION_PASS`：四层校验均通过，所有必测目标有当前范围的通过证据。
- `VALIDATION_REJECT`：任一校验条件不满足，或测试活动为失败/阻塞。

该字段表示插件对测试事实的一致性校验，不是发布审批。报告可给出测试建议，但不得把插件结论描述成组织发布授权。

非通过报告必须逐项说明：失败事实、直接证据、根因或待补证项、责任阶段、修复动作、复验用例与剩余风险。证据不足时写明缺失的决定性证据，不把推断写成事实。
