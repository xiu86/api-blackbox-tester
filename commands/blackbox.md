---
description: 编排影响发现、三职责评审、真实执行和结果报告
---

使用 `api-blackbox-tester` Skill 为以下需求执行 planner -> reviewer -> executor -> reporter：

$ARGUMENTS

从真实 Git 范围和八类影响来源建立候选全集，将 `planner_candidate_ids` 与 `business_coverage_reviewer`、`code_impact_reviewer`、`security_evidence_reviewer` 三类职责候选取并集；关键影响必须闭合。业务规则绑定具体断言或 DB 检查，组合搜索使用整个策略的累计上限。保留 `代码影响分析.json`、`测试策略.json`、`执行证据.json`、`测试方案.md` 和 `测试报告.md`，最终运行 Contract、Semantic、Review、Validation 四层校验。
