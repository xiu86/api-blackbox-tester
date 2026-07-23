#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import (
    load_json,
    validate_contract as validate_schema,
    validate_evidence_ref,
)


ARTIFACTS = (
    ("代码影响分析.json", "impact_analysis.schema.json"),
    ("测试策略.json", "test_policy.schema.json"),
    ("执行证据.json", "execution_evidence.schema.json"),
)
HUMAN_VIEWS = ("测试方案.md", "测试报告.md")


def _validate_evidence_references(
    test_dir: Path,
    value: object,
    path: str,
    errors: list[str],
) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            if key == "evidence_ref":
                ref_error = validate_evidence_ref(test_dir, child)
                if ref_error:
                    errors.append(f"[CONTRACT-EVIDENCE-REF] {child_path}: {ref_error}")
            elif key == "evidence_refs" and isinstance(child, list):
                for index, reference in enumerate(child):
                    ref_error = validate_evidence_ref(test_dir, reference)
                    if ref_error:
                        errors.append(
                            f"[CONTRACT-EVIDENCE-REF] {child_path}[{index}]: {ref_error}"
                        )
            _validate_evidence_references(test_dir, child, child_path, errors)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _validate_evidence_references(test_dir, child, f"{path}[{index}]", errors)


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    for filename in HUMAN_VIEWS:
        if not (test_dir / filename).is_file():
            errors.append(f"[CONTRACT-HUMAN-VIEW] 缺少人类阅读视图: {filename}")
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
        _validate_evidence_references(test_dir, value, filename, errors)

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
