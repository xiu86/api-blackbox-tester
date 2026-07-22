#!/usr/bin/env python3
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from lib.machine_artifacts import load_json, unique_ids
from lib.markdown_artifacts import meaningful_rows, read_text, table_after


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    policy = load_json(test_dir, "测试策略.json", errors)
    if not policy:
        return errors
    obligations = unique_ids(policy.get("coverage_obligations"), "coverage_obligations", errors)
    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    required = {item_id for item_id, item in obligations.items() if item.get("required") is True}
    selected = {case_id: case for case_id, case in cases.items() if case.get("selected") is True}

    plan = read_text(test_dir / "测试方案.md")
    review = read_text(test_dir / "测试用例评审.md")
    planned_case_ids = {row.get("ID", "").strip() for row in meaningful_rows(table_after(plan, "测试用例"))}
    for case_id in sorted(set(selected) - planned_case_ids):
        errors.append(f"选中用例未进入 Markdown 测试计划: {case_id}")

    selected_coverage: dict[str, set[str]] = {}
    for case_id, case in selected.items():
        obligation_ids = {str(value) for value in case.get("obligation_ids", [])}
        unknown = obligation_ids - set(obligations)
        for obligation_id in sorted(unknown):
            errors.append(f"用例引用未知覆盖义务: {case_id} {obligation_id}")
        required_targets = {f"obligation:{value}" for value in obligation_ids & required}
        required_targets.update(f"interaction:{value}" for value in case.get("interaction_ids", []))
        required_targets.update(f"decision_rule:{value}" for value in case.get("decision_rule_ids", []))
        selected_coverage[case_id] = required_targets

    covered = {
        value.removeprefix("obligation:")
        for targets in selected_coverage.values()
        for value in targets
        if value.startswith("obligation:")
    }
    for obligation_id in sorted(required - covered):
        errors.append(f"必测覆盖义务未被选中用例覆盖: {obligation_id}")

    for case_id, obligation_ids in selected_coverage.items():
        others = set().union(*(value for other_id, value in selected_coverage.items() if other_id != case_id)) if len(selected_coverage) > 1 else set()
        if not (obligation_ids - others) and not str(selected[case_id].get("redundancy_reason", "")).strip():
            errors.append(f"选中用例没有独有覆盖且缺少冗余理由: {case_id}")

    fingerprints = Counter(str(case.get("fingerprint", "")).strip() for case in selected.values())
    for case_id, case in selected.items():
        fingerprint = str(case.get("fingerprint", "")).strip()
        if fingerprint and fingerprints[fingerprint] > 1 and not str(case.get("redundancy_reason", "")).strip():
            errors.append(f"重复 fingerprint 缺少冗余理由: {case_id} {fingerprint}")

    excluded_case_ids: set[str] = set()
    for excluded in policy.get("excluded_cases", []) if isinstance(policy.get("excluded_cases"), list) else []:
        if not isinstance(excluded, dict) or not str(excluded.get("reason", "")).strip():
            errors.append("排除用例缺少原因")
            continue
        case_id = str(excluded.get("case_id", "")).strip()
        if not case_id:
            errors.append("排除用例缺少 case_id")
        elif case_id not in cases:
            errors.append(f"排除记录引用未知候选用例: {case_id}")
        elif case_id in excluded_case_ids:
            errors.append(f"候选用例存在重复排除记录: {case_id}")
        else:
            excluded_case_ids.add(case_id)
    for case_id, case in cases.items():
        is_selected = case.get("selected") is True
        if not is_selected and case_id not in excluded_case_ids:
            errors.append(f"未选候选用例缺少排除记录: {case_id}")
        if is_selected and case_id in excluded_case_ids:
            errors.append(f"已选用例不得同时出现在排除记录: {case_id}")

    risk_rows = meaningful_rows(table_after(plan, "风险驱动用例生成矩阵"))
    applicable_types = [row.get("风险类型", "") for row in risk_rows if row.get("是否适用", "").strip() in {"是", "适用"}]
    planned_normal = sum(1 for value in applicable_types if "正常" in value)
    planned_security = sum(1 for value in applicable_types if "安全" in value or "权限" in value)
    planned_abnormal = sum(1 for value in applicable_types if "异常" in value or "边界" in value)
    for row in meaningful_rows(table_after(review, "Anti-Happy-Path Gate")):
        try:
            declared_normal = int(row.get("正常用例数", "0"))
            declared_abnormal = int(row.get("异常用例数", "0"))
            declared_security = int(row.get("安全用例数", "0"))
        except ValueError:
            errors.append("Anti-Happy-Path Gate 用例数量必须是整数")
            continue
        if declared_normal > planned_normal or declared_abnormal > planned_abnormal or declared_security > planned_security:
            errors.append(
                "Anti-Happy-Path Gate 声明的正常/异常/安全用例缺少真实计划支撑"
            )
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
