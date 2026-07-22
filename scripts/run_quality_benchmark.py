#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from lib.benchmark_mutations import apply_mutation


ROOT = Path(__file__).resolve().parents[1]
def _copy_fixture(source: Path, target: Path) -> None:
    shutil.copytree(source, target)


def _rate(numerator: int, denominator: int, empty: float = 0.0) -> float:
    return round(numerator / denominator, 4) if denominator else empty


def _run_validator(root: Path, fixture: Path) -> dict[str, Any]:
    started = time.perf_counter()
    process = subprocess.run(
        [sys.executable, str(root / "scripts" / "validate_all.py"), str(fixture)],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    failed_gates = re.findall(r"^([a-z_]+): FAIL$", process.stdout, flags=re.MULTILINE)
    return {
        "passed": process.returncode == 0,
        "returncode": process.returncode,
        "failed_gates": failed_gates,
        "duration_ms": round((time.perf_counter() - started) * 1000),
        "output": process.stdout,
    }


def _validate_manifest(manifest: dict[str, Any]) -> None:
    required = {"schema_version", "valid_samples", "mutations", "thresholds"}
    missing = required - set(manifest)
    if missing:
        raise ValueError(f"benchmark manifest 缺少字段: {sorted(missing)}")
    if manifest.get("schema_version") != 1:
        raise ValueError("benchmark manifest schema_version 必须为 1")
    ids: set[str] = set()
    for item in list(manifest.get("valid_samples", [])) + list(manifest.get("mutations", [])):
        item_id = str(item.get("id", ""))
        if not item_id or item_id in ids:
            raise ValueError(f"benchmark sample id 缺失或重复: {item_id}")
        ids.add(item_id)
        if item.get("equivalent") is True and not str(item.get("reason", "")).strip():
            raise ValueError(f"等价变异必须说明 reason: {item_id}")


def run_benchmark(manifest_path: Path, root: Path = ROOT) -> tuple[dict[str, Any], bool]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _validate_manifest(manifest)
    samples: list[dict[str, Any]] = []
    false_rejects = 0
    for sample in manifest["valid_samples"]:
        source = root / sample["fixture"]
        with tempfile.TemporaryDirectory(prefix="api-blackbox-benchmark-valid-") as temporary:
            fixture = Path(temporary) / "fixture"
            _copy_fixture(source, fixture)
            run = _run_validator(root, fixture)
        if not run["passed"]:
            false_rejects += 1
        samples.append(
            {
                "id": sample["id"],
                "kind": "valid",
                "passed": run["passed"],
                "failed_gates": run["failed_gates"],
                "duration_ms": run["duration_ms"],
            }
        )

    non_equivalent = [item for item in manifest["mutations"] if item.get("equivalent") is not True]
    equivalent_count = len(manifest["mutations"]) - len(non_equivalent)
    killed = 0
    survived = 0
    critical_mutations = 0
    critical_survived = 0
    for mutation in manifest["mutations"]:
        base = root / mutation["base_fixture"]
        with tempfile.TemporaryDirectory(prefix="api-blackbox-benchmark-") as temporary:
            fixture = Path(temporary) / "fixture"
            _copy_fixture(base, fixture)
            apply_mutation(fixture, str(mutation["operator"]))
            run = _run_validator(root, fixture)
        equivalent = mutation.get("equivalent") is True
        mutation_killed = not run["passed"]
        if not equivalent:
            if mutation.get("critical") is True:
                critical_mutations += 1
            if mutation_killed:
                killed += 1
            else:
                survived += 1
                if mutation.get("critical") is True:
                    critical_survived += 1
        samples.append(
            {
                "id": mutation["id"],
                "kind": "mutation",
                "operator": mutation["operator"],
                "critical": mutation.get("critical") is True,
                "equivalent": equivalent,
                "killed": mutation_killed,
                "failed_gates": run["failed_gates"],
                "duration_ms": run["duration_ms"],
            }
        )

    valid_total = len(manifest["valid_samples"])
    metrics = {
        "valid_total": valid_total,
        "false_rejects": false_rejects,
        "false_reject_rate": _rate(false_rejects, valid_total),
        "mutations_total": len(non_equivalent),
        "equivalent_mutations": equivalent_count,
        "killed": killed,
        "survived": survived,
        "mutation_score": _rate(killed, len(non_equivalent), empty=1.0),
        "critical_mutations": critical_mutations,
        "critical_survived": critical_survived,
        "critical_escape_rate": _rate(critical_survived, critical_mutations),
    }
    thresholds = manifest["thresholds"]
    failures: list[str] = []
    if metrics["mutation_score"] < thresholds["minimum_mutation_score"]:
        failures.append(
            f"mutation_score {metrics['mutation_score']} < {thresholds['minimum_mutation_score']}"
        )
    if metrics["false_reject_rate"] > thresholds["maximum_false_reject_rate"]:
        failures.append(
            f"false_reject_rate {metrics['false_reject_rate']} > {thresholds['maximum_false_reject_rate']}"
        )
    if metrics["critical_escape_rate"] > thresholds["maximum_critical_escape_rate"]:
        failures.append(
            f"critical_escape_rate {metrics['critical_escape_rate']} > {thresholds['maximum_critical_escape_rate']}"
        )
    result = {
        "schema_version": 1,
        "manifest": str(manifest_path),
        "metrics": metrics,
        "threshold_failures": failures,
        "samples": samples,
    }
    return result, not failures


def main() -> int:
    parser = argparse.ArgumentParser(description="运行黑盒测试门禁质量基准")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result, passed = run_benchmark(args.manifest.resolve(), ROOT)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
