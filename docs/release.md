# 发布流程

当前仓库没有构建流水线。一次发布代表插件元数据、Skill 文件和文档的一个版本化更新。

## 版本规则

使用语义化版本：

- `MAJOR`：不兼容的 Skill 行为变化，或公开 Skill 名称变更。
- `MINOR`：新增能力、输出章节或兼容性的流程变化。
- `PATCH`：文字修正、问题修复、元数据修正或文档更新。

当前版本同时记录在 `.codex-plugin/plugin.json` 和 `.claude-plugin/plugin.json`，两个清单必须保持一致。

## 发布检查清单

1. 更新 `.codex-plugin/plugin.json` 和 `.claude-plugin/plugin.json` 中的版本号，并确认两者一致。
2. 更新 `CHANGELOG.md`。
3. 检查所有变更过的 `SKILL.md` front matter 是否准确。
4. 检查所有变更过的 `agents/openai.yaml` 中的提示词和依赖声明是否一致。
5. 验证四阶段交付物仍然可以衔接：
   - planner 输出包含结构化路由影响分析、变更代码影响接口清单、风险驱动用例生成矩阵、断言计划、证据采集计划、业务场景 ID、场景覆盖单元 ID、用例 ID 和链路 ID。
   - reviewer 沿用业务场景 ID、场景覆盖单元 ID、用例 ID 和链路 ID，并由资深测试工程师、资深产品经理、资深软件工程师、安全工程师、测试证据审计员输出多角色评审结论、退回项和执行关注项。
   - executor 在 reviewer 通过或有条件通过后输出请求证据、断言执行记录、证据包、场景覆盖执行状态和数据库证据。
   - reporter 输出能引用 planner 范围、业务场景、reviewer 结论和 executor 证据。
   - reporter 通过结论前执行自动门禁脚本，并输出覆盖可信度、证据可信度和综合可信度。
   - reporter 非通过结论能进入非通过闭环，并输出根因分析、解决建议、责任阶段和复验范围。
6. 验证四个阶段都明确写入对应文件：
   - `tests/【需求】_YYYYMMDD/测试方案.md`
   - `tests/【需求】_YYYYMMDD/测试用例评审.md`
   - `tests/【需求】_YYYYMMDD/执行记录.md`
   - `tests/【需求】_YYYYMMDD/测试报告.md`
7. 确认 README 和 docs 已描述新的行为。
8. 分别验证 Codex 和 Claude Code 插件清单，再按目标平台的插件分发方式打包或发布。

## 手工验证场景

使用一个小型接口变更依次运行：

```text
使用 $api-blackbox-test-planner 输出测试方案。
使用 $api-blackbox-test-reviewer 评审测试方案。
使用 $api-blackbox-test-executor 在评审通过后按测试方案执行真实请求。
使用 $api-blackbox-test-reporter 根据方案、评审结论和证据输出报告。
```

如果 reviewer 无法将评审意见关联回 planner 的用例 ID 或链路 ID，或 reporter 无法将 executor 证据关联回 planner 的用例 ID 或链路 ID，则不应发布。

如果 reporter 对失败、部分通过、阻塞或剩余风险没有输出根因分析、解决建议和复验范围，则不应发布。

如果任一阶段只在对话中输出结果、没有写入对应 Markdown 文件，也不应发布。
