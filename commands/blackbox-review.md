---
description: 五角色评审风险分层测试方案的完整性和效率
---

使用 `api-blackbox-test-reviewer` Skill 评审：$ARGUMENTS

核对 `测试方案.md`、`代码影响分析.json`、`测试策略.json` 的 scope_version 和内容一致性；五角色分别评审，并基于同一基线独立二次发现，处理 secondary_discovery_gap、cross_source_disagreement、unmerged_candidate_ids，复算发现平面、搜索前沿、候选处置和最终测试圈层。禁止接口级全局 pairwise，要求必测有效交互覆盖率和必测决策规则覆盖率均为 100%，分别给出覆盖完整性门禁与测试效率门禁结论；任一失败不得进入 executor。
