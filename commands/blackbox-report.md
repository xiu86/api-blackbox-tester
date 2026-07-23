---
description: 从三份机器事实生成测试报告和非权威校验结果
---

使用 `api-blackbox-test-reporter` Skill 报告：$ARGUMENTS

先从 `代码影响分析.json`、`测试策略.json`、`执行证据.json` 生成或刷新必需的 `测试报告.md`，再运行 `scripts/validate_all.py` 的 Contract、Semantic、Review、Validation 四层校验，重算影响闭合、覆盖、断言、DB/副作用、统计、客观质量指标和 `validation_result`。`VALIDATION_PASS/VALIDATION_REJECT` 只表示测试事实校验，不是发布审批。
