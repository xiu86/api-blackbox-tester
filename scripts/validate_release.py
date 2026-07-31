#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import load_json, ring_value, unique_ids
from lib.semantic_rules.grounded_targets import (
    case_grounded_target_ids,
    derive_required_targets,
)


def validate(test_dir: Path) -> list[str]:
    load_errors: list[str] = []
    impact = load_json(test_dir, "代码影响分析.json", load_errors)
    policy = load_json(test_dir, "测试策略.json", load_errors)
    execution = load_json(test_dir, "执行证据.json", load_errors)
    errors = [f"[RELEASE-SOURCE] {error}" for error in load_errors]
    if not impact or not policy or not execution:
        return errors

    release = execution.get("release_decision")
    campaign = execution.get("test_campaign_status")
    if release not in {"pass", "reject"}:
        errors.append(f"[RELEASE-DECISION] 发布决定非法: {release}")
        return errors
    if release != "pass":
        return errors

    if campaign != "completed_pass":
        errors.append(
            f"[RELEASE-CAMPAIGN] 测试活动非通过时发布决定必须拒绝: {campaign}"
        )

    review_state = policy.get("review_state", {})
    if review_state.get("final_verdict") != "pass" or review_state.get(
        "executor_allowed"
    ) is not True:
        errors.append("[RELEASE-REVIEW] 评审未通过或未许可 executor 时不得发布 PASS")

    for activity in execution.get("activities", []):
        if not isinstance(activity, dict):
            continue
        if activity.get("status") != "passed" or activity.get("exit_code") != 0:
            errors.append(
                "[RELEASE-ACTIVITY-FAILURE] 存在失败活动时不得发布 PASS: "
                f"{activity.get('id')} status={activity.get('status')} "
                f"exit_code={activity.get('exit_code')}"
            )

    assertions = [
        item for item in execution.get("assertions", []) if isinstance(item, dict)
    ]
    if not assertions:
        errors.append("[RELEASE-ASSERTION] 缺少断言时不得发布 PASS")
    for assertion in assertions:
        if assertion.get("passed") is not True:
            errors.append(
                "[RELEASE-ASSERTION] 存在失败断言时不得发布 PASS: "
                f"{assertion.get('id')}"
            )

    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    selected = {
        case_id for case_id, case in cases.items() if case.get("selected") is True
    }
    case_results = {
        str(item.get("case_id", "")): item
        for item in execution.get("case_results", [])
        if isinstance(item, dict) and str(item.get("case_id", ""))
    }
    for case_id in sorted(selected):
        if case_results.get(case_id, {}).get("status") != "passed":
            errors.append(
                f"[RELEASE-CASE] 选中用例未通过时不得发布 PASS: {case_id}"
            )

    obligation_results = {
        str(item.get("obligation_id", "")): item
        for item in execution.get("obligation_results", [])
        if isinstance(item, dict)
    }
    for obligation in policy.get("coverage_obligations", []):
        if not isinstance(obligation, dict) or obligation.get("required") is not True:
            continue
        obligation_id = str(obligation.get("id", ""))
        if obligation_results.get(obligation_id, {}).get("status") != "passed":
            errors.append(
                f"[RELEASE-OBLIGATION] 必测覆盖义务未通过: {obligation_id}"
            )

    grounded_targets = derive_required_targets(policy, errors)
    for target_id, target in grounded_targets.items():
        result = obligation_results.get(target["obligation_id"], {})
        supporting = [
            str(case_id)
            for case_id in result.get("case_ids", [])
            if str(case_id) in selected
            and case_results.get(str(case_id), {}).get("status") == "passed"
            and target_id
            in case_grounded_target_ids(
                cases[str(case_id)], grounded_targets, errors
            )
        ]
        if result.get("status") != "passed" or not supporting:
            errors.append(f"[RELEASE-TARGET] 必测落地目标未通过: {target_id}")

    interaction_results = {
        str(item.get("target_id", "")): item
        for item in execution.get("interaction_results", [])
        if isinstance(item, dict)
    }
    combination = policy.get("combination_model", {})
    required_targets = {
        str(item.get("id", ""))
        for field in ("required_interactions", "decision_rules")
        for item in combination.get(field, [])
        if isinstance(item, dict) and item.get("required") is True
    }
    for target_id in sorted(required_targets):
        if interaction_results.get(target_id, {}).get("status") != "passed":
            errors.append(f"[RELEASE-INTERACTION] 必测交互目标未通过: {target_id}")

    for result in execution.get("category_results", []):
        if isinstance(result, dict) and result.get("status") != "passed":
            errors.append(
                f"[RELEASE-CATEGORY] 必测类别未通过: {result.get('category')}"
            )

    if ring_value(
        execution.get("executed_max_ring"), "执行证据", errors
    ) < ring_value(policy.get("max_ring"), "测试策略", errors):
        errors.append("[RELEASE-RING] 执行圈层未达到测试策略要求")
    blast = impact.get("blast_radius", {})
    if blast.get("unresolved_impacts"):
        errors.append("[RELEASE-IMPACT] 存在未解决影响时不得发布 PASS")
    if execution.get("new_runtime_impacts"):
        errors.append("[RELEASE-IMPACT] 存在计划外运行时影响时不得发布 PASS")

    stop_conditions = policy.get("stop_conditions", {})
    for condition in (
        "mandatory_obligations_complete",
        "required_ring_reached",
        "no_unresolved_critical_impacts",
        "no_unhandled_runtime_impacts",
        "evidence_integrity",
    ):
        if stop_conditions.get(condition) is not True:
            errors.append(f"[RELEASE-STOP] 停止条件未满足: {condition}")

    reliability = execution.get("reliability", {})
    if not isinstance(reliability.get("overall"), int) or reliability.get("overall", 0) < 85:
        errors.append(
            f"[RELEASE-RELIABILITY] 发布 PASS 的综合可信度低于 85: {reliability.get('overall')}"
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
