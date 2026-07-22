---
description: 输出 Change Atom、影响圈层和最小充分测试方案
---

使用 `api-blackbox-test-planner` Skill 处理以下需求：$ARGUMENTS

固定 analysis_baseline，完成八类 discovery_planes、impact_candidates、传播路径和 frontier_closure，复算 confirmed_max_ring、mandatory_search_ring、required_test_ring 和 R0-R4，再选择 T0-T4 策略。候选影响不直接等同必测节点或测试用例；禁止接口级全局 pairwise，以覆盖义务和约束驱动的风险交互组选择最小充分用例集。写入 `代码影响分析.json`、`测试策略.json`；`测试方案.md` 仅作可选生成视图。
