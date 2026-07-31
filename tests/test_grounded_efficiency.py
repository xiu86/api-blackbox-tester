from __future__ import annotations

import json
import shutil
import sys
from copy import deepcopy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from lib.semantic_rules.efficiency_metrics import validate  # noqa: E402


def test_valueless_count_ignores_unique_rule_and_interaction_ids(
    tmp_path: Path,
) -> None:
    fixture = tmp_path / "fixture"
    shutil.copytree(ROOT / "tests" / "fixtures" / "pass_full", fixture)
    policy_path = fixture / "测试策略.json"
    execution_path = fixture / "执行证据.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    execution = json.loads(execution_path.read_text(encoding="utf-8"))

    original = next(
        case for case in policy["candidate_cases"] if case["id"] == "SEC-001"
    )
    duplicate = deepcopy(original)
    duplicate.update(
        {
            "id": "SEC-SELF-BOOTSTRAPPED",
            "fingerprint": "POST:/api/users:no-token-copy",
            "interaction_ids": ["INT-UNIQUE-COPY"],
            "decision_rule_ids": ["RULE-UNIQUE-COPY"],
            "redundancy_reason": "unique identifiers prove value",
        }
    )
    policy["candidate_cases"].append(duplicate)
    metrics = execution["efficiency_metrics"]
    metrics["candidate_cases"] = 5
    metrics["selected_cases"] = 5
    metrics["valueless_selected_cases"] = 2
    metrics["baseline_cases"] = 5
    metrics["test_reduction_rate"] = 0.0
    execution["release_decision"] = "reject"
    policy_path.write_text(
        json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    execution_path.write_text(
        json.dumps(execution, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    errors = validate(fixture)

    assert errors == []
