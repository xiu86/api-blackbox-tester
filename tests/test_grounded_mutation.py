from __future__ import annotations

import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from lib.benchmark_mutations import apply_mutation  # noqa: E402
from lib.semantic_rules.combination_coverage import validate  # noqa: E402


def test_self_bootstrapped_required_rule_mutation_is_rejected(
    tmp_path: Path,
) -> None:
    fixture = tmp_path / "fixture"
    shutil.copytree(ROOT / "tests" / "fixtures" / "pass_full", fixture)

    apply_mutation(fixture, "self_bootstrap_required_rule")
    errors = validate(fixture)

    assert any(
        "同一落地目标绑定多条必测决策规则" in error for error in errors
    )
