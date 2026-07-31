#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import load_json
from lib.semantic_rules.grounded_targets import derive_required_targets


REQUIRED_ROLES = {"evidence_auditor", "claim_falsifier", "independent_judge"}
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
            f"[REVIEW-ISOLATION] 必须且只能包含三名隔离评审角色: {sorted(REQUIRED_ROLES)}"
        )
    agent_ids = [str(item.get("agent_id", "")) for item in reviewers]
    context_ids = [str(item.get("context_id", "")) for item in reviewers]
    if len(set(agent_ids)) != len(agent_ids) or any(not value for value in agent_ids):
        errors.append("[REVIEW-ISOLATION] 三名评审必须使用不同 agent_id")
    if len(set(context_ids)) != len(context_ids) or any(not value for value in context_ids):
        errors.append("[REVIEW-ISOLATION] 三名评审必须使用不同 context_id")

    final_verdict = state.get("final_verdict")
    decisions = {str(item.get("role", "")): item.get("decision") for item in reviewers}
    if final_verdict == "pass":
        blocking = sorted(role for role, decision in decisions.items() if decision != "pass")
        if blocking:
            errors.append(
                f"[REVIEW-ROLE-BLOCK] 存在未通过角色时最终结论不得 PASS: {blocking}"
            )
    judge_decision = decisions.get("independent_judge")
    judge_final = {
        "pass": "pass",
        "reject": "reject",
        "needs_evidence": "insufficient_evidence",
    }.get(str(judge_decision))
    if judge_final and judge_final != final_verdict:
        errors.append(
            "[REVIEW-JUDGE-CONFLICT] 独立裁判结论与最终结论不一致: "
            f"judge={judge_decision} final={final_verdict}"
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

    convergence = state.get("convergence")
    if not isinstance(convergence, dict):
        errors.append("[REVIEW-CONVERGENCE] review_state 缺少 convergence")
    else:
        if convergence.get("discovery_closed") is not True:
            errors.append("[REVIEW-CONVERGENCE] 首次评审完成后必须冻结争议集合")

        frozen_values = convergence.get("frozen_dispute_ids", [])
        frozen_ids = {
            str(value) for value in frozen_values if isinstance(value, str) and value
        }
        if (
            not isinstance(frozen_values, list)
            or not frozen_values
            or len(frozen_ids) != len(frozen_values)
        ):
            errors.append("[REVIEW-CONVERGENCE] frozen_dispute_ids 必须是非空且唯一的 ID 列表")
        unknown_frozen = frozen_ids - dispute_ids
        if unknown_frozen:
            errors.append(
                "[REVIEW-CONVERGENCE] 冻结集合引用未知争议: "
                f"{sorted(unknown_frozen)}"
            )

        closure_round = convergence.get("closure_round")
        if type(closure_round) is not int or not 0 <= closure_round <= 1:
            errors.append("[REVIEW-CONVERGENCE] closure_round 只能为 0 或 1")
        replan_count = convergence.get("automatic_replan_count")
        if type(replan_count) is not int or not 0 <= replan_count <= 1:
            errors.append("[REVIEW-CONVERGENCE] automatic_replan_count 不得超过 1")

        required_obligations = {
            str(item.get("id"))
            for item in policy.get("coverage_obligations", [])
            if isinstance(item, dict) and item.get("required") is True
        }
        frozen_obligation_values = convergence.get("frozen_obligation_ids", [])
        frozen_obligation_ids = {
            str(value)
            for value in frozen_obligation_values
            if isinstance(value, str) and value
        }
        if (
            not isinstance(frozen_obligation_values, list)
            or not frozen_obligation_values
            or len(frozen_obligation_ids) != len(frozen_obligation_values)
        ):
            errors.append(
                "[REVIEW-CONVERGENCE] frozen_obligation_ids 必须是非空且唯一的 ID 列表"
            )
        removed_after_freeze = frozen_obligation_ids - required_obligations
        if removed_after_freeze:
            errors.append(
                "[REVIEW-CONVERGENCE] 冻结后的必测覆盖义务不得删除: "
                f"{sorted(removed_after_freeze)}"
            )

        frozen_target_values = convergence.get("frozen_target_ids", [])
        frozen_target_ids = {
            str(value)
            for value in frozen_target_values
            if isinstance(value, str) and value
        }
        if (
            not isinstance(frozen_target_values, list)
            or not frozen_target_values
            or len(frozen_target_ids) != len(frozen_target_values)
        ):
            errors.append(
                "[REVIEW-CONVERGENCE] frozen_target_ids 必须是非空且唯一的 ID 列表"
            )
        frozen_policy = {
            "coverage_obligations": [
                item
                for item in policy.get("coverage_obligations", [])
                if isinstance(item, dict)
                and str(item.get("id", "")) in frozen_obligation_ids
            ]
        }
        target_errors: list[str] = []
        expected_frozen_targets = set(
            derive_required_targets(frozen_policy, target_errors)
        )
        errors.extend(
            f"[REVIEW-CONVERGENCE] {error}" for error in target_errors
        )
        if frozen_target_ids != expected_frozen_targets:
            errors.append(
                "[REVIEW-CONVERGENCE] frozen_target_ids 与当前落地目标集合不一致: "
                f"expected={sorted(expected_frozen_targets)} "
                f"actual={sorted(frozen_target_ids)}"
            )

        critical_ids: set[str] = set()
        critical_obligation_ids: set[str] = set()
        critical_escapes = convergence.get("critical_escapes", [])
        if not isinstance(critical_escapes, list):
            errors.append("[REVIEW-CONVERGENCE] critical_escapes 必须是数组")
            critical_escapes = []
        for escape in critical_escapes:
            if not isinstance(escape, dict):
                errors.append("[REVIEW-CONVERGENCE] critical_escape 必须是对象")
                continue
            dispute_id = str(escape.get("dispute_id", ""))
            if not dispute_id or dispute_id in critical_ids:
                errors.append(
                    f"[REVIEW-CONVERGENCE] critical_escape 争议 ID 缺失或重复: {dispute_id}"
                )
            critical_ids.add(dispute_id)
            if dispute_id not in dispute_ids:
                errors.append(
                    "[REVIEW-CONVERGENCE] critical_escape 引用未知争议: "
                    f"{dispute_id or '<empty>'}"
                )
            obligation_id = str(escape.get("obligation_id", ""))
            if obligation_id not in required_obligations:
                errors.append(
                    "[REVIEW-CONVERGENCE] critical_escape 必须引用新增必测覆盖义务: "
                    f"{dispute_id} {obligation_id or '<empty>'}"
                )
            if obligation_id in frozen_obligation_ids:
                errors.append(
                    "[REVIEW-CONVERGENCE] critical_escape 不得复用冻结前已有义务: "
                    f"{dispute_id} {obligation_id}"
                )
            if not obligation_id or obligation_id in critical_obligation_ids:
                errors.append(
                    "[REVIEW-CONVERGENCE] critical_escape 覆盖义务 ID 缺失或重复: "
                    f"{obligation_id or '<empty>'}"
                )
            critical_obligation_ids.add(obligation_id)
            refs = escape.get("propagation_evidence_refs", [])
            if not isinstance(refs, list) or not refs or any(
                not isinstance(ref, str) or not ref.strip() for ref in refs
            ):
                errors.append(
                    "[REVIEW-CONVERGENCE] critical_escape 缺少真实传播证据: "
                    f"{dispute_id}"
                )
            gap_refs = escape.get("coverage_gap_evidence_refs", [])
            if not isinstance(gap_refs, list) or not gap_refs or any(
                not isinstance(ref, str) or not ref.strip() for ref in gap_refs
            ):
                errors.append(
                    "[REVIEW-CONVERGENCE] critical_escape 缺少现有用例覆盖缺口证据: "
                    f"{dispute_id}"
                )

        added_after_freeze = dispute_ids - frozen_ids
        if added_after_freeze != critical_ids:
            errors.append(
                "[REVIEW-CONVERGENCE] 冻结后新增争议必须且只能来自 critical_escape: "
                f"added={sorted(added_after_freeze)} critical={sorted(critical_ids)}"
            )
        added_obligations = required_obligations - frozen_obligation_ids
        if added_obligations != critical_obligation_ids:
            errors.append(
                "[REVIEW-CONVERGENCE] 冻结后新增必测义务必须且只能来自 critical_escape: "
                f"added={sorted(added_obligations)} "
                f"critical={sorted(critical_obligation_ids)}"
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
