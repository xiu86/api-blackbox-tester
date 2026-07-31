from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Callable


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def noop(_: Path) -> None:
    return


def remove_required_interaction_coverage(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    required = next(
        item["id"]
        for item in policy["combination_model"]["required_interactions"]
        if item.get("required") is True
    )
    for case in policy["candidate_cases"]:
        case["interaction_ids"] = [value for value in case.get("interaction_ids", []) if value != required]
    _write(path, policy)


def forge_coverage_proof(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["combination_model"]["coverage_proof"]["covered_interactions"] += 1
    _write(path, policy)


def self_bootstrap_required_rule(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    source_rule = next(
        item
        for item in policy["combination_model"]["decision_rules"]
        if item.get("required") is True
    )
    duplicate_rule = deepcopy(source_rule)
    duplicate_rule["id"] = "RULE-MUT-SELF-BOOTSTRAPPED"
    policy["combination_model"]["decision_rules"].append(duplicate_rule)

    source_case = next(
        item
        for item in policy["candidate_cases"]
        if source_rule["id"] in item.get("decision_rule_ids", [])
    )
    duplicate_case = deepcopy(source_case)
    duplicate_case.update(
        {
            "id": "CASE-MUT-SELF-BOOTSTRAPPED",
            "fingerprint": f"{source_case['fingerprint']}-copy",
            "decision_rule_ids": [duplicate_rule["id"]],
            "redundancy_reason": "唯一 rule ID 被错误当作用例价值",
        }
    )
    policy["candidate_cases"].append(duplicate_case)
    proof = policy["combination_model"]["coverage_proof"]
    proof["required_decision_rules"] += 1
    proof["covered_decision_rules"] += 1
    _write(path, policy)


def remove_exclusion_evidence(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    excluded = policy["combination_model"]["excluded_interactions"][0]
    excluded["constraint_id"] = ""
    excluded["evidence_ref"] = ""
    _write(path, policy)


def hard_trigger_downgrade(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["policy_tier"] = "T1"
    policy["hard_triggers"] = ["global_permission"]
    _write(path, policy)


def remove_discovery_plane(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    impact["discovery_planes"].pop()
    _write(path, impact)


def remove_impact_candidate(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    impact["impact_candidates"].pop()
    _write(path, impact)


def shrink_required_test_ring(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    impact["blast_radius"]["required_test_ring"] = "R0"
    _write(path, impact)


def leave_critical_frontier_unresolved(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    frontier = next(
        item for item in impact["frontier_closure"] if item.get("critical") is True
    )
    frontier["status"] = "unresolved"
    _write(path, impact)


def promote_candidate_without_basis(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    source = impact["impact_candidates"][-1]
    candidate = dict(source)
    candidate.update(
        {
            "id": "CAND-MUT-PROMOTED",
            "target": "mutation-without-basis",
            "discovered_by": [impact["discovery_planes"][0]["id"]],
            "path_edge_ids": [],
            "disposition": "required",
            "ring": "R0",
            "critical": False,
            "confidence": "low",
            "observable_effects": [],
            "reason": "benchmark mutation: promoted without impact basis",
        }
    )
    candidate.pop("impact_node_id", None)
    candidate.pop("exclusion_reason", None)
    impact["impact_candidates"].append(candidate)
    impact["discovery_planes"][0]["candidate_ids"].append(candidate["id"])
    impact["reconciliation"]["primary_candidate_ids"].append(candidate["id"])
    _write(path, impact)


def stale_scope(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["scope_version"] += 1
    _write(path, execution)


def runtime_impact_without_expansion(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["new_runtime_impacts"] = ["IMP-MUTATION-RUNTIME"]
    _write(path, execution)


def tamper_report_counts(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["report_counts"]["planned"] += 1
    _write(path, execution)


def failed_campaign_release_pass(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["test_campaign_status"] = "completed_fail"
    execution["release_decision"] = "pass"
    _write(path, execution)


def remove_deep_required_field(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["combination_model"]["coverage_proof"].pop("uncovered_ids", None)
    _write(path, policy)


def blocked_role_final_pass(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["review_state"]["reviewers"][0]["decision"] = "reject"
    policy["review_state"]["final_verdict"] = "pass"
    policy["review_state"]["executor_allowed"] = True
    _write(path, policy)


def unfreeze_review_discovery(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["review_state"]["convergence"]["discovery_closed"] = False
    _write(path, policy)


def reopen_review_after_freeze(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["review_state"]["disputes"].append(
        {
            "id": "DSP-MUT-REOPENED",
            "claim_id": "CLM-MUT-REOPENED",
            "status": "supports_report",
            "evidence_refs": ["claim://CLM-MUT-REOPENED/decisive-evidence"],
            "resolution": "benchmark mutation: dispute reopened after freeze",
        }
    )
    _write(path, policy)


def reuse_frozen_obligation_for_escape(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["review_state"]["disputes"].append(
        {
            "id": "DSP-MUT-ESCAPE",
            "claim_id": "CLM-MUT-ESCAPE",
            "status": "supports_report",
            "evidence_refs": ["claim://CLM-MUT-ESCAPE/decisive-evidence"],
            "resolution": "benchmark mutation: reused frozen obligation",
        }
    )
    policy["review_state"]["convergence"]["critical_escapes"] = [
        {
            "dispute_id": "DSP-MUT-ESCAPE",
            "obligation_id": "OBL-AUTH-001",
            "propagation_evidence_refs": ["impact://IMP-001/authorization-path"],
            "coverage_gap_evidence_refs": [
                "coverage-gap://DSP-MUT-ESCAPE/current-cases"
            ],
        }
    ]
    _write(path, policy)


def executor_permission_conflict(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["review_state"]["reviewers"][2]["decision"] = "reject"
    policy["review_state"]["final_verdict"] = "reject"
    policy["review_state"]["executor_allowed"] = True
    _write(path, policy)


def remove_exception_permission_categories(test_dir: Path) -> None:
    policy_path = test_dir / "测试策略.json"
    policy = _load(policy_path)
    policy["required_categories"] = ["normal", "boundary"]
    for case in policy["candidate_cases"]:
        case["categories"] = [
            value
            for value in case.get("categories", [])
            if value not in {"exception", "permission"}
        ]
    _write(policy_path, policy)

    evidence_path = test_dir / "执行证据.json"
    execution = _load(evidence_path)
    execution["category_results"] = [
        item
        for item in execution["category_results"]
        if item["category"] not in {"exception", "permission"}
    ]
    _write(evidence_path, execution)


def reuse_cross_interface_evidence(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    by_case = {item["case_id"]: item for item in execution["requests"]}
    by_case["API-002"]["evidence_ref"] = by_case["API-001"]["evidence_ref"]
    _write(path, execution)


def failed_activity_self_reports_pass(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["activities"][0]["exit_code"] = 1
    execution["activities"][0]["status"] = "passed"
    _write(path, execution)


def failed_activity_release_pass(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["activities"][0]["exit_code"] = 1
    execution["activities"][0]["status"] = "failed"
    execution["release_decision"] = "pass"
    _write(path, execution)


def empty_machine_artifacts(test_dir: Path) -> None:
    for filename in ("代码影响分析.json", "测试策略.json", "执行证据.json"):
        _write(test_dir / filename, {})


def remove_assertions(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["assertions"] = []
    _write(path, execution)


def fail_assertion(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    assertion = execution["assertions"][0]
    assertion["actual"] = "500"
    assertion["passed"] = False
    _write(path, execution)


def malformed_request(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["requests"][0].update(
        {"method": "", "target": "", "status": {"forged": 201}, "passed": True}
    )
    _write(path, execution)


def add_unmapped_changed_path(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    impact["analysis_baseline"]["changed_paths"].append("api/unmapped.go")
    _write(path, impact)


def unbind_request_evidence(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["requests"][0]["evidence_ref"] = "fake://same#alias"
    _write(path, execution)


def conflict_non_status_assertion(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["assertions"][0].update(
        {
            "type": "equals",
            "expected": {"ok": True},
            "actual": {"ok": False},
            "passed": True,
        }
    )
    _write(path, execution)


def conflict_db_check(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["db_checks"][0].update(
        {"expected": "1 row", "actual": "0 rows", "passed": True}
    )
    _write(path, execution)


def invalid_numeric_status(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["requests"][0]["status"] = 999
    execution["assertions"][0]["expected"] = "999"
    execution["assertions"][0]["actual"] = "999"
    _write(path, execution)


def typed_equality_conflict(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["assertions"][0].update(
        {"type": "equals", "expected": 1, "actual": True, "passed": True}
    )
    _write(path, execution)


def typed_db_check_conflict(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["db_checks"][0].update(
        {"expected": 1, "actual": True, "passed": True}
    )
    _write(path, execution)


def invalid_string_status(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["requests"][0]["status"] = "999"
    execution["assertions"][0]["expected"] = "999"
    execution["assertions"][0]["actual"] = "999"
    _write(path, execution)


def duplicate_obligation_result(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    duplicate = dict(execution["obligation_results"][0])
    duplicate["status"] = "failed"
    execution["obligation_results"].insert(0, duplicate)
    _write(path, execution)


def duplicate_interaction_result(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    duplicate = dict(execution["interaction_results"][0])
    duplicate["status"] = "failed"
    execution["interaction_results"].insert(0, duplicate)
    _write(path, execution)


def mismatch_interaction_type(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["interaction_results"][0]["target_type"] = "decision_rule"
    _write(path, execution)


def assertion_unknown_case(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["assertions"].append(
        {
            "id": "ASSERT-UNKNOWN",
            "case_id": "CASE-UNKNOWN",
            "type": "body_contains",
            "expected": "user",
            "actual": "user created",
            "passed": True,
            "evidence_ref": "assertion://ASSERT-UNKNOWN",
        }
    )
    _write(path, execution)


def db_unknown_case(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["db_checks"].append(
        {
            "id": "DB-UNKNOWN",
            "case_id": "CASE-UNKNOWN",
            "expected": "1 row",
            "actual": "1 row",
            "passed": True,
            "evidence_ref": "db-check://DB-UNKNOWN",
        }
    )
    execution["efficiency_metrics"]["db_operations"] += 1
    _write(path, execution)


def duplicate_request(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    request = dict(execution["requests"][0])
    request.update(
        {
            "status": 500,
            "passed": True,
            "evidence_ref": "request://API-001/retry",
        }
    )
    execution["requests"].append(request)
    execution["efficiency_metrics"]["http_requests"] += 1
    _write(path, execution)


def malformed_obligation_result(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["obligation_results"].append({"garbage": True})
    _write(path, execution)


OPERATORS: dict[str, Callable[[Path], None]] = {
    "noop": noop,
    "remove_required_interaction_coverage": remove_required_interaction_coverage,
    "forge_coverage_proof": forge_coverage_proof,
    "self_bootstrap_required_rule": self_bootstrap_required_rule,
    "remove_exclusion_evidence": remove_exclusion_evidence,
    "hard_trigger_downgrade": hard_trigger_downgrade,
    "remove_discovery_plane": remove_discovery_plane,
    "remove_impact_candidate": remove_impact_candidate,
    "shrink_required_test_ring": shrink_required_test_ring,
    "leave_critical_frontier_unresolved": leave_critical_frontier_unresolved,
    "promote_candidate_without_basis": promote_candidate_without_basis,
    "stale_scope": stale_scope,
    "runtime_impact_without_expansion": runtime_impact_without_expansion,
    "tamper_report_counts": tamper_report_counts,
    "failed_campaign_release_pass": failed_campaign_release_pass,
    "remove_deep_required_field": remove_deep_required_field,
    "blocked_role_final_pass": blocked_role_final_pass,
    "unfreeze_review_discovery": unfreeze_review_discovery,
    "reopen_review_after_freeze": reopen_review_after_freeze,
    "reuse_frozen_obligation_for_escape": reuse_frozen_obligation_for_escape,
    "executor_permission_conflict": executor_permission_conflict,
    "remove_exception_permission_categories": remove_exception_permission_categories,
    "reuse_cross_interface_evidence": reuse_cross_interface_evidence,
    "failed_activity_self_reports_pass": failed_activity_self_reports_pass,
    "failed_activity_release_pass": failed_activity_release_pass,
    "empty_machine_artifacts": empty_machine_artifacts,
    "remove_assertions": remove_assertions,
    "fail_assertion": fail_assertion,
    "malformed_request": malformed_request,
    "add_unmapped_changed_path": add_unmapped_changed_path,
    "unbind_request_evidence": unbind_request_evidence,
    "conflict_non_status_assertion": conflict_non_status_assertion,
    "conflict_db_check": conflict_db_check,
    "invalid_numeric_status": invalid_numeric_status,
    "typed_equality_conflict": typed_equality_conflict,
    "typed_db_check_conflict": typed_db_check_conflict,
    "invalid_string_status": invalid_string_status,
    "duplicate_obligation_result": duplicate_obligation_result,
    "duplicate_interaction_result": duplicate_interaction_result,
    "mismatch_interaction_type": mismatch_interaction_type,
    "assertion_unknown_case": assertion_unknown_case,
    "db_unknown_case": db_unknown_case,
    "duplicate_request": duplicate_request,
    "malformed_obligation_result": malformed_obligation_result,
}


def apply_mutation(test_dir: Path, operator: str) -> None:
    mutation = OPERATORS.get(operator)
    if mutation is None:
        raise ValueError(f"未知 benchmark mutation operator: {operator}")
    mutation(test_dir)
