from __future__ import annotations

import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "scripts" / "generate_combinations.py"
BASE_POLICY = json.loads(
    (ROOT / "tests" / "fixtures" / "pass_full" / "测试策略.json").read_text(
        encoding="utf-8"
    )
)


def run_generator(policy: dict, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    policy_path = tmp_path / "policy.json"
    policy_path.write_text(
        json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return subprocess.run(
        [sys.executable, str(GENERATOR), "--policy", str(policy_path)],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def policy_with_two_four_combination_groups(limit: int) -> dict:
    policy = deepcopy(BASE_POLICY)
    model = policy["combination_model"]
    second_group = deepcopy(model["interaction_groups"][0])
    second_group["id"] = "GROUP-CREATE-IDENTITY-SECOND"
    model["interaction_groups"].append(second_group)
    model["max_search_combinations"] = limit
    return policy


def test_generator_rejects_cumulative_search_above_global_limit(
    tmp_path: Path,
) -> None:
    result = run_generator(policy_with_two_four_combination_groups(7), tmp_path)

    assert result.returncode != 0, result.stdout
    assert "[COMBINATION-GLOBAL-BUDGET]" in result.stdout


def test_generator_accepts_cumulative_search_at_global_limit(
    tmp_path: Path,
) -> None:
    result = run_generator(policy_with_two_four_combination_groups(8), tmp_path)

    assert result.returncode == 0, result.stdout
