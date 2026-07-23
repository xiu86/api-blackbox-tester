#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

from lib.machine_artifacts import json_equal, load_json, unique_ids
from lib.semantic_rules.combination_coverage import validate as validate_combination
from lib.semantic_rules.efficiency_metrics import validate as validate_efficiency
from lib.semantic_rules.impact_policy import validate as validate_impact
from lib.semantic_rules.selection import validate as validate_selection


REQUIRED_CATEGORIES = {"normal", "boundary", "exception", "permission"}
EXECUTED_STATUSES = {"passed", "failed"}
ALL_STATUSES = EXECUTED_STATUSES | {"blocked", "skipped", "not_executed"}
GRPC_STATUSES = {
    "OK",
    "CANCELLED",
    "UNKNOWN",
    "INVALID_ARGUMENT",
    "DEADLINE_EXCEEDED",
    "NOT_FOUND",
    "ALREADY_EXISTS",
    "PERMISSION_DENIED",
    "RESOURCE_EXHAUSTED",
    "FAILED_PRECONDITION",
    "ABORTED",
    "OUT_OF_RANGE",
    "UNIMPLEMENTED",
    "INTERNAL",
    "UNAVAILABLE",
    "DATA_LOSS",
    "UNAUTHENTICATED",
}


def _target_matches_template(target: str, template: str) -> bool:
    actual_parts = target.split("/")
    template_parts = template.split("/")
    if len(actual_parts) != len(template_parts):
        return False
    return all(
        bool(actual)
        if expected.startswith("{") and expected.endswith("}")
        else actual == expected
        for actual, expected in zip(actual_parts, template_parts)
    )


def _collect(
    test_dir: Path,
    rule_id: str,
    validator: Callable[[Path], list[str]],
    errors: list[str],
) -> None:
    errors.extend(f"[{rule_id}] {error}" for error in validator(test_dir))


def _validate_categories(policy: dict, execution: dict, errors: list[str]) -> None:
    declared = {
        str(value) for value in policy.get("required_categories", []) if str(value)
    }
    if declared != REQUIRED_CATEGORIES:
        errors.append(
            "[SEMANTIC-CATEGORY-COVERAGE] required_categories 必须完整包含 "
            f"{sorted(REQUIRED_CATEGORIES)}"
        )

    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    selected = {
        case_id: case for case_id, case in cases.items() if case.get("selected") is True
    }
    covered = {
        str(category)
        for case in selected.values()
        for category in case.get("categories", [])
    }
    missing = REQUIRED_CATEGORIES - covered
    if missing:
        errors.append(
            f"[SEMANTIC-CATEGORY-COVERAGE] 选中用例缺少类别覆盖: {sorted(missing)}"
        )

    case_results = {
        str(item.get("case_id", "")): item
        for item in execution.get("case_results", [])
        if isinstance(item, dict) and str(item.get("case_id", ""))
    }
    category_results: dict[str, dict] = {}
    for item in execution.get("category_results", []):
        if not isinstance(item, dict):
            continue
        category = str(item.get("category", ""))
        if category in category_results:
            errors.append(
                f"[SEMANTIC-CATEGORY-COVERAGE] 类别执行结果重复: {category}"
            )
        category_results[category] = item
    result_categories = set(category_results)
    if result_categories != REQUIRED_CATEGORIES:
        errors.append(
            "[SEMANTIC-CATEGORY-COVERAGE] category_results 类别不完整: "
            f"{sorted(REQUIRED_CATEGORIES - result_categories)}"
        )
    for category, result in category_results.items():
        supporting = [
            str(case_id)
            for case_id in result.get("case_ids", [])
            if str(case_id) in selected
            and category in selected[str(case_id)].get("categories", [])
            and case_results.get(str(case_id), {}).get("status") == "passed"
        ]
        if result.get("status") == "passed" and not supporting:
            errors.append(
                f"[SEMANTIC-CATEGORY-COVERAGE] 类别通过缺少选中且通过的用例: {category}"
            )


