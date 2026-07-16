---
description: 编排接口黑盒测试全流程（方案 → 评审 → 执行 → 报告）并处理非通过闭环
---

使用 `api-blackbox-tester` Skill 为以下需求编排完整的接口黑盒测试流程。

需求 / 上下文：$ARGUMENTS

按 planner → reviewer → executor → reporter 顺序推进：

1. planner 优先选择当前项目可用的结构化路由分析工具输出结构化路由影响分析，再输出变更代码影响接口清单、风险驱动用例矩阵、断言计划和证据采集计划。
2. reviewer 由资深测试工程师、资深产品经理、资深软件工程师、安全工程师、测试证据审计员五角色评审，通过或有条件通过后才允许执行。
3. executor 执行真实 HTTP/gRPC 请求，用 db-mcp 准备或校验数据，记录断言执行记录、证据包、DB/副作用证据。
4. reporter 前运行 `scripts/validate_all.py`，输出覆盖可信度、证据可信度、综合可信度和最终结论。

阶段文件写入 `tests/【需求】_YYYYMMDD/`。如果 reporter 结论不是通过，必须进入非通过强制闭环，不得以“已完成”结束。
