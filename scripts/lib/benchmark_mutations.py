from __future__ import annotations

import json
from pathlib import Path
from typing import Callable


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def noop(_: Path) -> None:
    return


def remove_required_interaction_coverage(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    required = next(
        item["id"]
        for item in policy["combination_model"]["required_interactions"]
        if item.get("required") is True
    )
    for case in policy["candidate_cases"]:
        case["interaction_ids"] = [value for value in case.get("interaction_ids", []) if value != required]
    _write(path, policy)


def forge_coverage_proof(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["combination_model"]["coverage_proof"]["covered_interactions"] += 1
    _write(path, policy)


def remove_exclusion_evidence(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    excluded = policy["combination_model"]["excluded_interactions"][0]
    excluded["constraint_id"] = ""
    excluded["evidence_ref"] = ""
    _write(path, policy)


def hard_trigger_downgrade(test_dir: Path) -> None:
    path = test_dir / "测试策略.json"
    policy = _load(path)
    policy["policy_tier"] = "T1"
    policy["hard_triggers"] = ["global_permission"]
    _write(path, policy)


def remove_discovery_plane(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    impact["discovery_planes"].pop()
    _write(path, impact)


def remove_impact_candidate(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    impact["impact_candidates"].pop()
    _write(path, impact)


def shrink_required_test_ring(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    impact["blast_radius"]["required_test_ring"] = "R0"
    _write(path, impact)


def leave_critical_frontier_unresolved(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    frontier = next(
        item for item in impact["frontier_closure"] if item.get("critical") is True
    )
    frontier["status"] = "unresolved"
    _write(path, impact)


def promote_candidate_without_basis(test_dir: Path) -> None:
    path = test_dir / "代码影响分析.json"
    impact = _load(path)
    source = impact["impact_candidates"][-1]
    candidate = dict(source)
    candidate.update(
        {
            "id": "CAND-MUT-PROMOTED",
            "target": "mutation-without-basis",
            "discovered_by": [impact["discovery_planes"][0]["id"]],
            "path_edge_ids": [],
            "disposition": "required",
            "ring": "R0",
            "critical": False,
            "confidence": "low",
            "observable_effects": [],
            "reason": "benchmark mutation: promoted without impact basis",
        }
    )
    candidate.pop("impact_node_id", None)
    candidate.pop("exclusion_reason", None)
    impact["impact_candidates"].append(candidate)
    impact["discovery_planes"][0]["candidate_ids"].append(candidate["id"])
    impact["reconciliation"]["primary_candidate_ids"].append(candidate["id"])
    _write(path, impact)


def stale_scope(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["scope_version"] += 1
    _write(path, execution)


def runtime_impact_without_expansion(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["new_runtime_impacts"] = ["IMP-MUTATION-RUNTIME"]
    _write(path, execution)


def tamper_report_counts(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["report_counts"]["planned"] += 1
    _write(path, execution)


def failed_campaign_release_pass(test_dir: Path) -> None:
    path = test_dir / "执行证据.json"
    execution = _load(path)
    execution["test_campaign_status"] = "completed_fail"
    execution["release_decision"] = "pass"
    _write(path, execution)


OPERATORS: dict[str, Callable[[Path], None]] = {
    "noop": noop,
    "remove_required_interaction_coverage": remove_required_interaction_coverage,
    "forge_coverage_proof": forge_coverage_proof,
    "remove_exclusion_evidence": remove_exclusion_evidence,
    "hard_trigger_downgrade": hard_trigger_downgrade,
    "remove_discovery_plane": remove_discovery_plane,
    "remove_impact_candidate": remove_impact_candidate,
    "shrink_required_test_ring": shrink_required_test_ring,
    "leave_critical_frontier_unresolved": leave_critical_frontier_unresolved,
    "promote_candidate_without_basis": promote_candidate_without_basis,
    "stale_scope": stale_scope,
    "runtime_impact_without_expansion": runtime_impact_without_expansion,
    "tamper_report_counts": tamper_report_counts,
    "failed_campaign_release_pass": failed_campaign_release_pass,
}


def apply_mutation(test_dir: Path, operator: str) -> None:
    mutation = OPERATORS.get(operator)
    if mutation is None:
        raise ValueError(f"未知 benchmark mutation operator: {operator}")
    mutation(test_dir)
