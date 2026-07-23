---
description: 执行当前范围的选中用例并记录可复算机器证据
---

使用 `api-blackbox-test-executor` Skill 执行：$ARGUMENTS

读取 `代码影响分析.json` 和 `测试策略.json`，执行当前 `scope_version` 的选中用例，把独立请求、活动 `exit_code/status`、`assertion_ids`、`db_check_ids`、`category_results`、交互结果、统计和 `validation_result` 写入 `执行证据.json`。发现新影响时回到 planner/reviewer，连续增加 `scope_version`，不得让旧证据覆盖新增范围。
