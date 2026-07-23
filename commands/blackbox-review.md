---
description: 由三类评审职责核验影响、覆盖和结果证据
---

使用 `api-blackbox-test-reviewer` Skill 评审：$ARGUMENTS

分别执行 `business_coverage_reviewer`、`code_impact_reviewer`、`security_evidence_reviewer`，把 `planner_candidate_ids`、`business_coverage_candidate_ids`、`code_impact_candidate_ids`、`security_evidence_candidate_ids` 合并为候选全集，把结论和争议写入 `测试策略.json.review_state`。三条记录应来自隔离上下文；本地 ID 只作审计标签。Review 通过且 `executor_allowed=true` 后才能执行。
