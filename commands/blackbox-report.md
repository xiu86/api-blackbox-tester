---
description: 基于真实执行证据输出覆盖率、可信度与最终测试报告
---

使用 `api-blackbox-test-reporter` Skill 根据测试方案、评审结论和执行证据输出最终测试报告。

补充说明：$ARGUMENTS

给出最终结论前必须运行 `scripts/validate_all.py`，并保留兼容运行 `skills/api-blackbox-tester/scripts/validate_test_artifacts.py` 和 `skills/api-blackbox-tester/scripts/check_report_gate.py`。报告和终端都要输出用例汇总、测试成果汇报、业务场景覆盖、场景 x 边界/异常覆盖、证据包完整性、未通过根因、覆盖可信度、证据可信度、综合可信度和最终结论。

任一必测矩阵单元或必测场景覆盖单元未执行、核心证据包缺失、只有 HTTP 200 无业务断言时不得结论通过。非通过结论必须自动进入开发修复、最小验证、自动编译/重启最多 3 次、复验和报告再评估闭环。写入 `tests/【需求】_YYYYMMDD/测试报告.md`。
