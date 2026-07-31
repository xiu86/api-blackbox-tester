"""Deterministic grounded targets derived from coverage obligations."""
from __future__ import annotations

from collections import defaultdict
from typing import Any


GroundedTargets = dict[str, dict[str, Any]]


def derive_required_targets(policy: dict[str, Any], errors: list[str]) -> GroundedTargets:
    targets: GroundedTargets = {}
    obligations = policy.get("coverage_obligations", [])
    if not isinstance(obligations, list):
        errors.append("coverage_obligations 必须是数组")
        return targets

    for obligation in obligations:
        if not isinstance(obligation, dict) or obligation.get("required") is not True:
            continue
        obligation_id = str(obligation.get("id", "")).strip()
        impact_values = obligation.get("impact_ids", [])
        if not isinstance(impact_values, list):
            errors.append(
                f"必测覆盖义务 impact_ids 必须是数组: {obligation_id}"
            )
            continue
        impact_ids = {
            str(value).strip()
            for value in impact_values
            if str(value).strip()
        }
        coverage_mode = str(obligation.get("coverage_mode", "")).strip()
        if coverage_mode == "any_impact":
            target_id = f"obligation:{obligation_id}"
            targets[target_id] = {
                "obligation_id": obligation_id,
                "impact_id": None,
                "impact_ids": impact_ids,
            }
        elif coverage_mode == "each_impact":
            for impact_id in sorted(impact_ids):
                target_id = f"obligation:{obligation_id}:impact:{impact_id}"
                targets[target_id] = {
                    "obligation_id": obligation_id,
                    "impact_id": impact_id,
                    "impact_ids": {impact_id},
                }
        else:
            errors.append(f"必测覆盖义务 coverage_mode 无效: {obligation_id} {coverage_mode}")
    return targets


def case_grounded_target_ids(
    case: dict[str, Any], targets: GroundedTargets, errors: list[str]
) -> set[str]:
    obligation_values = case.get("obligation_ids", [])
    obligation_ids = {
        str(value).strip()
        for value in obligation_values
        if str(value).strip()
    } if isinstance(obligation_values, list) else set()
    impact_values = case.get("impact_ids", [])
    impact_ids = {
        str(value).strip()
        for value in impact_values
        if str(value).strip()
    } if isinstance(impact_values, list) else set()
    covered: set[str] = set()
    for target_id, target in targets.items():
        if target["obligation_id"] not in obligation_ids:
            continue
        if impact_ids & target["impact_ids"]:
            covered.add(target_id)
    return covered


def validate_required_rule_grounding(
    policy: dict[str, Any], targets: GroundedTargets, errors: list[str]
) -> None:
    model = policy.get("combination_model", {})
    if not isinstance(model, dict):
        errors.append("combination_model 必须是对象")
        return
    rules = model.get("decision_rules", [])
    if not isinstance(rules, list):
        return
    rules_by_target: dict[str, list[str]] = defaultdict(list)
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("required") is not True:
            continue
        rule_id = str(rule.get("id", "")).strip()
        target_id = str(rule.get("target_id", "")).strip()
        if target_id not in targets:
            errors.append(f"必测决策规则引用未知落地目标: {rule_id} {target_id}")
            continue
        rules_by_target[target_id].append(rule_id)
    for target_id, rule_ids in sorted(rules_by_target.items()):
        if len(rule_ids) > 1:
            errors.append(
                f"同一落地目标绑定多条必测决策规则: {target_id} {sorted(rule_ids)}"
            )
