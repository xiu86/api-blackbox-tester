#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from lib.combination_model import (
    assignment_signature,
    parse_model,
    target_risk_weight,
    valid_group_assignments,
)
from lib.semantic_rules.grounded_targets import (
    derive_required_targets,
    validate_required_rule_grounding,
)


def generate_minimal_assignments(policy: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    grounded_targets = derive_required_targets(policy, errors)
    validate_required_rule_grounding(policy, grounded_targets, errors)
    if errors:
        return {"cases": [], "uncovered_ids": [], "errors": errors}
    model = parse_model(policy, errors)
    if model is None:
        return {"cases": [], "uncovered_ids": [], "errors": errors}

    generated: list[dict[str, Any]] = []
    uncovered_global: set[str] = set()
    for group_id, group in sorted(model.groups.items()):
        if group.get("required") is not True:
            continue
        assignments = valid_group_assignments(model, group, errors)
        if errors:
            continue
        interactions = {
            item_id: item
            for item_id, item in model.interactions.items()
            if item.get("group_id") == group_id and item.get("required") is True
        }
        rules = {
            item_id: item
            for item_id, item in model.decision_rules.items()
            if item.get("group_id") == group_id and item.get("required") is True
        }
        universe = set(interactions) | set(rules)
        candidates: list[dict[str, Any]] = []
        for assignment in assignments:
            covered_interactions = [
                item_id
                for item_id, item in interactions.items()
                if all(assignment.get(key) == value for key, value in item.get("assignments", {}).items())
            ]
            covered_rules = [
                item_id
                for item_id, item in rules.items()
                if all(assignment.get(key) == value for key, value in item.get("when", {}).items())
            ]
            coverage = set(covered_interactions) | set(covered_rules)
            if coverage:
                candidates.append(
                    {
                        "factor_levels": assignment,
                        "interaction_ids": sorted(covered_interactions),
                        "decision_rule_ids": sorted(covered_rules),
                        "coverage": coverage,
                        "estimated_cost": 1,
                        "fingerprint": assignment_signature(assignment),
                    }
                )

        uncovered = set(universe)
        selected: list[dict[str, Any]] = []
        while uncovered:
            eligible = [item for item in candidates if item["coverage"] & uncovered]
            if not eligible:
                break
            eligible.sort(key=lambda item: item["fingerprint"])
            best = max(
                eligible,
                key=lambda item: (
                    sum(
                        target_risk_weight(interactions.get(target_id, {"risk": "high"}))
                        for target_id in item["coverage"] & uncovered
                    ),
                    -item["estimated_cost"],
                ),
            )
            selected.append(best)
            uncovered -= best["coverage"]
            candidates.remove(best)
        for index, item in enumerate(selected, start=1):
            generated.append(
                {
                    "id": f"GEN-{group_id}-{index:03d}",
                    "group_id": group_id,
                    "factor_levels": item["factor_levels"],
                    "interaction_ids": item["interaction_ids"],
                    "decision_rule_ids": item["decision_rule_ids"],
                    "estimated_cost": item["estimated_cost"],
                }
            )
        uncovered_global.update(uncovered)
    if uncovered_global:
        errors.append(f"无法生成覆盖全部必测目标的组合: {sorted(uncovered_global)}")
    return {"cases": generated, "uncovered_ids": sorted(uncovered_global), "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description="生成约束驱动的最小充分组合")
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    result = generate_minimal_assignments(policy)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