def _validate_execution_integrity(policy: dict, execution: dict, errors: list[str]) -> None:
    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    selected = {
        case_id for case_id, case in cases.items() if case.get("selected") is True
    }

    case_results: dict[str, dict] = {}
    for item in execution.get("case_results", []):
        if not isinstance(item, dict):
            errors.append("[SEMANTIC-EVIDENCE] case_results 包含非对象元素")
            continue
        case_id = str(item.get("case_id", ""))
        if not case_id:
            errors.append("[SEMANTIC-EVIDENCE] case_results 存在缺少 case_id 的元素")
        elif case_id in case_results:
            errors.append(f"[SEMANTIC-EVIDENCE] case_results 存在重复用例: {case_id}")
        else:
            case_results[case_id] = item
        if item.get("status") not in ALL_STATUSES:
            errors.append(
                f"[SEMANTIC-EVIDENCE] 用例状态非法: {case_id} {item.get('status')}"
            )
    for case_id in sorted(selected - set(case_results)):
        errors.append(f"[SEMANTIC-EVIDENCE] 选中用例缺少 case_result: {case_id}")
    for case_id in sorted(set(case_results) - selected):
        errors.append(f"[SEMANTIC-EVIDENCE] 非选中用例不得进入执行结果: {case_id}")

    requests = [item for item in execution.get("requests", []) if isinstance(item, dict)]
    request_case_ids = {str(item.get("case_id", "")) for item in requests}
    requests_by_case: dict[str, list[dict]] = {}
    evidence_endpoints: dict[str, set[tuple[str, str]]] = {}
    for request in requests:
        case_id = str(request.get("case_id", ""))
        if case_id in requests_by_case:
            errors.append(
                f"[SEMANTIC-REQUEST-DUPLICATE] 同一用例存在多条请求结果: {case_id}"
            )
        requests_by_case.setdefault(case_id, []).append(request)
        endpoint = (
            str(request.get("method", "")).upper(),
            str(request.get("target", "")),
        )
        reference = str(request.get("evidence_ref", "")).strip()
        status = request.get("status")
        if isinstance(status, str) and status not in GRPC_STATUSES:
            errors.append(
                "[SEMANTIC-REQUEST-STATUS] 字符串请求状态不是标准 gRPC 状态: "
                f"{case_id} {status}"
            )
        expected_prefix = f"request://{case_id}/"
        if not reference.startswith(expected_prefix) or reference == expected_prefix:
            errors.append(
                "[SEMANTIC-EVIDENCE-BINDING] 请求证据引用未绑定用例: "
                f"{case_id} {reference or '<empty>'}"
            )
        if reference:
            evidence_endpoints.setdefault(reference, set()).add(endpoint)
        candidate = cases.get(case_id, {})
        fingerprint = str(candidate.get("fingerprint", ""))
        parts = fingerprint.split(":", 2)
        if len(parts) < 2 or endpoint[0] != parts[0].upper() or not _target_matches_template(
            endpoint[1], parts[1]
        ):
            errors.append(
                "[SEMANTIC-REQUEST-FINGERPRINT] 请求与候选用例指纹不一致: "
                f"{case_id} request={endpoint} fingerprint={fingerprint}"
            )
        if case_results.get(case_id, {}).get("status") == "passed" and request.get(
            "passed"
        ) is not True:
            errors.append(
                f"[SEMANTIC-EVIDENCE] 用例通过但请求事实未通过: {case_id}"
            )
    for reference, endpoints in evidence_endpoints.items():
        if len(endpoints) > 1:
            errors.append(
                "[SEMANTIC-EVIDENCE-REUSE] 跨接口请求复用了同一证据: "
                f"{reference} {sorted(endpoints)}"
            )
    for case_id, result in case_results.items():
        if result.get("status") in EXECUTED_STATUSES and case_id not in request_case_ids:
            errors.append(f"[SEMANTIC-EVIDENCE] 已执行用例缺少真实请求: {case_id}")

    assertions = unique_ids(execution.get("assertions"), "assertions", errors)
    assertions_by_case: dict[str, list[dict]] = {}
    for assertion_id, assertion in assertions.items():
        case_id = str(assertion.get("case_id", ""))
        assertions_by_case.setdefault(case_id, []).append(assertion)
        if case_id not in selected:
            errors.append(
                "[SEMANTIC-ASSERTION-CASE] 断言引用非选中用例: "
                f"{assertion_id} {case_id}"
            )
        reference = str(assertion.get("evidence_ref", "")).strip()
        if reference != f"assertion://{assertion_id}":
            errors.append(
                "[SEMANTIC-EVIDENCE-BINDING] 断言证据引用未绑定断言: "
                f"{assertion_id} {reference or '<empty>'}"
            )
        assertion_type = assertion.get("type")
        if assertion_type not in {"equals", "status"}:
            errors.append(
                "[SEMANTIC-ASSERTION-TYPE] 不支持的断言类型: "
                f"{assertion_id} {assertion_type}"
            )
        if assertion_type == "equals":
            derived_passed = json_equal(
                assertion.get("expected"), assertion.get("actual")
            )
            if (assertion.get("passed") is True) is not derived_passed:
                errors.append(
                    "[SEMANTIC-ASSERTION-CONFLICT] equals 断言结论与预期/实际不一致: "
                    f"{assertion_id}"
                )
        if assertion_type == "status":
            expected = str(assertion.get("expected", ""))
            actual = str(assertion.get("actual", ""))
            request_statuses = {
                str(request.get("status", ""))
                for request in requests_by_case.get(case_id, [])
            }
            derived_passed = expected == actual
            if actual not in request_statuses or (
                assertion.get("passed") is True
            ) is not derived_passed:
                errors.append(
                    "[SEMANTIC-ASSERTION-STATUS] 状态断言与请求事实不一致: "
                    f"{assertion_id} expected={expected} actual={actual} "
                    f"request_statuses={sorted(request_statuses)} "
                    f"passed={assertion.get('passed')}"
                )
    for case_id, result in case_results.items():
        if result.get("status") not in EXECUTED_STATUSES:
            continue
        case_assertions = assertions_by_case.get(case_id, [])
        if not case_assertions:
            errors.append(
                f"[SEMANTIC-ASSERTION-MISSING] 已执行用例缺少断言: {case_id}"
            )
        elif result.get("status") == "passed" and any(
            assertion.get("passed") is not True for assertion in case_assertions
        ):
            errors.append(
                f"[SEMANTIC-ASSERTION-FAILURE] 通过用例包含失败断言: {case_id}"
            )

    db_by_case: dict[str, list[dict]] = {}
    db_checks = unique_ids(execution.get("db_checks"), "db_checks", errors)
    for check_id, check in db_checks.items():
        case_id = str(check.get("case_id", ""))
        db_by_case.setdefault(case_id, []).append(check)
        if case_id not in selected:
            errors.append(
                "[SEMANTIC-DB-CHECK-CASE] DB 检查引用非选中用例: "
                f"{check_id} {case_id}"
            )
        reference = str(check.get("evidence_ref", "")).strip()
        if reference != f"db-check://{check_id}":
            errors.append(
                "[SEMANTIC-EVIDENCE-BINDING] DB 证据引用未绑定检查: "
                f"{check_id} {reference or '<empty>'}"
            )
        derived_passed = json_equal(check.get("expected"), check.get("actual"))
        if (check.get("passed") is True) is not derived_passed:
            errors.append(
                "[SEMANTIC-DB-CHECK-CONFLICT] DB 检查结论与预期/实际不一致: "
                f"{check_id}"
            )
    for request in requests:
        if str(request.get("method", "")).upper() in {"POST", "PUT", "PATCH", "DELETE"}:
            case_id = str(request.get("case_id", ""))
            checks = db_by_case.get(case_id, [])
            if not checks or (
                case_results.get(case_id, {}).get("status") == "passed"
                and not all(check.get("passed") is True for check in checks)
            ):
                errors.append(
                    f"[SEMANTIC-EVIDENCE] 写接口缺少通过的 DB/副作用事实: {case_id}"
                )

    obligations = unique_ids(
        policy.get("coverage_obligations"), "coverage_obligations", errors
    )
    obligation_results: dict[str, dict] = {}
    for item in execution.get("obligation_results", []):
        if not isinstance(item, dict):
            continue
        obligation_id = str(item.get("obligation_id", ""))
        if not obligation_id:
            continue
        if obligation_id in obligation_results:
            errors.append(
                "[SEMANTIC-OBLIGATION-RESULT-DUPLICATE] 覆盖义务结果重复: "
                f"{obligation_id}"
            )
            continue
        obligation_results[obligation_id] = item
    for obligation_id, obligation in obligations.items():
        if obligation.get("required") is not True:
            continue
        result = obligation_results.get(obligation_id)
        if not result:
            errors.append(
                f"[SEMANTIC-EVIDENCE] 必测覆盖义务缺少执行事实: {obligation_id}"
            )
            continue
        supporting = [
            str(case_id)
            for case_id in result.get("case_ids", [])
            if str(case_id) in selected
            and obligation_id in cases[str(case_id)].get("obligation_ids", [])
            and case_results.get(str(case_id), {}).get("status") == "passed"
        ]
        if result.get("status") == "passed" and not supporting:
            errors.append(
                f"[SEMANTIC-EVIDENCE] 覆盖义务没有选中且通过的支撑用例: {obligation_id}"
            )

    model = policy.get("combination_model", {})
    interaction_targets = {
        str(item.get("id", "")): ("interaction_ids", item)
        for item in model.get("required_interactions", [])
        if isinstance(item, dict) and str(item.get("id", ""))
    }
    interaction_targets.update(
        {
            str(item.get("id", "")): ("decision_rule_ids", item)
            for item in model.get("decision_rules", [])
            if isinstance(item, dict) and str(item.get("id", ""))
        }
    )
    target_results: dict[str, dict] = {}
    for item in execution.get("interaction_results", []):
        if not isinstance(item, dict):
            continue
        target_id = str(item.get("target_id", ""))
        if not target_id:
            continue
        if target_id in target_results:
            errors.append(
                "[SEMANTIC-INTERACTION-RESULT-DUPLICATE] 交互目标结果重复: "
                f"{target_id}"
            )
            continue
        target_results[target_id] = item
    for target_id, (case_field, target) in interaction_targets.items():
        if target.get("required") is not True:
            continue
        result = target_results.get(target_id)
        if not result:
            errors.append(
                f"[SEMANTIC-EVIDENCE] 必测交互目标缺少执行事实: {target_id}"
            )
            continue
        expected_type = (
            "interaction" if case_field == "interaction_ids" else "decision_rule"
        )
        if result.get("target_type") != expected_type:
            errors.append(
                "[SEMANTIC-INTERACTION-TYPE] 交互结果类型与目标不一致: "
                f"{target_id} expected={expected_type} "
                f"actual={result.get('target_type')}"
            )
        if expected_type == "decision_rule":
            legal_case_ids = {
                case_id
                for case_id in selected
                if target_id in cases[case_id].get("decision_rule_ids", [])
            }
            result_case_ids = {str(case_id) for case_id in result.get("case_ids", [])}
            for case_id in sorted(result_case_ids - legal_case_ids):
                errors.append(
                    "[SEMANTIC-DECISION-CASE] 决策规则结果引用未声明该规则的用例: "
                    f"{target_id} {case_id}"
                )
            assertion_ids = [str(value) for value in target.get("assertion_ids", [])]
            db_check_ids = [str(value) for value in target.get("db_check_ids", [])]
            bound_items: list[tuple[str, dict]] = []
            for assertion_id in assertion_ids:
                assertion = assertions.get(assertion_id)
                if assertion is None:
                    errors.append(
                        "[SEMANTIC-DECISION-EVIDENCE] 决策规则引用未知断言: "
                        f"{target_id} {assertion_id}"
                    )
                else:
                    bound_items.append((assertion_id, assertion))
            for check_id in db_check_ids:
                check = db_checks.get(check_id)
                if check is None:
                    errors.append(
                        "[SEMANTIC-DECISION-EVIDENCE] 决策规则引用未知 DB/副作用检查: "
                        f"{target_id} {check_id}"
                    )
                else:
                    bound_items.append((check_id, check))
            if not assertion_ids and not db_check_ids:
                errors.append(
                    f"[SEMANTIC-DECISION-EVIDENCE] 决策规则缺少证据绑定: {target_id}"
                )
            for evidence_id, evidence in bound_items:
                evidence_case_id = str(evidence.get("case_id", ""))
                if evidence_case_id not in legal_case_ids:
                    errors.append(
                        "[SEMANTIC-DECISION-CASE] 决策规则证据属于未声明该规则的用例: "
                        f"{target_id} {evidence_id} {evidence_case_id}"
                    )
                if evidence_case_id not in result_case_ids:
                    errors.append(
                        "[SEMANTIC-DECISION-EVIDENCE-CASE] 决策规则借用了其他用例的证据: "
                        f"{target_id} {evidence_id}"
                    )
            all_bound_passed = bool(bound_items) and len(bound_items) == len(
                assertion_ids
            ) + len(db_check_ids) and all(
                evidence.get("passed") is True for _, evidence in bound_items
            )
            if result.get("status") == "passed" and not all_bound_passed:
                errors.append(
                    "[SEMANTIC-DECISION-RESULT] 决策规则通过结论与绑定证据不一致: "
                    f"{target_id}"
                )
            if result.get("status") == "failed" and all_bound_passed:
                errors.append(
                    "[SEMANTIC-DECISION-RESULT] 决策规则失败结论与绑定证据不一致: "
                    f"{target_id}"
                )
        supporting = [
            str(case_id)
            for case_id in result.get("case_ids", [])
            if str(case_id) in selected
            and target_id in cases[str(case_id)].get(case_field, [])
            and case_results.get(str(case_id), {}).get("status") == "passed"
        ]
        if result.get("status") == "passed" and not supporting:
            errors.append(
                f"[SEMANTIC-EVIDENCE] 交互目标没有选中且通过的支撑用例: {target_id}"
            )

    statuses = [
        item.get("status") for case_id, item in case_results.items() if case_id in selected
    ]
    derived_counts = {
        "planned": len(selected),
        "executed": sum(status in EXECUTED_STATUSES for status in statuses),
        "passed": statuses.count("passed"),
        "failed": statuses.count("failed"),
        "skipped": statuses.count("skipped"),
        "blocked": statuses.count("blocked"),
        "not_executed": statuses.count("not_executed"),
    }
    if execution.get("report_counts") != derived_counts:
        errors.append(
            "[SEMANTIC-EVIDENCE] 执行证据报告统计不是由请求事实推导: "
            f"expected={derived_counts} actual={execution.get('report_counts')}"
        )

