# 质量门禁基准

`manifest.json` 使用仓库内的合成样本验证两类能力：有效测试活动不能被误拒，关键缺陷变异必须被门禁拦截。基准结果关注以下指标：

- `mutation_score`：非等价变异中被门禁检出的比例。
- `false_reject_rate`：合法样本被错误拒绝的比例。
- `critical_escape_rate`：关键非等价变异未被检出的比例，阈值要求为 `0`。

结果同时报告有效样本、误拒、非等价变异、检出、存活、关键变异和关键逃逸的客观数量；不计算主观质量分数。

运行方式：

```bash
python3 scripts/run_quality_benchmark.py benchmarks/manifest.json
```

每个 mutation 必须声明一个 `expected_gate`。runner 只有在该目标层实际出现在 `failed_gates` 时才计为 killed；仅被其他层拒绝仍计为 survived，防止错误门禁抢先失败掩盖目标能力缺失。

每个 mutation 的 `base_fixture` 必须对应 `valid_samples` 中的 fixture。应用任何变异前，runner 会按唯一 base 在隔离临时 Git 仓库中先跑一次全部门禁；base 未全部通过时直接判为无效基线，不允许把 base 自带失败计为 mutation 检出。

runner 为每个样本创建隔离临时 Git 仓库：提交基础状态，把 artifact 目录加入 `.gitignore`，再对 `api/user.go` 制造本地变化，并把真实 base/head/path fingerprint 写入复制后的 fixture。变异只发生在临时仓库，不修改基准 fixture、不访问外部系统。公开基准仅证明内置合成样本和变异算子的门禁行为，不能据此宣称已经完成真实项目验证。
