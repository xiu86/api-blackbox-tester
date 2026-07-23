---
name: api-blackbox-test-executor
description: 编码后接口黑盒测试执行 Skill。用于执行当前范围的选中用例并记录可复算请求、断言和 DB 或副作用证据。
---

# 编码后接口黑盒测试执行

## 前置条件

读取同一目录的 `代码影响分析.json` 和 `测试策略.json`。只有 `review_state.final_verdict=pass` 且 `executor_allowed=true` 才能执行。只执行 `selected=true` 的用例，不得跳过必测义务。

## 输出

写入 `执行证据.json`。执行阶段不生成额外 Markdown；最终人类视图由 `测试报告.md` 提供。

必须记录：

- 每个已执行用例的独立 HTTP/gRPC 请求事实。
- 活动 `exit_code` 和状态；非零退出码不得自报通过。
- 状态值相等或普通值相等断言；不使用校验器无法重算的断言类型。
- 写接口的 DB 或可观察副作用值比较。
- 正常、边界、异常、权限四类 `category_results`。
- 覆盖义务、交互目标和业务决策规则结果。
- 候选、选中、执行、请求、DB 操作、扩圈和成本统计。
- 业务决策规则使用的 `assertion_ids` 与 `db_check_ids`。
- `test_campaign_status` 与 `validation_result`。

证据使用稳定内部定位符，例如 `request://`、`assertion://`、`db-check://` 和 `activity://`。定位符绑定当前 JSON 实体，但不冒充外部防篡改证明。

## 断言与业务规则

- `status`：预期状态与实际状态相等，并与请求事实一致。
- `equals`：预期值与实际值按 JSON 类型敏感比较。
- DB/副作用：预期值与实际值按 JSON 类型敏感比较。
- 业务决策规则必须引用具体断言或 DB 检查 ID；证据必须来自执行该规则的同一用例。

## 运行时扩圈

发现计划外依赖、副作用、接口差异或传播失败时：

1. 写入 `new_runtime_impacts`。
2. 回到 planner/reviewer，把候选加入新版影响分析。
3. 写入 `expansion_events`，要求 `to_scope_version = from_scope_version + 1`。
4. 三份 JSON 一起升级到新版本，旧范围证据不得为新增影响背书。

执行完成后运行 `scripts/validate_all.py`。失败事实应形成 `completed_fail + VALIDATION_REJECT`，阻塞事实应形成 `completed_blocked + VALIDATION_REJECT`；不得为了得到通过而改业务代码或自报结果。
