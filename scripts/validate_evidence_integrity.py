#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import load_json, unique_ids, validate_contract, validate_evidence_ref
from lib.markdown_artifacts import parse_report_counts, read_text, score, table_after, meaningful_rows


def _rows_by(table, key: str) -> dict[str, dict[str, str]]:
    return {row.get(key, "").strip(): row for row in meaningful_rows(table) if row.get(key, "").strip()}


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    policy = load_json(test_dir, "测试策略.json", errors)
    execution = load_json(test_dir, "执行证据.json", errors)
    if not policy or not execution:
        return errors
    validate_contract(execution, "执行证据.json", "execution_evidence.schema.json", errors)
    if policy.get("scope_version") != execution.get("scope_version"):
        errors.append("测试策略与执行证据 scope_version 不一致")

    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    selected = {case_id for case_id, case in cases.items() if case.get("selected") is True}
    requests = execution.get("requests", []) if isinstance(execution.get("requests"), list) else []
    request_ids = {str(item.get("case_id", "")) for item in requests if isinstance(item, dict)}
    case_results_list = execution.get("case_results", []) if isinstance(execution.get("case_results"), list) else []
    case_results: dict[str, dict] = {}
    allowed_case_statuses = {"passed", "failed", "blocked", "skipped", "not_executed"}
    for item in case_results_list:
        if not isinstance(item, dict):
            errors.append("case_results 包含非对象元素")
            continue
        case_id = str(item.get("case_id", ""))
        if not case_id:
            errors.append("case_results 存在缺少 case_id 的元素")
        elif case_id in case_results:
            errors.append(f"case_results 存在重复用例: {case_id}")
        else:
            case_results[case_id] = item
        status = item.get("status")
        if status not in allowed_case_statuses:
            errors.append(f"用例状态非法: {case_id} {status}")
        if status in {"blocked", "skipped", "not_executed"} and not str(item.get("reason", "")).strip():
            errors.append(f"未执行用例缺少原因: {case_id}")
        for reference in item.get("evidence_refs", []):
            ref_error = validate_evidence_ref(test_dir, reference)
            if ref_error:
                errors.append(f"用例结果 {case_id} {ref_error}")
    for case_id in sorted(selected - set(case_results)):
        errors.append(f"选中用例缺少 case_result: {case_id}")
    for case_id in sorted(set(case_results) - selected):
        errors.append(f"非选中用例不得进入执行结果: {case_id}")
    for case_id, item in case_results.items():
        if item.get("status") in {"passed", "failed"} and case_id not in request_ids:
            errors.append(f"已执行用例缺少真实请求: {case_id}")

    execution_text = read_text(test_dir / "执行记录.md")
    request_view = _rows_by(table_after(execution_text, "单接口请求记录"), "用例 ID")
    assertion_view = _rows_by(table_after(execution_text, "断言执行记录"), "断言ID")
    db_view = _rows_by(table_after(execution_text, "DB 验证记录"), "验证ID")

    for request in requests:
        if not isinstance(request, dict):
            errors.append("requests 包含非对象元素")
            continue
        case_id = str(request.get("case_id", ""))
        ref_error = validate_evidence_ref(test_dir, request.get("evidence_ref"))
        if ref_error:
            errors.append(f"请求 {case_id} {ref_error}")
        view = request_view.get(case_id)
        if not view:
            errors.append(f"Markdown 缺少请求记录: {case_id}")
        else:
            if str(request.get("status")) not in view.get("返回数据", ""):
                errors.append(f"请求状态与 Markdown 不一致: {case_id}")
            expected_result = "通过" if request.get("passed") is True else "失败"
            if view.get("是否通过", "").strip() != expected_result:
                errors.append(f"请求结论与 Markdown 不一致: {case_id}")

    for assertion in execution.get("assertions", []) if isinstance(execution.get("assertions"), list) else []:
        assertion_id = str(assertion.get("id", ""))
        ref_error = validate_evidence_ref(test_dir, assertion.get("evidence_ref"))
        if ref_error:
            errors.append(f"断言 {assertion_id} {ref_error}")
        view = assertion_view.get(assertion_id)
        if not view:
            errors.append(f"Markdown 缺少断言: {assertion_id}")
        elif view.get("实际", "").strip() != str(assertion.get("actual")) or view.get("结果", "").strip() != ("通过" if assertion.get("passed") else "失败"):
            errors.append(f"断言事实与 Markdown 不一致: {assertion_id}")

    db_by_case: dict[str, list[dict]] = {}
    for check in execution.get("db_checks", []) if isinstance(execution.get("db_checks"), list) else []:
        check_id = str(check.get("id", ""))
        case_id = str(check.get("case_id", ""))
        db_by_case.setdefault(case_id, []).append(check)
        ref_error = validate_evidence_ref(test_dir, check.get("evidence_ref"))
        if ref_error:
            errors.append(f"DB 校验 {check_id} {ref_error}")
        view = db_view.get(check_id)
        if not view:
            errors.append(f"Markdown 缺少 DB 校验: {check_id}")
        elif view.get("实际结果", "").strip() != str(check.get("actual")) or view.get("结论", "").strip() != ("通过" if check.get("passed") else "失败"):
            errors.append(f"DB 校验事实与 Markdown 不一致: {check_id}")
    for request in requests:
        if str(request.get("method", "")).upper() in {"POST", "PUT", "PATCH", "DELETE"}:
            checks = db_by_case.get(str(request.get("case_id", "")), [])
            if not checks or not all(check.get("passed") is True for check in checks):
                errors.append(f"写接口缺少通过的 DB/副作用事实: {request.get('case_id', '')}")

    obligations = unique_ids(policy.get("coverage_obligations"), "coverage_obligations", errors)
    results = {str(item.get("obligation_id", "")): item for item in execution.get("obligation_results", []) if isinstance(item, dict)}
    release_pass = execution.get("release_decision") == "pass"
    for obligation_id, obligation in obligations.items():
        if obligation.get("required") is not True:
            continue
        result = results.get(obligation_id)
        if not result:
            errors.append(f"必测覆盖义务缺少执行事实: {obligation_id}")
            continue
        if release_pass and result.get("status") != "passed":
            errors.append(f"发布通过时必测覆盖义务没有通过: {obligation_id}")
        if result.get("status") not in {"passed", "failed", "blocked", "skipped", "not_executed"}:
            errors.append(f"覆盖义务状态非法: {obligation_id} {result.get('status')}")
        supporting_cases = []
        result_case_ids = result.get("case_ids", []) if isinstance(result.get("case_ids"), list) else []
        for case_id in result_case_ids:
            case_id = str(case_id)
            candidate = cases.get(case_id, {})
            case_result = case_results.get(case_id, {})
            if (
                case_id in selected
                and obligation_id in candidate.get("obligation_ids", [])
                and case_result.get("status") == "passed"
            ):
                supporting_cases.append(case_id)
        if result.get("status") == "passed" and not supporting_cases:
            errors.append(f"覆盖义务没有选中且通过的支撑用例: {obligation_id}")
        for reference in result.get("evidence_refs", []):
            ref_error = validate_evidence_ref(test_dir, reference)
            if ref_error:
                errors.append(f"覆盖义务 {obligation_id} {ref_error}")

    combination = policy.get("combination_model", {}) if isinstance(policy.get("combination_model"), dict) else {}
    interactions = {
        str(item.get("id", "")): item
        for item in combination.get("required_interactions", [])
        if isinstance(item, dict) and str(item.get("id", ""))
    }
    decision_rules = {
        str(item.get("id", "")): item
        for item in combination.get("decision_rules", [])
        if isinstance(item, dict) and str(item.get("id", ""))
    }
    target_results: dict[str, dict] = {}
    for item in execution.get("interaction_results", []) if isinstance(execution.get("interaction_results"), list) else []:
        if not isinstance(item, dict):
            errors.append("interaction_results 包含非对象元素")
            continue
        target_id = str(item.get("target_id", ""))
        target_type = str(item.get("target_type", ""))
        expected_targets = interactions if target_type == "interaction" else decision_rules if target_type == "decision_rule" else {}
        if not target_id or target_id not in expected_targets:
            errors.append(f"交互执行事实引用未知目标: {target_id}")
            continue
        if target_id in target_results:
            errors.append(f"交互执行事实存在重复目标: {target_id}")
        else:
            target_results[target_id] = item
        supporting_cases = []
        for case_id in item.get("case_ids", []) if isinstance(item.get("case_ids"), list) else []:
            case_id = str(case_id)
            candidate = cases.get(case_id, {})
            declared_field = "interaction_ids" if target_type == "interaction" else "decision_rule_ids"
            if (
                case_id in selected
                and case_results.get(case_id, {}).get("status") == "passed"
                and target_id in candidate.get(declared_field, [])
            ):
                supporting_cases.append(case_id)
        if item.get("status") == "passed" and not supporting_cases:
            errors.append(f"交互目标没有选中且通过的支撑用例: {target_id}")
        for reference in item.get("evidence_refs", []):
            ref_error = validate_evidence_ref(test_dir, reference)
            if ref_error:
                errors.append(f"交互目标 {target_id} {ref_error}")
    required_targets = {
        item_id for item_id, item in interactions.items() if item.get("required") is True
    } | {item_id for item_id, item in decision_rules.items() if item.get("required") is True}
    for target_id in sorted(required_targets - set(target_results)):
        errors.append(f"必测交互目标缺少执行事实: {target_id}")
    if release_pass:
        for target_id in sorted(required_targets):
            if target_results.get(target_id, {}).get("status") != "passed":
                errors.append(f"发布通过时必测交互目标没有通过: {target_id}")

    statuses = [item.get("status") for case_id, item in case_results.items() if case_id in selected]
    derived = {
        "planned": len(selected),
        "executed": sum(1 for status in statuses if status in {"passed", "failed"}),
        "passed": statuses.count("passed"),
        "failed": statuses.count("failed"),
        "skipped": statuses.count("skipped"),
        "blocked": statuses.count("blocked"),
        "not_executed": statuses.count("not_executed"),
    }
    json_counts = execution.get("report_counts", {}) if isinstance(execution.get("report_counts"), dict) else {}
    report_counts = parse_report_counts(read_text(test_dir / "测试报告.md"))
    if json_counts != derived:
        errors.append(f"执行证据报告统计不是由请求事实推导: expected={derived} actual={json_counts}")
    if report_counts != derived:
        errors.append(f"Markdown 报告统计与执行事实不一致: expected={derived} actual={report_counts}")

    reliability = execution.get("reliability", {}) if isinstance(execution.get("reliability"), dict) else {}
    values = [reliability.get("coverage"), reliability.get("evidence"), reliability.get("overall")]
    if any(not isinstance(value, int) or value < 0 or value > 100 for value in values):
        errors.append("可信度评分必须是 0-100 整数")
    elif reliability["overall"] != round((reliability["coverage"] + reliability["evidence"]) / 2):
        errors.append("综合可信度必须由覆盖可信度和证据可信度计算")
    if score(read_text(test_dir / "测试报告.md")) != reliability.get("overall"):
        errors.append("Markdown 综合可信度与执行事实不一致")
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
