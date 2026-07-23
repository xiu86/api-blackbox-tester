from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, product
from typing import Any


LEVEL_CLASSES = {"valid", "boundary", "business_invalid", "format_invalid", "security", "inactive"}
GROUP_STRATEGIES = {"one-wise", "pairwise", "three-wise", "decision-table", "full-cartesian"}
RISK_WEIGHT = {"low": 1, "medium": 2, "high": 3, "critical": 4}


@dataclass
class CombinationModel:
    factors: dict[str, dict[str, Any]]
    levels: dict[str, dict[str, Any]]
    factor_levels: dict[str, set[str]]
    constraints: dict[str, dict[str, Any]]
    groups: dict[str, dict[str, Any]]
    interactions: dict[str, dict[str, Any]]
    decision_rules: dict[str, dict[str, Any]]
    excluded: dict[str, dict[str, Any]]
    coverage_proof: dict[str, Any]
    max_search_combinations: int


def _objects_by_id(items: Any, label: str, errors: list[str]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    if not isinstance(items, list):
        errors.append(f"{label} 必须是数组")
        return result
    for item in items:
        if not isinstance(item, dict):
            errors.append(f"{label} 包含非对象元素")
            continue
        item_id = str(item.get("id", "")).strip()
        if not item_id:
            errors.append(f"{label} 存在缺少 id 的元素")
        elif item_id in result:
            errors.append(f"{label} 存在重复 id: {item_id}")
        else:
            result[item_id] = item
    return result


def _validate_assignments(
    assignments: Any,
    label: str,
    factor_levels: dict[str, set[str]],
    errors: list[str],
) -> dict[str, str]:
    if not isinstance(assignments, dict) or not assignments:
        errors.append(f"{label} assignments 必须是非空对象")
        return {}
    result: dict[str, str] = {}
    for factor_id, level_id in assignments.items():
        factor_id = str(factor_id)
        level_id = str(level_id)
        if factor_id not in factor_levels:
            errors.append(f"{label} 引用未知 factor: {factor_id}")
        elif level_id not in factor_levels[factor_id]:
            errors.append(f"{label} 引用不属于 factor 的 level: {factor_id}={level_id}")
        else:
            result[factor_id] = level_id
    return result


def parse_model(policy: dict[str, Any], errors: list[str]) -> CombinationModel | None:
    raw = policy.get("combination_model")
    if not isinstance(raw, dict):
        errors.append("测试策略缺少 combination_model")
        return None

    factors = _objects_by_id(raw.get("factors"), "factors", errors)
    levels: dict[str, dict[str, Any]] = {}
    factor_levels: dict[str, set[str]] = {}
    for factor_id, factor in factors.items():
        parameter = str(factor.get("parameter", "")).strip()
        source = str(factor.get("source", "")).strip()
        if not parameter or not source:
            errors.append(f"factor 缺少 parameter/source: {factor_id}")
        factor_levels[factor_id] = set()
        raw_levels = factor.get("levels")
        if not isinstance(raw_levels, list) or not raw_levels:
            errors.append(f"factor 缺少语义 level: {factor_id}")
            continue
        for level in raw_levels:
            if not isinstance(level, dict):
                errors.append(f"factor level 必须是对象: {factor_id}")
                continue
            level_id = str(level.get("id", "")).strip()
            level_class = str(level.get("class", "")).strip()
            if not level_id:
                errors.append(f"factor level 缺少 id: {factor_id}")
            elif level_id in levels:
                errors.append(f"factor level id 重复: {level_id}")
            else:
                if level_class not in LEVEL_CLASSES:
                    errors.append(f"factor level class 非法: {level_id} {level_class}")
                levels[level_id] = level
                factor_levels[factor_id].add(level_id)

    constraints = _objects_by_id(raw.get("constraints"), "constraints", errors)
    for constraint_id, constraint in constraints.items():
        constraint_type = str(constraint.get("type", ""))
        if constraint_type not in {"forbidden", "requires"}:
            errors.append(f"constraint type 非法: {constraint_id} {constraint_type}")
        if not str(constraint.get("reason", "")).strip():
            errors.append(f"constraint 缺少 reason: {constraint_id}")
        if constraint_type == "forbidden":
            _validate_assignments(constraint.get("assignments"), f"constraint {constraint_id}", factor_levels, errors)
        elif constraint_type == "requires":
            _validate_assignments(constraint.get("when"), f"constraint {constraint_id} when", factor_levels, errors)
            _validate_assignments(constraint.get("then"), f"constraint {constraint_id} then", factor_levels, errors)

    groups = _objects_by_id(raw.get("interaction_groups"), "interaction_groups", errors)
    for group_id, group in groups.items():
        factor_ids = group.get("factor_ids")
        if not isinstance(factor_ids, list) or not factor_ids:
            errors.append(f"交互组缺少 factor_ids: {group_id}")
            continue
        if len(set(factor_ids)) != len(factor_ids):
            errors.append(f"交互组 factor_ids 重复: {group_id}")
        for factor_id in factor_ids:
            if factor_id not in factors:
                errors.append(f"交互组引用未知 factor: {group_id} {factor_id}")
        strategy = str(group.get("strategy", ""))
        strength = group.get("strength")
        if strategy not in GROUP_STRATEGIES:
            errors.append(f"交互组策略非法: {group_id} {strategy}")
        expected_strength = {"one-wise": 1, "pairwise": 2, "three-wise": 3}.get(strategy)
        if expected_strength and strength != expected_strength:
            errors.append(f"交互组强度与策略不一致: {group_id}")
        if strategy == "full-cartesian" and strength != len(factor_ids):
            errors.append(f"full-cartesian 强度必须等于组内 factor 数: {group_id}")
        if strategy == "decision-table" and strength not in {0, None}:
            errors.append(f"decision-table 不得声明组合强度: {group_id}")
        if not str(group.get("reason", "")).strip():
            errors.append(f"交互组缺少风险依据: {group_id}")

    interactions = _objects_by_id(raw.get("required_interactions"), "required_interactions", errors)
    for interaction_id, interaction in interactions.items():
        group_id = str(interaction.get("group_id", ""))
        if group_id not in groups:
            errors.append(f"交互引用未知 group: {interaction_id} {group_id}")
        assignments = _validate_assignments(
            interaction.get("assignments"), f"interaction {interaction_id}", factor_levels, errors
        )
        group_factors = set(groups.get(group_id, {}).get("factor_ids", []))
        if not set(assignments).issubset(group_factors):
            errors.append(f"交互 assignments 越出风险组: {interaction_id}")

    decision_rules = _objects_by_id(raw.get("decision_rules"), "decision_rules", errors)
    for rule_id, rule in decision_rules.items():
        group_id = str(rule.get("group_id", ""))
        if group_id not in groups:
            errors.append(f"决策规则引用未知 group: {rule_id} {group_id}")
        _validate_assignments(rule.get("when"), f"decision rule {rule_id}", factor_levels, errors)
        assertion_ids = rule.get("assertion_ids")
        db_check_ids = rule.get("db_check_ids")
        if not isinstance(assertion_ids, list) or not isinstance(db_check_ids, list):
            errors.append(f"决策规则证据绑定必须是数组: {rule_id}")
        elif not assertion_ids and not db_check_ids:
            errors.append(f"决策规则缺少可复算证据绑定: {rule_id}")

    excluded = _objects_by_id(raw.get("excluded_interactions"), "excluded_interactions", errors)
    for excluded_id, item in excluded.items():
        group_id = str(item.get("group_id", ""))
        if group_id not in groups:
            errors.append(f"排除交互引用未知 group: {excluded_id} {group_id}")
        _validate_assignments(item.get("assignments"), f"excluded interaction {excluded_id}", factor_levels, errors)

    proof = raw.get("coverage_proof")
    if not isinstance(proof, dict):
        errors.append("combination_model 缺少 coverage_proof")
        proof = {}
    max_search = raw.get("max_search_combinations", 50000)
    if not isinstance(max_search, int) or max_search <= 0:
        errors.append("max_search_combinations 必须是正整数")
        max_search = 50000

    return CombinationModel(
        factors=factors,
        levels=levels,
        factor_levels=factor_levels,
        constraints=constraints,
        groups=groups,
        interactions=interactions,
        decision_rules=decision_rules,
        excluded=excluded,
        coverage_proof=proof,
        max_search_combinations=max_search,
    )


def assignment_satisfies(assignment: dict[str, str], constraints: list[dict[str, Any]]) -> bool:
    for constraint in constraints:
        constraint_type = constraint.get("type")
        if constraint_type == "forbidden":
            forbidden = constraint.get("assignments", {})
            if forbidden and all(assignment.get(key) == value for key, value in forbidden.items()):
                return False
        elif constraint_type == "requires":
            when = constraint.get("when", {})
            then = constraint.get("then", {})
            if when and all(assignment.get(key) == value for key, value in when.items()):
                if not all(assignment.get(key) == value for key, value in then.items()):
                    return False
    return True


def assignment_signature(assignments: dict[str, str]) -> tuple[tuple[str, str], ...]:
    return tuple(sorted((str(key), str(value)) for key, value in assignments.items()))


def group_search_size(model: CombinationModel, group: dict[str, Any]) -> int:
    search_size = 1
    for factor_id in group.get("factor_ids", []):
        search_size *= max(len(model.factor_levels.get(str(factor_id), set())), 1)
    return search_size


def validate_global_search_budget(
    model: CombinationModel, errors: list[str]
) -> bool:
    required_groups = [
        group for group in model.groups.values() if group.get("required") is True
    ]
    total = sum(group_search_size(model, group) for group in required_groups)
    if total > model.max_search_combinations:
        errors.append(
            "[COMBINATION-GLOBAL-BUDGET] 必需交互组累计搜索空间超过全局上限: "
            f"{total}>{model.max_search_combinations}"
        )
        return False
    return True


def valid_group_assignments(model: CombinationModel, group: dict[str, Any], errors: list[str]) -> list[dict[str, str]]:
    factor_ids = [str(value) for value in group.get("factor_ids", [])]
    level_lists = [sorted(model.factor_levels.get(factor_id, set())) for factor_id in factor_ids]
    relevant_constraints = []
    group_factors = set(factor_ids)
    for constraint in model.constraints.values():
        referenced = set(constraint.get("assignments", {})) | set(constraint.get("when", {})) | set(constraint.get("then", {}))
        if referenced and referenced.issubset(group_factors):
            relevant_constraints.append(constraint)
    assignments: list[dict[str, str]] = []
    for values in product(*level_lists):
        assignment = dict(zip(factor_ids, values))
        if assignment_satisfies(assignment, relevant_constraints):
            assignments.append(assignment)
    return assignments


def derive_group_target_signatures(
    model: CombinationModel, group: dict[str, Any], errors: list[str]
) -> set[tuple[tuple[str, str], ...]]:
    strategy = group.get("strategy")
    if strategy == "decision-table":
        return set()
    assignments = valid_group_assignments(model, group, errors)
    factor_ids = [str(value) for value in group.get("factor_ids", [])]
    if strategy == "full-cartesian":
        return {assignment_signature(item) for item in assignments}
    strength = int(group.get("strength", 1))
    if strength > len(factor_ids):
        errors.append(f"交互组强度超过 factor 数: {group.get('id')}")
        return set()
    targets: set[tuple[tuple[str, str], ...]] = set()
    for assignment in assignments:
        for factor_subset in combinations(factor_ids, strength):
            targets.add(assignment_signature({factor_id: assignment[factor_id] for factor_id in factor_subset}))
    return targets


def target_risk_weight(item: dict[str, Any]) -> int:
    return RISK_WEIGHT.get(str(item.get("risk", "low")), 1)
