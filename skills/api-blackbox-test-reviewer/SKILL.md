---
name: api-blackbox-test-reviewer
description: 测试策略三职责评审门禁。用于核验影响范围、业务覆盖、技术传播、安全与执行证据，并决定是否允许进入执行阶段。
---

# 接口黑盒测试策略评审

## 输入与输出

读取同一 `scope_version` 的 `代码影响分析.json` 和 `测试策略.json`，把结论写回 `测试策略.json.review_state`，并把三类评审发现的候选 ID 写入 `代码影响分析.json.reconciliation`。不生成额外评审 Markdown。

## 三类职责

T0-T4 一律需要三条记录：

1. `business_coverage_reviewer`：核验业务场景、正常/边界/异常/权限类别、状态与数据边界、覆盖义务和用例映射。
2. `code_impact_reviewer`：基于真实 Git 范围核验直接和扩散影响、八类来源、传播边、搜索前沿和技术依赖。
3. `security_evidence_reviewer`：核验安全影响、断言设计、DB/副作用、证据定位和结果是否可重算。

三条职责应使用隔离上下文独立检查原始材料，再交换决定性证据。`agent_id/context_id` 只用于记录去重，不得声称它们能证明真实身份或不可伪造的上下文独立。

## 候选对账

`reconciliation` 必须包含：

- `planner_candidate_ids`
- `business_coverage_candidate_ids`
- `code_impact_candidate_ids`
- `security_evidence_candidate_ids`

四个集合的并集必须等于 `impact_candidates`。任何新候选都必须进入全集并处置为 `required`、有证据的 `excluded` 或 `unresolved`；关键候选不得保持 `unresolved`。

## 评审规则

- 每项争议使用稳定 ID，记录主张、证据、状态和解决结论。
- 最终 `pass` 要求三类职责均为 `pass`，且所有争议均为 `supports_report`。
- 任一职责 `reject` 时最终结论为 `reject`；没有拒绝但存在 `needs_evidence` 时为 `insufficient_evidence`。
- `executor_allowed` 仅在最终结论为 `pass` 时为 `true`。
- 评审不能修改被测业务实现，也不能通过降低圈层或删除义务获得通过。

评审完成后运行 `scripts/validate_all.py`。Review 层失败时不得进入 executor。
