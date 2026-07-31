from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from lib.semantic_rules.grounded_targets import (  # noqa: E402
    case_grounded_target_ids,
    derive_required_targets,
    validate_required_rule_grounding,
)


def base_policy() -> dict:
    return {
        "coverage_obligations": [
            {
                "id": "OBL-ANY",
                "impact_ids": ["IMP-A", "IMP-B"],
                "required": True,
                "coverage_mode": "any_impact",
                "reason": "共享实现只需代表性覆盖",
                "evidence_refs": ["analysis://shared-implementation"],
            },
            {
                "id": "OBL-EACH",
                "impact_ids": ["IMP-A", "IMP-B"],
                "required": True,
                "coverage_mode": "each_impact",
                "reason": "两个包装层有独立可观察合同",
                "evidence_refs": ["analysis://distinct-adapters"],
            },
        ],
        "combination_model": {"decision_rules": []},
    }


def test_derive_targets_respects_coverage_mode() -> None:
    errors: list[str] = []
    targets = derive_required_targets(base_policy(), errors)

    assert errors == []
    assert set(targets) == {
        "obligation:OBL-ANY",
        "obligation:OBL-EACH:impact:IMP-A",
        "obligation:OBL-EACH:impact:IMP-B",
    }


def test_case_targets_are_derived_from_obligation_and_impact() -> None:
    errors: list[str] = []
    targets = derive_required_targets(base_policy(), errors)
    case = {
        "id": "TC-A",
        "obligation_ids": ["OBL-ANY", "OBL-EACH"],
        "impact_ids": ["IMP-A"],
    }

    covered = case_grounded_target_ids(case, targets, errors)

    assert errors == []
    assert covered == {
        "obligation:OBL-ANY",
        "obligation:OBL-EACH:impact:IMP-A",
    }


def test_required_rules_cannot_share_one_grounded_target() -> None:
    policy = base_policy()
    policy["combination_model"]["decision_rules"] = [
        {
            "id": "RULE-ONE",
            "required": True,
            "target_id": "obligation:OBL-ANY",
            "evidence_refs": ["code://branch-one"],
        },
        {
            "id": "RULE-TWO",
            "required": True,
            "target_id": "obligation:OBL-ANY",
            "evidence_refs": ["code://branch-two"],
        },
    ]
    errors: list[str] = []
    targets = derive_required_targets(policy, errors)

    validate_required_rule_grounding(policy, targets, errors)

    assert any("同一落地目标绑定多条必测决策规则" in error for error in errors)


def test_required_rule_must_reference_existing_target() -> None:
    policy = base_policy()
    policy["combination_model"]["decision_rules"] = [
        {
            "id": "RULE-UNKNOWN",
            "required": True,
            "target_id": "obligation:OBL-MISSING",
            "evidence_refs": ["code://missing"],
        }
    ]
    errors: list[str] = []
    targets = derive_required_targets(policy, errors)

    validate_required_rule_grounding(policy, targets, errors)

    assert any("引用未知落地目标" in error for error in errors)


def test_malformed_combination_model_is_reported_without_crashing() -> None:
    policy = base_policy()
    policy["combination_model"] = []
    errors: list[str] = []
    targets = derive_required_targets(policy, errors)

    validate_required_rule_grounding(policy, targets, errors)

    assert "combination_model 必须是对象" in errors


def test_malformed_impact_ids_are_reported_without_crashing() -> None:
    policy = base_policy()
    policy["coverage_obligations"][0]["impact_ids"] = None
    errors: list[str] = []

    targets = derive_required_targets(policy, errors)

    assert "必测覆盖义务 impact_ids 必须是数组: OBL-ANY" in errors
    assert "obligation:OBL-ANY" not in targets
