# 发布流程

当前仓库没有构建流水线。一次发布代表插件元数据、Skill 文件和文档的一个版本化更新。

## 版本规则

使用语义化版本：

- `MAJOR`：不兼容的 Skill 行为变化，或公开 Skill 名称变更。
- `MINOR`：新增能力、输出章节或兼容性的流程变化。
- `PATCH`：文字修正、问题修复、元数据修正或文档更新。

当前版本同时记录在 `.codex-plugin/plugin.json` 和 `.claude-plugin/plugin.json`，两个清单必须保持一致。

## v0.10 约束组合与质量发布门禁

发布包必须同时包含 Change Atom 影响分析、R0-R4 圈层、T0-T4 策略、覆盖义务和最小充分选择规则。`代码影响分析.json`、`测试策略.json`、`执行证据.json` 通过 `scope_version` 绑定；测试活动状态与发布决定必须独立，失败或阻塞活动只能 `RELEASE_REJECT`。

风险圈层必须提供有界完整性证明：`analysis_baseline` 完整映射变更，八类 `discovery_planes` 完成或有证据地不适用，`impact_candidates` 全部处置，`frontier_closure` 无关键未解决前沿，`reconciliation.unmerged_candidate_ids` 为空，且 `required_test_ring = max(confirmed_max_ring, mandatory_search_ring)` 可独立复算。任一条件失败都不得用总分、覆盖率或有条件通过绕过。

组合覆盖必须使用约束驱动的风险交互组，禁止接口级全局 pairwise。发布通过时必测有效交互覆盖率和必测决策规则覆盖率都为 100%，排除项均有约束、理由与证据；`interaction_results` 必须由选中且通过的用例支撑，`efficiency_metrics` 必须与执行事实一致且无价值选中用例为 0。

策略 Schema 3 必须由 `coverage_mode + impact_ids` 确定性派生落地目标。最小充分选择、效能复算、review 的 `frozen_target_ids` 和执行/发布证据必须使用同一目标集合；required decision rule 一对一绑定已有目标，rule/interaction ID、fingerprint 和自由文本理由不得扩张用例集。

质量基准必须满足 manifest 阈值：`mutation_score` 不低于下限、`false_reject_rate` 不高于上限、`critical_escape_rate` 为 0。公开基准只证明内置合成样本和变异算子的门禁行为，不能据此宣称已经完成真实项目验证。

三份 JSON 是唯一门禁事实源；Markdown 仅生成视图。发布检查固定执行 Contract、Semantic、Review、Release 四层，并覆盖深层 Schema、统一 `scope_version`、隔离评审、活动失败和最终放行一致性。

## 发布检查清单

1. 更新 `.codex-plugin/plugin.json` 和 `.claude-plugin/plugin.json` 中的版本号，并确认两者一致。
2. 更新 `CHANGELOG.md`。
3. 检查所有变更过的 `SKILL.md` front matter 是否准确。
4. 检查所有变更过的 `agents/openai.yaml` 中的提示词和依赖声明是否一致。
5. 验证四阶段交付物仍然可以衔接：
   - planner 写入 `代码影响分析.json` 和 `测试策略.json`，包含 Change Atom、八类发现平面、候选影响、搜索前沿闭合、R0-R4、T0-T4、三个范围值、硬触发器、覆盖义务和最小充分用例集。
   - reviewer 使用证据审计、证伪、独立裁判三个隔离 Agent，把稳定争议状态、最终结论和 `executor_allowed` 写入 `测试策略.json.review_state`。
   - executor 写入 `执行证据.json`，记录当前 `scope_version` 的请求、活动退出码、断言、DB/副作用、类别结果、义务结果、`interaction_results`、`efficiency_metrics` 和自适应扩圈。
   - reporter 从同一范围的三份 JSON 生成有界完整性、测试活动状态和发布决定视图。
   - reporter 通过结论前执行自动门禁脚本，并输出覆盖可信度、证据可信度和综合可信度。
   - reporter 非通过结论输出根因分析、解决建议、责任阶段、复验范围和发布拒绝原因，开发修复由对应开发流程处理。
6. 验证三个权威 JSON 已写入同一目录；四个 Markdown 视图可按需生成，但不参与门禁。
7. 确认 README 和 docs 已描述新的行为。
8. 分别验证 Codex 和 Claude Code 插件清单，再按目标平台的插件分发方式打包或发布。
9. 运行 `python3 scripts/validate_docs_sync.py`，确认双平台版本、README 徽章、Claude commands、MCP HTTP 配置和风险分层术语一致。
10. 运行 `python3 scripts/run_quality_benchmark.py benchmarks/manifest.json`，确认变异得分、误杀率和关键逃逸率达标。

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

如果任一阶段只在对话或 Markdown 中输出结果、没有写入对应权威 JSON，也不应发布。
