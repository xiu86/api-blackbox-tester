#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import load_json


REQUIRED_ROLES = {
    "business_coverage_reviewer",
    "code_impact_reviewer",
    "security_evidence_reviewer",
}
TERMINAL_DISPUTE_STATES = {"supports_report", "overturns_report", "unresolved"}


def validate(test_dir: Path) -> list[str]:
    load_errors: list[str] = []
    policy = load_json(test_dir, "测试策略.json", load_errors)
    errors = [f"[REVIEW-SOURCE] {error}" for error in load_errors]
    if not policy:
        return errors

    state = policy.get("review_state")
    if not isinstance(state, dict):
        return errors + ["[REVIEW-STATE] 测试策略缺少 review_state"]

    reviewers = [item for item in state.get("reviewers", []) if isinstance(item, dict)]
    roles = [str(item.get("role", "")) for item in reviewers]
    if set(roles) != REQUIRED_ROLES or len(roles) != len(REQUIRED_ROLES):
        errors.append(
            "[REVIEW-RESPONSIBILITIES] T0-T4 都必须且只能包含业务与测试覆盖、"
            f"代码影响、安全与结果证据三类评审职责: {sorted(REQUIRED_ROLES)}"
        )
    agent_ids = [str(item.get("agent_id", "")) for item in reviewers]
    context_ids = [str(item.get("context_id", "")) for item in reviewers]
    if len(set(agent_ids)) != len(agent_ids) or any(not value for value in agent_ids):
        errors.append("[REVIEW-AUDIT-LABEL] 三条评审记录必须使用不同 agent_id")
    if len(set(context_ids)) != len(context_ids) or any(not value for value in context_ids):
        errors.append("[REVIEW-AUDIT-LABEL] 三条评审记录必须使用不同 context_id")

    final_verdict = state.get("final_verdict")
    decisions = {str(item.get("role", "")): item.get("decision") for item in reviewers}
    if final_verdict == "pass":
        blocking = sorted(role for role, decision in decisions.items() if decision != "pass")
        if blocking:
            errors.append(
                f"[REVIEW-ROLE-BLOCK] 存在未通过角色时最终结论不得 PASS: {blocking}"
            )
    if any(decision == "reject" for decision in decisions.values()):
        derived_verdict = "reject"
    elif any(decision == "needs_evidence" for decision in decisions.values()):
        derived_verdict = "insufficient_evidence"
    else:
        derived_verdict = "pass"
    if set(decisions) == REQUIRED_ROLES and derived_verdict != final_verdict:
        errors.append(
            "[REVIEW-VERDICT-CONFLICT] 最终结论与三类职责结果不一致: "
            f"derived={derived_verdict} final={final_verdict}"
        )

    dispute_ids: set[str] = set()
    disputes = [item for item in state.get("disputes", []) if isinstance(item, dict)]
    for dispute in disputes:
        dispute_id = str(dispute.get("id", ""))
        if not dispute_id or dispute_id in dispute_ids:
            errors.append(f"[REVIEW-DISPUTE-ID] 争议 ID 缺失或重复: {dispute_id}")
        dispute_ids.add(dispute_id)
        status = str(dispute.get("status", ""))
        if status not in TERMINAL_DISPUTE_STATES:
            errors.append(
                f"[REVIEW-DISPUTE-OPEN] 争议尚未证据闭合: {dispute_id} {status}"
            )
        if final_verdict == "pass" and status != "supports_report":
            errors.append(
                f"[REVIEW-DISPUTE-BLOCK] 非支持报告的争议不得形成 PASS: {dispute_id} {status}"
            )

    expected_executor_allowed = final_verdict == "pass"
    if state.get("executor_allowed") is not expected_executor_allowed:
        errors.append(
            "[REVIEW-EXECUTOR-CONFLICT] executor_allowed 与最终评审结论冲突: "
            f"final={final_verdict} executor_allowed={state.get('executor_allowed')}"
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
