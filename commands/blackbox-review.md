---
description: 三名隔离 Agent 审议风险分层测试策略
---

使用 `api-blackbox-test-reviewer` Skill 评审：$ARGUMENTS

以 `代码影响分析.json` 和 `测试策略.json` 为权威输入，把重大结论拆成原子主张；创建证据审计、证伪、独立裁判三个隔离 Agent，使用稳定争议 ID 完成交叉质询和决定性证据复核，并把角色身份、隔离上下文、争议状态、最终结论和 `executor_allowed` 写入 `测试策略.json.review_state`。运行四层门禁；Review 层失败不得进入 executor。Markdown 仅生成视图，不参与门禁决策。
