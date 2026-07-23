"""Efficiency-metric semantic rules."""
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import load_json, unique_ids


EXTERNAL_NON_NEGATIVE_FIELDS = {
    "duration_ms",
    "input_tokens",
    "output_tokens",
    "model_calls",
    "mcp_calls",
    "retry_count",
    "manual_minutes",
}


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    policy = load_json(test_dir, "测试策略.json", errors)
    execution = load_json(test_dir, "执行证据.json", errors)
    if not policy or not execution:
        return errors
    metrics = execution.get("efficiency_metrics")
    if not isinstance(metrics, dict):
        errors.append("执行证据缺少 efficiency_metrics")
        return errors

    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    selected = {case_id: case for case_id, case in cases.items() if case.get("selected") is True}
    case_results = {
        str(item.get("case_id", "")): item
        for item in execution.get("case_results", [])
        if isinstance(item, dict) and str(item.get("case_id", ""))
    }
    executed = sum(
        1 for case_id in selected if case_results.get(case_id, {}).get("status") in {"passed", "failed"}
    )

    target_sets: dict[str, set[str]] = {}
    for case_id, case in selected.items():
        targets = {f"obligation:{value}" for value in case.get("obligation_ids", [])}
        targets.update(f"interaction:{value}" for value in case.get("interaction_ids", []))
        targets.update(f"decision_rule:{value}" for value in case.get("decision_rule_ids", []))
        target_sets[case_id] = targets
    valueless = 0
    for case_id, targets in target_sets.items():
        other_targets = set().union(
            *(other for other_id, other in target_sets.items() if other_id != case_id)
        ) if len(target_sets) > 1 else set()
        if not (targets - other_targets) and not str(selected[case_id].get("redundancy_reason", "")).strip():
            valueless += 1

    derived_counts = {
        "candidate_cases": len(cases),
        "selected_cases": len(selected),
        "executed_cases": executed,
        "valueless_selected_cases": valueless,
        "http_requests": sum(1 for item in execution.get("requests", []) if isinstance(item, dict) and item.get("protocol", "http") == "http"),
        "grpc_requests": sum(1 for item in execution.get("requests", []) if isinstance(item, dict) and item.get("protocol") == "grpc"),
        "db_operations": len(execution.get("db_checks", [])) if isinstance(execution.get("db_checks"), list) else 0,
        "expansion_count": len(execution.get("expansion_events", [])) if isinstance(execution.get("expansion_events"), list) else 0,
    }
    for field, expected in derived_counts.items():
        if metrics.get(field) != expected:
            errors.append(f"效能用例统计与机器事实不一致: {field} expected={expected} actual={metrics.get(field)}")

    baseline = metrics.get("baseline_cases")
    if not isinstance(baseline, int) or baseline < len(selected):
        errors.append("baseline_cases 必须是不小于选中用例数的整数")
    else:
        expected_reduction = round(1 - len(selected) / baseline, 4) if baseline else 0.0
        if metrics.get("test_reduction_rate") != expected_reduction:
            errors.append(
                f"测试缩减率与机器事实不一致: expected={expected_reduction} actual={metrics.get('test_reduction_rate')}"
            )

    for field in EXTERNAL_NON_NEGATIVE_FIELDS:
        value = metrics.get(field)
        if not isinstance(value, int) or value < 0:
            errors.append(f"效能指标必须是非负数: {field}")
    if execution.get("validation_result") == "VALIDATION_PASS" and valueless:
        errors.append("发布通过时不得存在无覆盖价值的选中用例")
    return errors


def main() -> int:
    errors = validate(Path(sys.argv[1]))
    if errors:
        print("FAIL")
        for error in errors:
            print(f"- {error}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
