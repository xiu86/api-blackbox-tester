---
description: 从机器证据输出测试活动状态与发布决定
---

使用 `api-blackbox-test-reporter` Skill 报告：$ARGUMENTS

运行 `scripts/validate_all.py`，从三个 JSON 机器事实源和 Markdown 视图推导有界完整性、发现平面完成率、搜索前沿闭合率、候选影响处置率、三个圈层复算值、必测有效交互覆盖率、必测决策规则覆盖率、efficiency_metrics、可信度、测试活动状态和发布决定。只证明声明边界内闭合；失败或阻塞活动发布决定必须为 `RELEASE_REJECT`。
