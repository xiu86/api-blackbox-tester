#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import json_equal, load_json, ring_value, unique_ids


def validate(test_dir: Path) -> list[str]:
    load_errors: list[str] = []
    impact = load_json(test_dir, "代码影响分析.json", load_errors)
    policy = load_json(test_dir, "测试策略.json", load_errors)
    execution = load_json(test_dir, "执行证据.json", load_errors)
    errors = [f"[VALIDATION-SOURCE] {error}" for error in load_errors]
    if not impact or not policy or not execution:
        return errors

    declared_result = execution.get("validation_result")
    campaign = execution.get("test_campaign_status")
    if declared_result not in {"VALIDATION_PASS", "VALIDATION_REJECT"}:
        errors.append(f"[VALIDATION-RESULT] 校验结果非法: {declared_result}")
        return errors

    blockers: list[str] = []
    has_blocked_fact = False

    review_state = policy.get("review_state", {})
    if review_state.get("final_verdict") != "pass" or review_state.get(
        "executor_allowed"
    ) is not True:
        blockers.append("[VALIDATION-REVIEW] 评审未通过或未许可 executor")

    for activity in execution.get("activities", []):
        if not isinstance(activity, dict):
            continue
        if activity.get("status") in {"blocked", "skipped"}:
            has_blocked_fact = True
        if activity.get("status") != "passed" or activity.get("exit_code") != 0:
            blockers.append(
                "[VALIDATION-ACTIVITY-FAILURE] 存在失败活动: "
                f"{activity.get('id')} status={activity.get('status')} "
                f"exit_code={activity.get('exit_code')}"
            )

    assertions = [
        item for item in execution.get("assertions", []) if isinstance(item, dict)
    ]
    if not assertions:
        blockers.append("[VALIDATION-ASSERTION] 缺少断言")
    for assertion in assertions:
        if assertion.get("passed") is not True:
            blockers.append(
                "[VALIDATION-ASSERTION] 存在失败断言: "
                f"{assertion.get('id')}"
            )

    for check in execution.get("db_checks", []):
        if not isinstance(check, dict):
            continue
        derived_passed = json_equal(check.get("expected"), check.get("actual"))
        if not derived_passed:
            blockers.append(
                "[VALIDATION-DB-CHECK] 存在失败 DB/副作用检查: "
                f"{check.get('id')}"
            )
        if (check.get("passed") is True) is not derived_passed:
            blockers.append(
                "[VALIDATION-DB-CHECK-CONFLICT] DB/副作用检查结论与独立重算不一致: "
                f"{check.get('id')}"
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
        status = case_results.get(case_id, {}).get("status")
        if status in {"blocked", "skipped", "not_executed"}:
            has_blocked_fact = True
        if status != "passed":
            blockers.append(
                f"[VALIDATION-CASE] 选中用例未通过: {case_id}"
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
        status = obligation_results.get(obligation_id, {}).get("status")
        if status in {"blocked", "skipped", "not_executed"}:
            has_blocked_fact = True
        if status != "passed":
            blockers.append(
                f"[VALIDATION-OBLIGATION] 必测覆盖义务未通过: {obligation_id}"
            )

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
        status = interaction_results.get(target_id, {}).get("status")
        if status in {"blocked", "skipped", "not_executed"}:
            has_blocked_fact = True
        if status != "passed":
            blockers.append(f"[VALIDATION-INTERACTION] 必测交互目标未通过: {target_id}")

    for result in execution.get("category_results", []):
        if not isinstance(result, dict):
            continue
        if result.get("status") in {"blocked", "skipped", "not_executed"}:
            has_blocked_fact = True
        if result.get("status") != "passed":
            blockers.append(
                f"[VALIDATION-CATEGORY] 必测类别未通过: {result.get('category')}"
            )

    if ring_value(
        execution.get("executed_max_ring"), "执行证据", errors
    ) < ring_value(policy.get("max_ring"), "测试策略", errors):
        blockers.append("[VALIDATION-RING] 执行圈层未达到测试策略要求")
    blast = impact.get("blast_radius", {})
    if blast.get("unresolved_impacts"):
        blockers.append("[VALIDATION-IMPACT] 存在未解决影响")
    runtime_impacts = {
        str(value) for value in execution.get("new_runtime_impacts", []) if str(value)
    }
    handled_runtime_impacts = {
        str(value)
        for event in execution.get("expansion_events", [])
        if isinstance(event, dict)
        and event.get("to_scope_version") == execution.get("scope_version")
        and isinstance(event.get("from_scope_version"), int)
        and event.get("to_scope_version") == event.get("from_scope_version") + 1
        for value in event.get("impact_ids", [])
    }
    unhandled_runtime_impacts = runtime_impacts - handled_runtime_impacts
    if unhandled_runtime_impacts:
        blockers.append(
            "[VALIDATION-IMPACT] 存在未处理的计划外运行时影响: "
            f"{sorted(unhandled_runtime_impacts)}"
        )

    stop_conditions = policy.get("stop_conditions", {})
    for condition in (
        "mandatory_obligations_complete",
        "required_ring_reached",
        "no_unresolved_critical_impacts",
        "no_unhandled_runtime_impacts",
        "evidence_integrity",
    ):
        if stop_conditions.get(condition) is not True:
            blockers.append(f"[VALIDATION-STOP] 停止条件未满足: {condition}")

    derived_campaign = (
        "completed_blocked"
        if has_blocked_fact
        else "completed_fail"
        if blockers
        else "completed_pass"
    )
    if campaign != derived_campaign:
        errors.append(
            "[VALIDATION-CAMPAIGN-CONFLICT] 声明活动状态与独立重算不一致: "
            f"declared={campaign} derived={derived_campaign}"
        )

    derived_result = "VALIDATION_REJECT" if blockers else "VALIDATION_PASS"
    if declared_result != derived_result:
        errors.append(
            "[VALIDATION-RESULT-CONFLICT] 声明结果与独立重算不一致: "
            f"declared={declared_result} derived={derived_result}"
        )
        errors.extend(blockers)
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
