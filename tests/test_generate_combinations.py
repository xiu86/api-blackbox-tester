from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from generate_combinations import generate_minimal_assignments  # noqa: E402


def test_generator_rejects_duplicate_required_rule_target() -> None:
    policy = json.loads(
        (ROOT / "tests" / "fixtures" / "pass_full" / "测试策略.json").read_text(
            encoding="utf-8"
        )
    )
    duplicate = deepcopy(policy["combination_model"]["decision_rules"][0])
    duplicate["id"] = "RULE-DUPLICATE-TARGET"
    policy["combination_model"]["decision_rules"].append(duplicate)

    result = generate_minimal_assignments(policy)

    assert result["cases"] == []
    assert any(
        "同一落地目标绑定多条必测决策规则" in error
        for error in result["errors"]
    )
