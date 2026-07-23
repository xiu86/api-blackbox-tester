# 架构说明

## 边界

插件只校验测试事实，不承担组织发布审批。系统保留三个机器事实源：`代码影响分析.json`、`测试策略.json`、`执行证据.json`，以及两个必需生成视图：`测试方案.md`、`测试报告.md`。三份 JSON 共享 `scope_version`；Markdown 不参与门禁决策。

## 数据流

```text
真实 Git 工作区
  -> planner: 八类发现 + 影响图 + R0-R4 + T0-T4 + 必需测试方案.md
  -> reviewer: 四来源候选并集 + 三类职责 review_state
  -> executor: 请求/活动/断言/DB/副作用 + 运行时扩圈
  -> reporter: 先生成/刷新必需测试报告.md -> 四层校验 + validation_result
```

planner 基线从 `base_commit` 到当前真实 Git 工作区重算 `base..HEAD`、暂存、未暂存、删除和未跟踪路径。八类 discovery planes 是入口、调用图、数据、状态、基础设施、异步、消费方契约和运行历史。

候选全集必须恰好等于以下四个集合的并集：

- `planner_candidate_ids`
- `business_coverage_candidate_ids`
- `code_impact_candidate_ids`
- `security_evidence_candidate_ids`

候选影响、必测节点、测试用例是三个不同集合。关键候选和关键前沿必须闭合；每个必测节点形成覆盖义务，再由最小充分用例集覆盖。

## Review 的三类职责

T0-T4 全部要求：

- `business_coverage_reviewer`：业务场景、边界、异常、权限和覆盖义务。
- `code_impact_reviewer`：真实 Git 变化、传播路径、依赖和候选影响。
- `security_evidence_reviewer`：安全影响、断言、DB/副作用和结果证据。

三条记录写入 `测试策略.json.review_state`；只有 `executor_allowed=true` 才能执行。实际工作流应在隔离上下文中分别产生三条记录，但本地 artifact 的 `agent_id/context_id` 只能证明字段不同，不能以密码学方式证明身份或独立性。

## 执行与扩圈

每个选中用例都要有独立请求事实。业务决策规则引用具体 `assertion_ids` 或 `db_check_ids`；断言仅允许 `status` 和类型敏感 `equals`，未知类型失败关闭。DB/副作用也按 JSON 类型敏感相等重算。

执行发现计划外依赖、副作用、接口差异或传播失败时，必须回到 planner/reviewer 扩圈。每个结构化 expansion event 都要求 `to_scope_version = from_scope_version + 1`，三份 JSON 一起升级，旧证据不得覆盖新增影响。

约束组合只用于有证据关联的风险交互组。`max_search_combinations` 是全部必需组的全局累计组合数上限；不能通过删除必测目标规避上限。

## 四层门禁

| 层 | 权威检查 |
| --- | --- |
| Contract | 三份 JSON、两份 Markdown、深层 Schema、证据引用、统一 `scope_version`。 |
| Semantic | Git 范围、八类发现、影响闭合、组合覆盖、断言、DB/副作用和统计重算。 |
| Review | 三类职责、争议闭合、最终结论与执行许可。 |
| Validation | 从全部阻断事实独立重算 `validation_result`。 |

`VALIDATION_PASS` 和 `VALIDATION_REJECT` 不是自由填写的结论。`scripts/validate_validation.py` 重算失败活动、断言、DB 检查、覆盖义务、交互目标、类别结果、圈层与运行时影响，并拒绝声明与事实不一致的结果。

Contract 要求两个 Markdown 视图都已存在，因此生命周期顺序固定：planner 必须在进入 reviewer 前生成 `测试方案.md`；reporter 必须在调用 `validate_all.py` 前从三份 JSON 生成或刷新 `测试报告.md`。这两个视图仍不提供机器事实权威性。

## 可证明范围

协议能证明声明的 Git 范围、依赖模型和证据范围内的闭合与一致性，不能证明未知影响绝对为零，也不能从本地文件密码学证明评审者身份或上下文独立性。质量基准只报告变异检出、误拒和关键逃逸的客观比例与数量。
