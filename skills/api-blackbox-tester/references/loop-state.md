# 测试活动状态

## 阶段

- `PLANNED`：已有影响分析、测试策略和测试方案。
- `REVIEWED_PASS`：三类评审职责通过，`executor_allowed=true`。
- `EXECUTED`：已有当前 `scope_version` 的执行证据。
- `completed_pass`：必测目标均执行并通过。
- `completed_fail`：测试活动完成并确认失败事实。
- `completed_blocked`：缺少环境、数据、凭证或依赖，无法完成执行。

## 校验结果

- `VALIDATION_PASS`：四层校验重算后没有阻断条件。
- `VALIDATION_REJECT`：存在失败、阻塞、范围缺口、证据缺口或事实冲突。

测试活动状态与校验结果是事实组合，不是两套流程。失败和阻塞可以正常结束取证，但必须保留真实结果，不得修改业务代码、缩减范围或伪造证据来获得通过。

## 范围变化

发现运行时新影响时，回到 planner/reviewer，把候选写入新版影响分析，并使 `to_scope_version = from_scope_version + 1`。三份 JSON 使用同一新版本；旧范围的执行事实不能覆盖新增影响。
