---
name: api-blackbox-test-reviewer
description: 测试策略隔离评审门禁 Skill。在 planner 与 executor 之间，将重大结论拆成原子主张，由证据审计、证伪和独立裁判三个隔离 Agent 核验，并把争议状态和 executor 许可写回 测试策略.json.review_state。
---

# 测试策略隔离评审门禁

## 目标

最大化错误测试结论被发现的概率，同时降低角色共谋、证据污染、问题遗漏和虚假共识。评审对象是机器事实与原始材料，不是 Markdown 文案质量。

## 权威输入与输出

权威输入：

- `代码影响分析.json`
- `测试策略.json`
- 需求、代码、接口契约、配置和可复现结果等原始材料

权威输出：

- 更新后的 `测试策略.json.review_state`

`测试用例评审.md` 只能由 `review_state` 生成，属于人类阅读视图，不参与 Contract、Semantic、Review、Release 任一门禁决策。

## 原子主张

评审前必须把重大结论拆为：

```text
主张 -> 证据 -> 推理过程 -> 结论 -> 影响
```

事实主张、风险等级判断和发布决策必须分开审议。提出主张的一方承担初始举证责任；反驳方必须给出反证、反例或替代解释，也允许明确输出“该项成立”。

证据优先级固定为：

```text
可复现运行结果
> 当前代码和配置
> 可复算统计
> 明确的风险或成本模型
> 工程经验推断
> 主观观点
```

## 三名隔离 Agent

必须创建三个不同 `agent_id`、三个不同 `context_id` 的 Agent：

1. `evidence_auditor`：独立检查原始材料，核验事实可复现性、引用有效性和统计可复算性。
2. `claim_falsifier`：在看到其他角色结论前形成先验判断，逐主张寻找反例、真实触发路径、替代解释和可推翻证据。
3. `independent_judge`：在双方完成交叉质询后，亲自重新检查决定性证据，分别判断事实、推理、风险等级和最终决策。

测试策略作者不能兼任证伪者或裁判。同一上下文中的角色扮演不满足隔离要求。

## 执行顺序

1. 固定 `scope_version`、原始材料清单和原子主张清单。
2. 证据审计 Agent 与证伪 Agent 隔离形成第一轮结论。
3. 双方仅围绕稳定争议 ID 交换质询和补证请求。
4. 将每个争议更新为 `open`、`responded`、`needs_evidence`、`partially_resolved`、`supports_report`、`overturns_report` 或 `unresolved`。
5. 独立裁判复核决定性证据，输出 `pass`、`reject` 或 `needs_evidence`。
6. 把角色身份、上下文、结论、证据引用、争议状态、最终结论和 `executor_allowed` 原子写回 `测试策略.json.review_state`。
7. 运行 `python3 scripts/validate_review.py <测试目录>`；Review 层失败时不得进入 executor，通过后立即进入 executor。完整 `validate_all.py` 只在执行证据生成后运行。

## 收敛协议

评审必须采用“一次发现、冻结问题集、一次批量修复、增量复核”的单调收敛流程：

1. 三名隔离 Agent 完成首次发现后，合并并去重争议，设置 `discovery_closed=true`，把稳定争议 ID、当时的必测覆盖义务和由其机械派生的落地目标分别写入 `frozen_dispute_ids`、`frozen_obligation_ids`、`frozen_target_ids`。冻结后禁止通过修改 `coverage_mode` 或 `impact_ids` 偷换覆盖粒度，也禁止重新执行全量风险发现或仅换一种表述新增争议。
2. planner 必须一次性修复全部冻结争议；`closure_round` 最多从 `0` 增加到 `1`。复核只能检查冻结争议及其直接影响的主张、覆盖义务和用例，不得重审未变化部分。
3. 冻结后只有 `critical_escape` 可以新增争议。每个 critical escape 必须同时引用新的必测覆盖义务和从 Change Atom 到影响节点的传播证据，并证明现有选中用例不能覆盖；否则归并到已有争议、转为 executor 证据要求或记录为非阻塞建议。
4. `automatic_replan_count` 最大为 `1`。增量复核后必须形成 `pass`、`reject` 或 `insufficient_evidence` 终态，不得再次自动返回 planner。未闭合问题必须拒绝执行，不能通过循环降低门禁。
5. HTTP 响应、DB 副作用和其他只有执行后才能取得的事实，应登记为 executor 证据要求；只要请求、断言和证据采集计划可执行，不得因执行前尚无运行结果阻塞方案评审。
6. Review 层通过后立即进入 executor。reviewer 只运行 `python3 scripts/validate_review.py <测试目录>`；完整 `validate_all.py` 由 reporter 在执行证据生成后运行，不能把当前阶段预期缺少 `执行证据.json` 解释为评审失败。

收敛限制不改变覆盖标准。发现真实 critical escape 时仍必须补充义务并重新评审；达到自动修订上限但仍未闭合时明确拒绝，而不是遗漏风险或无限循环。

## review_state 契约

```json
{
  "reviewers": [
    {
      "role": "evidence_auditor",
      "agent_id": "AUDITOR-001",
      "context_id": "CTX-AUDITOR-001",
      "decision": "pass",
      "evidence_refs": ["claim://CLM-001/evidence-audit"]
    },
    {
      "role": "claim_falsifier",
      "agent_id": "FALSIFIER-001",
      "context_id": "CTX-FALSIFIER-001",
      "decision": "pass",
      "evidence_refs": ["claim://CLM-001/falsification"]
    },
    {
      "role": "independent_judge",
      "agent_id": "JUDGE-001",
      "context_id": "CTX-JUDGE-001",
      "decision": "pass",
      "evidence_refs": ["claim://CLM-001/judgment"]
    }
  ],
  "disputes": [
    {
      "id": "DSP-001",
      "claim_id": "CLM-001",
      "status": "supports_report",
      "evidence_refs": ["claim://CLM-001/decisive-evidence"],
      "resolution": "决定性证据已独立复核"
    }
  ],
  "convergence": {
    "discovery_closed": true,
    "frozen_dispute_ids": ["DSP-001"],
    "frozen_obligation_ids": ["OBL-CONTRACT-001"],
    "frozen_target_ids": ["obligation:OBL-CONTRACT-001"],
    "closure_round": 1,
    "automatic_replan_count": 1,
    "critical_escapes": []
  },
  "final_verdict": "pass",
  "executor_allowed": true
}
```

## 硬门禁

以下任一条件成立时不得进入 executor：

- 缺少任一隔离角色，或 `agent_id` / `context_id` 重复。
- 任一角色为 `reject` 或 `needs_evidence`，最终却声明 `pass`。
- 任一争议未达到终态，或终态不是 `supports_report`，最终却声明 `pass`。
- 独立裁判结论与 `final_verdict` 不一致。
- `executor_allowed` 与 `final_verdict` 冲突。
- `scope_version` 在评审期间变化但未重新启动隔离评审。
- 首次发现后未冻结争议集合，或冻结后新增争议但没有合格的 critical escape 记录。
- `closure_round` 或 `automatic_replan_count` 超过一次，仍继续自动返回 planner。

## Markdown 视图

评审结束后可以按 [review-template.md](references/review-template.md) 生成 `测试用例评审.md`。修改或删除该 Markdown 不得改变门禁结果；需要改变结论时必须修改权威事实并重新评审。
