from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from lib.semantic_rules.selection import validate  # noqa: E402


def test_real_shape_self_bootstrapped_fixture_is_rejected() -> None:
    fixture = ROOT / "tests" / "fixtures" / "fail_self_bootstrapped_decision_rules"

    errors = validate(fixture)

    assert sum("选中用例没有独有落地目标" in error for error in errors) == 2


def test_unique_rule_ids_cannot_make_duplicate_cases_necessary(tmp_path: Path) -> None:
    policy = {
        "coverage_obligations": [
            {
                "id": "OBL-AUTH",
                "impact_ids": ["IMP-SHARED"],
                "required": True,
                "coverage_mode": "any_impact",
            }
        ],
        "candidate_cases": [
            {
                "id": "SEC-ONE",
                "obligation_ids": ["OBL-AUTH"],
                "impact_ids": ["IMP-SHARED"],
                "interaction_ids": [],
                "decision_rule_ids": ["RULE-ONE"],
                "fingerprint": "POST:/shared:no-token-one",
                "selected": True,
                "redundancy_reason": "rule one is unique",
            },
            {
                "id": "SEC-TWO",
                "obligation_ids": ["OBL-AUTH"],
                "impact_ids": ["IMP-SHARED"],
                "interaction_ids": [],
                "decision_rule_ids": ["RULE-TWO"],
                "fingerprint": "POST:/shared:no-token-two",
                "selected": True,
                "redundancy_reason": "rule two is unique",
            },
        ],
        "excluded_cases": [],
    }
    (tmp_path / "测试策略.json").write_text(
        json.dumps(policy, ensure_ascii=False), encoding="utf-8"
    )

    errors = validate(tmp_path)

    assert any("选中用例没有独有落地目标" in error for error in errors)