def _validate_activities(policy: dict, execution: dict, errors: list[str]) -> None:
    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    selected = {
        case_id for case_id, case in cases.items() if case.get("selected") is True
    }
    activities = unique_ids(execution.get("activities"), "activities", errors)
    activity_cases: set[str] = set()
    for activity_id, activity in activities.items():
        case_id = str(activity.get("case_id", ""))
        activity_cases.add(case_id)
        if case_id not in selected:
            errors.append(
                f"[SEMANTIC-ACTIVITY] 活动引用非选中用例: {activity_id} {case_id}"
            )
        exit_code = activity.get("exit_code")
        status = activity.get("status")
        reference = str(activity.get("evidence_ref", "")).strip()
        if reference != f"activity://{activity_id}":
            errors.append(
                "[SEMANTIC-EVIDENCE-BINDING] 活动证据引用未绑定活动: "
                f"{activity_id} {reference or '<empty>'}"
            )
        if isinstance(exit_code, int) and exit_code != 0 and status == "passed":
            errors.append(
                "[SEMANTIC-ACTIVITY-CONFLICT] 执行失败但活动自报成功: "
                f"{activity_id} exit_code={exit_code}"
            )
    executed_cases = {
        str(item.get("case_id", ""))
        for item in execution.get("case_results", [])
        if isinstance(item, dict) and item.get("status") in EXECUTED_STATUSES
    }
    for case_id in sorted(executed_cases - activity_cases):
        errors.append(f"[SEMANTIC-ACTIVITY] 已执行用例缺少活动事实: {case_id}")


