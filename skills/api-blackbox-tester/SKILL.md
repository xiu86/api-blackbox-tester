---
name: api-blackbox-tester
description: 作为接口黑盒测试插件的统一编排入口使用。当用户需要完整黑盒测试流程，或需要选择方案、评审、执行和报告阶段时使用。
---

# 接口黑盒测试编排入口

## 目标

按 `planner -> reviewer -> executor -> reporter` 完成接口黑盒测试。核心目标是尽量发现所有可识别影响、把必测影响转成可执行用例，并用可复算证据判断结果。插件只给出测试校验结论，不代替发布审批。

## 事实源与视图

同一 `tests/【需求】_YYYYMMDD/` 目录必须包含：

- `代码影响分析.json`：真实 Git 变更范围、八类影响来源、候选影响、传播路径、R0-R4 和候选对账。
- `测试策略.json`：T0-T4、覆盖义务、约束组合、候选用例、三类评审职责和停止条件。
- `执行证据.json`：请求、活动状态、断言、DB/副作用检查、执行结果、扩圈事件、统计和 `validation_result`。
- `测试方案.md`：人类阅读的测试计划。
- `测试报告.md`：人类阅读的测试结果。

三个 JSON 是机器事实源并使用同一 `scope_version`。两个 Markdown 是必需的人类视图，但不是门禁事实；数字和结论必须从 JSON 生成。

生命周期顺序不可倒置：planner 必须生成 `测试方案.md` 后才能交给 reviewer；reporter 必须先从三份 JSON 生成或刷新 `测试报告.md`，再执行四层校验，因为 Contract 会检查两个必需视图。

## 防漏测门禁

1. 从 `base_commit` 到当前工作区重新读取 Git，合并 `base..HEAD`、暂存、未暂存、删除和未跟踪文件；自报路径和指纹只用于对比。
2. 完成入口、调用关系、数据、状态、基础设施、异步、消费方契约、运行历史八类影响来源。
3. `impact_candidates` 必须等于 planner、业务与测试覆盖评审、代码影响评审、安全与结果证据评审四个候选集合的并集。
4. 关键候选和关键搜索前沿不得处于未解决状态；执行发现新影响时，扩圈事件必须把 `scope_version` 连续推进一版。
5. 每个必测影响必须形成覆盖义务，每个义务必须由选中且通过的用例和当前范围证据支撑。

候选影响、必测影响和测试用例是三个集合。先尽量发现候选，再依据传播路径和可观察结果决定是否必测，最后选择覆盖全部义务的最小用例集。不得以减少用例为由删除必测义务。

## 结果可信门禁

- 断言只支持状态值相等和普通值相等；未知类型失败关闭。
- DB/副作用检查使用类型敏感的值相等比较。
- 每条业务决策规则必须引用具体 `assertion_ids` 或 `db_check_ids`，并与执行该规则的用例一致。
- `report_counts`、组合覆盖、类别覆盖和效率计数由校验器重算。
- `validation_result` 只能是 `VALIDATION_PASS` 或 `VALIDATION_REJECT`，并且必须与所有阻断条件的重算结果一致。

不使用主观分数或固定分数阈值代替事实门禁。保留可复算的用例数、覆盖率、变异检出率、误拒率和关键逃逸率。

## 三类评审职责

T0-T4 都必须包含：

- `business_coverage_reviewer`：业务场景、边界、异常、权限和覆盖义务。
- `code_impact_reviewer`：Git 变更、代码传播路径、技术依赖和候选影响。
- `security_evidence_reviewer`：安全影响、断言、DB/副作用和结果证据。

实际执行时应使用隔离上下文。`agent_id` 和 `context_id` 只作为本地审计标签，能够检查三条记录是否不同，不能被描述为密码学身份或不可伪造的独立性证明。

四个候选集合的机器字段固定为 `planner_candidate_ids`、`business_coverage_candidate_ids`、`code_impact_candidate_ids`、`security_evidence_candidate_ids`。三类职责记录、争议和执行许可写入 `review_state`；仅 `executor_allowed=true` 可执行。

## 组合搜索

只在存在共享规则、状态、权限、数据、副作用或历史缺陷依据的交互组内使用组合策略。`max_search_combinations` 是整个测试策略所有必需交互组的累计搜索上限，不是每组单独额度。超过上限时拆分变更或交互组，不能删掉必测目标。

## 四层校验

`scripts/validate_all.py` 固定执行：

1. `Contract`：三份 JSON、两份 Markdown、Schema、证据引用和 `scope_version`。
2. `Semantic`：真实 Git 范围、影响闭合、用例选择、组合预算、断言和执行统计。
3. `Review`：三类评审职责、争议闭合、最终结论和执行许可。
4. `Validation`：从全部事实重算 `VALIDATION_PASS` 或 `VALIDATION_REJECT`。

测试活动可以是 `completed_pass`、`completed_fail` 或 `completed_blocked`。失败和阻塞也可以形成完整报告，但校验结果必须与事实一致。

## 阶段路由

- 方案：使用 `$api-blackbox-test-planner`。
- 评审：使用 `$api-blackbox-test-reviewer`。
- 执行：使用 `$api-blackbox-test-executor`。
- 报告：使用 `$api-blackbox-test-reporter`。

完整流程必须按顺序执行；用户只要求一个阶段时，复用同目录的现有事实，不擅自重做其他阶段。
