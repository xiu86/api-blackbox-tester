"""Constraint-combination semantic rules."""
from __future__ import annotations

import sys
from pathlib import Path

from lib.combination_model import (
    assignment_satisfies,
    assignment_signature,
    derive_group_target_signatures,
    parse_model,
)
from lib.machine_artifacts import load_json, unique_ids, validate_evidence_ref
from lib.semantic_rules.grounded_targets import (
    case_grounded_target_ids,
    derive_required_targets,
    validate_required_rule_grounding,
)


CRITICAL_TRIGGERS = {"money_asset", "schema_migration", "global_permission", "breaking_public_contract"}
INVALID_LEVEL_CLASSES = {"business_invalid", "format_invalid", "security"}


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    policy = load_json(test_dir, "测试策略.json", errors)
    if not policy:
        return errors
    if "combination_strategy" in policy:
        errors.append("接口级全局 combination_strategy 已废弃，必须使用 combination_model.interaction_groups")
    model = parse_model(policy, errors)
    if model is None:
        return errors
    grounded_targets = derive_required_targets(policy, errors)
    validate_required_rule_grounding(policy, grounded_targets, errors)

    declared_by_group: dict[str, set[tuple[tuple[str, str], ...]]] = {}
    for interaction_id, interaction in model.interactions.items():
        group_id = str(interaction.get("group_id", ""))
        declared_by_group.setdefault(group_id, set()).add(assignment_signature(interaction.get("assignments", {})))

    tier_text = str(policy.get("policy_tier", "T0"))
    tier_strength = int(tier_text[1:]) if len(tier_text) == 2 and tier_text[0] == "T" and tier_text[1].isdigit() else 0
    for group_id, group in model.groups.items():
        if group.get("required") is not True:
            continue
        strategy = group.get("strategy")
        strength = group.get("strength")
        if strategy != "decision-table" and isinstance(strength, int) and strength > tier_strength:
            errors.append(f"交互强度超过策略等级: {group_id} strength={strength} tier={tier_text}")
        if strategy == "full-cartesian" and tier_strength < 4:
            errors.append(f"full-cartesian 交互组必须使用 T4: {group_id}")
        expected = derive_group_target_signatures(model, group, errors)
        if strategy != "decision-table":
            missing = expected - declared_by_group.get(group_id, set())
            for signature in sorted(missing):
                errors.append(f"交互组缺少必测有效交互: {group_id} {dict(signature)}")
        if strategy == "full-cartesian":
            triggers = set(policy.get("hard_triggers", []))
            if not (triggers & CRITICAL_TRIGGERS):
                errors.append(f"full-cartesian 交互组缺少关键硬触发器: {group_id}")

    for excluded_id, excluded in model.excluded.items():
        constraint_id = str(excluded.get("constraint_id", ""))
        evidence_ref = excluded.get("evidence_ref")
        if constraint_id not in model.constraints or not str(evidence_ref or "").strip():
            errors.append(f"排除交互缺少约束或证据: {excluded_id}")
            continue
        ref_error = validate_evidence_ref(test_dir, evidence_ref)
        if ref_error:
            errors.append(f"排除交互 {excluded_id} {ref_error}")
        assignments = excluded.get("assignments", {})
        if assignment_satisfies(assignments, [model.constraints[constraint_id]]):
            errors.append(f"排除交互没有被引用约束排除: {excluded_id}")

    cases = unique_ids(policy.get("candidate_cases"), "candidate_cases", errors)
    selected = {case_id: case for case_id, case in cases.items() if case.get("selected") is True}
    covered_interactions: set[str] = set()
    covered_rules: set[str] = set()
    for case_id, case in cases.items():
        assignments = case.get("factor_levels", {})
        case_targets = case_grounded_target_ids(case, grounded_targets, errors)
        if not isinstance(assignments, dict):
            errors.append(f"用例 factor_levels 必须是对象: {case_id}")
            assignments = {}
        for factor_id, level_id in assignments.items():
            if factor_id not in model.factor_levels or level_id not in model.factor_levels[factor_id]:
                errors.append(f"用例引用未知 factor-level: {case_id} {factor_id}={level_id}")
        if not assignment_satisfies(assignments, list(model.constraints.values())):
            errors.append(f"用例违反组合约束: {case_id}")
        declared_interactions = case.get("interaction_ids", [])
        declared_rules = case.get("decision_rule_ids", [])
        if not isinstance(declared_interactions, list) or not isinstance(declared_rules, list):
            errors.append(f"用例 interaction_ids/decision_rule_ids 必须是数组: {case_id}")
            continue
        for interaction_id in declared_interactions:
            interaction = model.interactions.get(str(interaction_id))
            if not interaction:
                errors.append(f"用例引用未知交互: {case_id} {interaction_id}")
                continue
            required_assignment = interaction.get("assignments", {})
            if not all(assignments.get(key) == value for key, value in required_assignment.items()):
                errors.append(f"用例声明交互但 assignment 不匹配: {case_id} {interaction_id}")
            elif case.get("selected") is True:
                covered_interactions.add(str(interaction_id))
        for rule_id in declared_rules:
            rule = model.decision_rules.get(str(rule_id))
            if not rule:
                errors.append(f"用例引用未知决策规则: {case_id} {rule_id}")
                continue
            when = rule.get("when", {})
            if not all(assignments.get(key) == value for key, value in when.items()):
                errors.append(f"用例声明决策规则但条件不匹配: {case_id} {rule_id}")
            elif (
                rule.get("required") is True
                and str(rule.get("target_id", "")) not in case_targets
            ):
                errors.append(
                    "用例声明决策规则但未覆盖其落地目标: "
                    f"{case_id} {rule_id} {rule.get('target_id')}"
                )
            elif case.get("selected") is True:
                covered_rules.add(str(rule_id))
        cost = case.get("estimated_cost")
        if not isinstance(cost, int) or cost < 0:
            errors.append(f"用例 estimated_cost 必须是非负整数: {case_id}")
        invalid_assignments = []
        for factor_id, level_id in assignments.items():
            level = model.levels.get(str(level_id), {})
            if level.get("class") in INVALID_LEVEL_CLASSES:
                invalid_assignments.append(f"{factor_id}:{level_id}")
        primary_fault = str(case.get("primary_fault", "")).strip()
        if len(invalid_assignments) == 1 and primary_fault != invalid_assignments[0]:
            errors.append(f"负向用例 primary_fault 与唯一无效 level 不一致: {case_id}")
        if len(invalid_assignments) > 1 and not str(case.get("multi_fault_reason", "")).strip():
            errors.append(f"多故障用例缺少安全或错误优先级依据: {case_id}")

    required_interactions = {
        item_id for item_id, item in model.interactions.items() if item.get("required") is True
    }
    required_rules = {item_id for item_id, item in model.decision_rules.items() if item.get("required") is True}
    for interaction_id in sorted(required_interactions - covered_interactions):
        errors.append(f"必测有效交互未被选中用例覆盖: {interaction_id}")
    for rule_id in sorted(required_rules - covered_rules):
        errors.append(f"必测决策规则未被选中用例覆盖: {rule_id}")

    actual_proof = {
        "required_interactions": len(required_interactions),
        "covered_interactions": len(required_interactions & covered_interactions),
        "required_decision_rules": len(required_rules),
        "covered_decision_rules": len(required_rules & covered_rules),
        "excluded_interactions": len(model.excluded),
        "uncovered_ids": sorted((required_interactions - covered_interactions) | (required_rules - covered_rules)),
    }
    if model.coverage_proof != actual_proof:
        errors.append(f"coverage_proof 与实际覆盖不一致: expected={actual_proof} actual={model.coverage_proof}")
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
