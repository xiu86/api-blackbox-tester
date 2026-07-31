"""Candidate-case selection semantic rules."""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from lib.machine_artifacts import load_json, unique_ids
from lib.semantic_rules.grounded_targets import (
    case_grounded_target_ids,
    derive_required_targets,
)


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    policy = load_json(test_dir, "测试策略.json", errors)
    if not policy:
        return errors
    obligations = unique_ids(policy.get("coverage_obligations"), "coverage_obligations", errors)
    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    required_targets = derive_required_targets(policy, errors)
    selected = {case_id: case for case_id, case in cases.items() if case.get("selected") is True}

    selected_coverage: dict[str, set[str]] = {}
    for case_id, case in selected.items():
        obligation_ids = {str(value) for value in case.get("obligation_ids", [])}
        unknown = obligation_ids - set(obligations)
        for obligation_id in sorted(unknown):
            errors.append(f"用例引用未知覆盖义务: {case_id} {obligation_id}")
        selected_coverage[case_id] = case_grounded_target_ids(
            case, required_targets, errors
        )

    covered = set().union(*selected_coverage.values()) if selected_coverage else set()
    for target_id in sorted(set(required_targets) - covered):
        errors.append(f"必测落地目标未被选中用例覆盖: {target_id}")

    for case_id, target_ids in selected_coverage.items():
        others = set().union(*(value for other_id, value in selected_coverage.items() if other_id != case_id)) if len(selected_coverage) > 1 else set()
        if not (target_ids - others):
            errors.append(f"选中用例没有独有落地目标: {case_id}")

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
