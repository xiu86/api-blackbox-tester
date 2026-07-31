# 测试 Artifact 契约

## 唯一事实源

同一测试目录只有三份门禁事实源：

- `代码影响分析.json`：`analysis_baseline`、八类发现平面、`impact_candidates`、Change Atom、影响节点、传播边、`frontier_closure`、`reconciliation`、R0-R4 和未解决影响。
- `测试策略.json`（Schema 3）：T0-T4、硬触发器、带 `coverage_mode` 的覆盖义务、派生落地目标、绑定 `target_id` 的决策规则、带 `impact_ids` 的候选用例、`coverage_proof`、停止条件和 `review_state.frozen_target_ids`。
- `执行证据.json`：用例结果、独立请求证据、活动 `exit_code/status`、断言、DB 校验、`category_results`、`interaction_results`、`efficiency_metrics`、测试活动状态和发布决定。

三份 JSON 必须使用相同 `scope_version`。`测试方案.md`、`测试用例评审.md`、`执行记录.md`、`测试报告.md` 只能由机器事实生成；Markdown 不参与 Contract、Semantic、Review、Release 门禁决策。

## 四层门禁

1. Contract：检查三份 JSON 存在且可解析，递归执行深层 JSON Schema，并核对 `scope_version`。
2. Semantic：复算影响图、圈层、用例选择、组合覆盖、类别覆盖、证据独立性、活动状态、执行统计与 `efficiency_metrics`。
3. Review：核对证据审计、证伪、独立裁判三个隔离 Agent，稳定争议 ID、状态闭合、裁判结论和 `executor_allowed`。
4. Release：只在测试活动、执行活动、必测目标、圈层、停止条件和可信度全部满足时允许发布通过。

## 防漏测与防过测

- 变更基线完整映射 Change Atom；八类发现平面完成或有证据地不适用。
- 候选影响全部处置，关键搜索前沿闭合，`reconciliation.unmerged_candidate_ids` 为空。
- `required_test_ring = max(confirmed_max_ring, mandatory_search_ring)`，并与策略圈层一致。
- 每个必测影响节点映射覆盖义务；`any_impact` 每个义务派生一个目标，`each_impact` 每个关联 impact 派生一个目标。
- 每个选中用例必须有独有落地目标；rule/interaction ID、fingerprint 和冗余理由不得创造价值。未选用例必须有排除原因。
- required decision rule 必须一对一绑定已有落地目标，承载 rule 的用例必须同时覆盖该目标。
- 禁止接口级全局 pairwise；只在有风险依据的约束驱动风险交互组内使用组合策略。
- 必测有效交互覆盖率和必测决策规则覆盖率均为 100%，`coverage_proof` 可复算。
- 正常、边界、异常、权限四类必须同时存在于策略和执行事实中，不能同步删除后自证完整。

## 证据与执行

- 每个已执行用例必须有真实请求和活动事实。
- 不同接口必须使用独立请求证据引用；一个证据引用不能替代多个接口的执行。
- 本地执行事实的证据引用是规范逻辑 ID：`request://<case_id>/...`、`assertion://<assertion_id>`、`db-check://<db_check_id>`、`activity://<activity_id>`。门禁校验 scheme 与实体 ID 的绑定关系，不把字符串本身宣称为外部防伪证明。
- 活动 `exit_code != 0` 时不得自报 `passed`。
- 写接口必须有通过的 DB 或副作用校验。
- 通过的每个落地目标、覆盖义务、交互目标和类别结果必须由选中且通过的用例支撑。
- 运行时新影响必须扩圈并递增 `scope_version`。

## 隔离评审

`测试策略.json.review_state` 必须保存：

- 三个不同 `agent_id`、不同 `context_id` 的 `evidence_auditor`、`claim_falsifier`、`independent_judge`。
- 稳定争议 ID、原子主张 ID、证据引用、状态和解决结论。
- `final_verdict` 与 `executor_allowed`。

任一角色阻塞、争议未证据闭合、裁判与最终结论冲突，或 `executor_allowed` 与最终结论冲突时，不得进入 executor。

## 发布

发布通过必须同时满足：

- `test_campaign_status = completed_pass`。
- 所有活动 `exit_code = 0` 且 `status = passed`。
- 选中用例、必测义务、必测交互目标和四类覆盖全部通过。
- 执行圈层达到策略要求，无未解决影响和运行时新影响。
- 停止条件全部为真，综合可信度不低于 85。

独立质量基准以 `mutation_score`、`false_reject_rate`、`critical_escape_rate` 度量内置变异的检出、误杀和关键逃逸；它不能替代真实项目验证。
