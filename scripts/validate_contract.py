#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import load_json, validate_contract as validate_schema


ARTIFACTS = (
    ("代码影响分析.json", "impact_analysis.schema.json"),
    ("测试策略.json", "test_policy.schema.json"),
    ("执行证据.json", "execution_evidence.schema.json"),
)


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    facts: dict[str, dict] = {}
    for filename, schema_filename in ARTIFACTS:
        load_errors: list[str] = []
        value = load_json(test_dir, filename, load_errors)
        errors.extend(f"[CONTRACT-SOURCE] {error}" for error in load_errors)
        if load_errors:
            continue
        facts[filename] = value
        schema_errors: list[str] = []
        validate_schema(value, filename, schema_filename, schema_errors)
        errors.extend(f"[CONTRACT-SCHEMA] {error}" for error in schema_errors)

    if len(facts) == len(ARTIFACTS):
        versions = {filename: value.get("scope_version") for filename, value in facts.items()}
        if len(set(versions.values())) != 1:
            errors.append(f"[CONTRACT-SCOPE] 三份机器事实源 scope_version 不一致: {versions}")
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
