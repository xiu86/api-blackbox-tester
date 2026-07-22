# 质量门禁基准

`manifest.json` 使用仓库内的合成样本验证两类能力：有效测试活动不能被误拒，关键缺陷变异必须被门禁拦截。基准结果关注以下指标：

- `mutation_score`：非等价变异中被门禁检出的比例。
- `false_reject_rate`：合法样本被错误拒绝的比例。
- `critical_escape_rate`：关键非等价变异未被检出的比例，发布门禁必须为 `0`。

运行方式：

```bash
python3 scripts/run_quality_benchmark.py benchmarks/manifest.json
```

runner 只在临时副本中应用变异，不修改基准 fixture。公开基准仅证明内置合成样本和变异算子的门禁行为，不能据此宣称已经完成真实项目验证。