def _validate_runtime_expansion(
    impact: dict, execution: dict, errors: list[str]
) -> None:
    runtime_impacts = {
        str(value) for value in execution.get("new_runtime_impacts", []) if str(value)
    }
    candidate_ids = {
        str(item.get("id", ""))
        for item in impact.get("impact_candidates", [])
        if isinstance(item, dict) and str(item.get("id", ""))
    }
    for impact_id in sorted(runtime_impacts - candidate_ids):
        errors.append(
            f"[SEMANTIC-EXPANSION-IMPACT] 运行时影响未进入新版影响候选: {impact_id}"
        )
    expanded: set[str] = set()
    for event in execution.get("expansion_events", []):
        if isinstance(event, dict):
            from_version = event.get("from_scope_version")
            to_version = event.get("to_scope_version")
            if (
                not isinstance(from_version, int)
                or not isinstance(to_version, int)
                or to_version != from_version + 1
                or to_version != execution.get("scope_version")
            ):
                errors.append(
                    "[SEMANTIC-EXPANSION-SCOPE] 扩圈必须把 scope_version "
                    f"连续推进一版并与当前执行范围一致: {from_version}->{to_version} "
                    f"current={execution.get('scope_version')}"
                )
                continue
            expanded.update(str(value) for value in event.get("impact_ids", []))
    for impact_id in sorted(runtime_impacts - expanded):
        errors.append(
            f"[SEMANTIC-ADAPTIVE-STOP] 运行时影响未触发扩圈: {impact_id}"
        )


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    _collect(test_dir, "SEMANTIC-IMPACT", validate_impact, errors)
    _collect(test_dir, "SEMANTIC-SELECTION", validate_selection, errors)
    _collect(test_dir, "SEMANTIC-COMBINATION", validate_combination, errors)
    _collect(test_dir, "SEMANTIC-EFFICIENCY", validate_efficiency, errors)

    load_errors: list[str] = []
    impact = load_json(test_dir, "代码影响分析.json", load_errors)
    policy = load_json(test_dir, "测试策略.json", load_errors)
    execution = load_json(test_dir, "执行证据.json", load_errors)
    errors.extend(f"[SEMANTIC-SOURCE] {error}" for error in load_errors)
    if impact and policy and execution:
        _validate_execution_integrity(policy, execution, errors)
        _validate_categories(policy, execution, errors)
        _validate_activities(policy, execution, errors)
        _validate_runtime_expansion(impact, execution, errors)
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
