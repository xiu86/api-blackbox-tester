---
description: 编排风险圈层黑盒测试全流程并独立给出发布决定
---

使用 `api-blackbox-tester` Skill 为以下需求编排 planner → reviewer → executor → reporter。

需求 / 上下文：$ARGUMENTS

planner 固定变更基线，完成八类发现平面、候选影响、搜索前沿闭合、R0-R4 和 T0-T4 可复算圈层，把 required 影响转成覆盖义务，以约束驱动的风险交互组选择最小充分用例；reviewer 独立二次发现并对账，要求必测有效交互覆盖率和必测决策规则覆盖率均为 100%；executor 对照计划影响图与实际观察结果，记录 efficiency_metrics，新影响触发 scope_version + 1；reporter 输出有界完整性指标、测试活动状态和发布决定。禁止接口级全局 pairwise，不承诺未知影响绝对为零。阶段文件写入 `tests/【需求】_YYYYMMDD/`。
