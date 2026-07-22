---
description: 执行当前范围的最小充分用例并记录机器证据
---

使用 `api-blackbox-test-executor` Skill 执行：$ARGUMENTS

评审通过后执行当前 scope_version 的选中用例，记录真实请求、断言、证据包、DB/副作用、interaction_results 和 efficiency_metrics 到 `执行记录.md` 与 `执行证据.json`，并对照计划影响图与实际观察结果；计划外事实写入 runtime_impact，触发自适应扩圈，范围变化时回到 planner/reviewer 生成 scope_version + 1。
