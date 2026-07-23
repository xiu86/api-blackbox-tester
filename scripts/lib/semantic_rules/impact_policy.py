"""Impact-graph and risk-tier semantic rules."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from lib.git_scope import GitScopeError, derive_git_scope
from lib.machine_artifacts import (
    RINGS,
    load_json,
    require_fields,
    ring_value,
    tier_value,
    unique_ids,
    validate_evidence_ref,
)


HARD_TRIGGER_MIN_TIER = {
    "auth": 3,
    "tenant_isolation": 3,
    "money_asset": 3,
    "public_contract": 3,
    "shared_global": 3,
    "async_consistency": 3,
    "irreversible_write": 3,
    "low_confidence_high_fanout": 3,
    "schema_migration": 4,
    "global_permission": 4,
    "breaking_public_contract": 4,
}

DISCOVERY_PLANE_TYPES = {
    "entrypoint",
    "call_graph",
    "data",
    "state",
    "infrastructure",
    "async",
    "consumer_contract",
    "runtime_history",
}


def _string_set(values: Any, label: str, errors: list[str]) -> set[str]:
    if not isinstance(values, list):
        errors.append(f"{label} 必须是数组")
        return set()
    result: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text:
            errors.append(f"{label} 包含空值")
        elif text in result:
            errors.append(f"{label} 存在重复值: {text}")
        else:
            result.add(text)
    return result


def _validate_evidence_refs(
    test_dir: Path, values: Any, label: str, errors: list[str]
) -> None:
    if not isinstance(values, list) or not values:
        errors.append(f"{label} 缺少证据引用")
        return
    for reference in values:
        ref_error = validate_evidence_ref(test_dir, reference)
        if ref_error:
            errors.append(f"{label} {ref_error}")


def _missing_completeness_sections(impact: dict[str, Any], errors: list[str]) -> None:
    messages = {
        "analysis_baseline": "变更分析基线缺失",
        "discovery_planes": "影响发现平面缺失",
        "impact_candidates": "影响候选全集缺失",
        "frontier_closure": "搜索前沿闭合记录缺失",
        "reconciliation": "独立影响复核缺失",
    }
    for field, message in messages.items():
        if field not in impact:
            errors.append(message)


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    impact = load_json(test_dir, "代码影响分析.json", errors)
    policy = load_json(test_dir, "测试策略.json", errors)
    if not impact or not policy:
        return errors

    _missing_completeness_sections(impact, errors)
    require_fields(
        impact,
        [
            "schema_version",
            "scope_version",
            "analysis_commit",
            "analysis_baseline",
            "discovery_planes",
            "impact_candidates",
            "change_atoms",
            "impact_nodes",
            "impact_edges",
            "frontier_closure",
            "reconciliation",
            "blast_radius",
        ],
        "代码影响分析.json",
        errors,
    )
    require_fields(
        policy,
        [
            "schema_version",
            "scope_version",
            "policy_tier",
            "max_ring",
            "coverage_obligations",
            "candidate_cases",
            "stop_conditions",
        ],
        "测试策略.json",
        errors,
    )
    changes = unique_ids(impact.get("change_atoms"), "change_atoms", errors)
    nodes = unique_ids(impact.get("impact_nodes"), "impact_nodes", errors)
    edges = unique_ids(impact.get("impact_edges"), "impact_edges", errors)
    candidates = unique_ids(
        impact.get("impact_candidates"), "impact_candidates", errors
    )
    planes = unique_ids(impact.get("discovery_planes"), "discovery_planes", errors)
    frontiers = unique_ids(
        impact.get("frontier_closure"), "frontier_closure", errors
    )
    obligations = unique_ids(
        policy.get("coverage_obligations"), "coverage_obligations", errors
    )
    all_graph_ids = set(changes) | set(nodes)

    baseline = impact.get("analysis_baseline")
    if isinstance(baseline, dict):
        require_fields(
            baseline,
            [
                "base_commit",
                "head_commit",
                "diff_fingerprint",
                "changed_paths",
                "changed_symbols",
                "change_atom_ids",
                "evidence_ref",
            ],
            "analysis_baseline",
            errors,
        )
        baseline_atoms = _string_set(
            baseline.get("change_atom_ids"), "analysis_baseline.change_atom_ids", errors
        )
        if baseline_atoms != set(changes):
            errors.append("变更基线与 Change Atom 清单不一致")
        changed_paths = _string_set(
            baseline.get("changed_paths"), "analysis_baseline.changed_paths", errors
        )
        atom_paths = {str(change.get("path", "")).strip() for change in changes.values()}
        if not atom_paths or atom_paths != changed_paths:
            errors.append("变更路径没有全部映射为 Change Atom")
        if str(baseline.get("head_commit", "")) != str(
            impact.get("analysis_commit", "")
        ):
            errors.append("变更基线 head_commit 与 analysis_commit 不一致")
        try:
            git_scope = derive_git_scope(
                test_dir, str(baseline.get("base_commit", ""))
            )
        except GitScopeError as exc:
            errors.append(f"[{exc.code}] {exc}")
        else:
            declared_head = str(baseline.get("head_commit", ""))
            if declared_head != git_scope.head_commit or str(
                impact.get("analysis_commit", "")
            ) != git_scope.head_commit:
                errors.append(
                    "[GIT-HEAD-COMMIT] 自报 HEAD 与当前仓库不一致: "
                    f"declared={declared_head} actual={git_scope.head_commit}"
                )
            derived_paths = set(git_scope.changed_paths)
            if changed_paths != derived_paths:
                errors.append(
                    "[GIT-SCOPE-MISMATCH] 自报变更路径与 Git 重算不一致: "
                    f"missing={sorted(derived_paths - changed_paths)} "
                    f"extra={sorted(changed_paths - derived_paths)}"
                )
            declared_fingerprint = str(baseline.get("diff_fingerprint", ""))
            if declared_fingerprint != git_scope.diff_fingerprint:
                errors.append(
                    "[GIT-SCOPE-FINGERPRINT] 自报变更指纹与 Git 重算不一致: "
                    f"declared={declared_fingerprint} "
                    f"actual={git_scope.diff_fingerprint}"
                )
        ref_error = validate_evidence_ref(test_dir, baseline.get("evidence_ref"))
        if ref_error:
            errors.append(f"变更分析基线 {ref_error}")

    plane_types: dict[str, str] = {}
    for plane_id, plane in planes.items():
        plane_type = str(plane.get("type", ""))
        if plane_type not in DISCOVERY_PLANE_TYPES:
            errors.append(f"未知影响发现平面: {plane_id} {plane_type}")
        elif plane_type in plane_types:
            errors.append(
                f"影响发现平面类型重复: {plane_type} {plane_types[plane_type]} {plane_id}"
            )
        else:
            plane_types[plane_type] = plane_id
        status = str(plane.get("status", ""))
        if status not in {"completed", "not_applicable", "blocked"}:
            errors.append(f"影响发现平面状态非法: {plane_id} {status}")
        elif status == "blocked":
            errors.append(f"影响发现平面仍阻塞: {plane_id}")
        if not str(plane.get("reason", "")).strip():
            errors.append(f"影响发现平面缺少结论依据: {plane_id}")
        _validate_evidence_refs(
            test_dir, plane.get("evidence_refs"), f"影响发现平面 {plane_id}", errors
        )
    missing_planes = DISCOVERY_PLANE_TYPES - set(plane_types)
    extra_planes = set(plane_types) - DISCOVERY_PLANE_TYPES
    if missing_planes or extra_planes:
        errors.append(
            "影响发现平面不完整: "
            f"missing={sorted(missing_planes)} extra={sorted(extra_planes)}"
        )

    outgoing_changes: set[str] = set()
    for edge_id, edge in edges.items():
        source = str(edge.get("source", ""))
        target = str(edge.get("target", ""))
        if source not in all_graph_ids:
            errors.append(f"传播边来源不存在: {edge_id} {source}")
        if target not in nodes:
            errors.append(f"传播边目标不存在: {edge_id} {target}")
        if source in changes and edge.get("active") is True:
            outgoing_changes.add(source)
        ring_value(edge.get("boundary_ring"), f"传播边 {edge_id}", errors)
        if not isinstance(edge.get("active"), bool):
            errors.append(f"传播边缺少 active 状态: {edge_id}")
        ref_error = validate_evidence_ref(test_dir, edge.get("evidence_ref"))
        if ref_error:
            errors.append(f"传播边 {edge_id} {ref_error}")

    raw_triggers = policy.get("hard_triggers", [])
    declared_triggers = (
        {str(value) for value in raw_triggers} if isinstance(raw_triggers, list) else set()
    )
    for change_id, change in changes.items():
        if change.get("semantic_change", True):
            if change_id not in outgoing_changes:
                errors.append(f"语义变更没有影响传播边: {change_id}")
        else:
            reference = change.get("no_runtime_impact_evidence_ref")
            if not str(reference or "").strip():
                errors.append(f"无运行时语义变化缺少可验证证据: {change_id}")
            else:
                ref_error = validate_evidence_ref(test_dir, reference)
                if ref_error:
                    errors.append(f"Change Atom {change_id} {ref_error}")
        risk_flags = (
            change.get("risk_flags", [])
            if isinstance(change.get("risk_flags"), list)
            else []
        )
        for flag in risk_flags:
            if flag in HARD_TRIGGER_MIN_TIER and flag not in declared_triggers:
                errors.append(f"改动事实中的硬触发器未进入测试策略: {change_id} {flag}")

    for plane_id, plane in planes.items():
        for candidate_id in _string_set(
            plane.get("candidate_ids"), f"影响发现平面 {plane_id} candidate_ids", errors
        ):
            if candidate_id not in candidates:
                errors.append(
                    f"影响发现平面引用未知影响候选: {plane_id} {candidate_id}"
                )

    required_candidate_nodes: dict[str, str] = {}
    unresolved_candidate_ids: set[str] = set()
    for candidate_id, candidate in candidates.items():
        discovered_by = _string_set(
            candidate.get("discovered_by"), f"影响候选 {candidate_id} discovered_by", errors
        )
        for plane_id in discovered_by:
            if plane_id not in planes:
                errors.append(f"影响候选引用未知发现平面: {candidate_id} {plane_id}")
            elif candidate_id not in set(planes[plane_id].get("candidate_ids", [])):
                errors.append(
                    f"影响候选与发现平面反向引用不一致: {candidate_id} {plane_id}"
                )
        _validate_evidence_refs(
            test_dir,
            candidate.get("evidence_refs"),
            f"影响候选 {candidate_id}",
            errors,
        )
        disposition = str(candidate.get("disposition", ""))
        if disposition == "required":
            node_id = str(candidate.get("impact_node_id", "")).strip()
            if node_id not in nodes:
                errors.append(f"必测影响候选引用未知影响节点: {candidate_id} {node_id}")
            else:
                required_candidate_nodes[candidate_id] = node_id
            effects = candidate.get("observable_effects")
            if not isinstance(effects, list) or not any(
                str(effect).strip() for effect in effects
            ):
                errors.append(f"必测影响候选缺少可观察影响: {candidate_id}")
            path_ids = candidate.get("path_edge_ids")
            if not isinstance(path_ids, list) or not path_ids:
                errors.append(f"必测影响候选缺少传播路径: {candidate_id}")
            if candidate.get("critical") is True and len(discovered_by) < 2:
                errors.append(f"关键影响候选缺少双来源证据: {candidate_id}")
        elif disposition == "excluded":
            if not str(candidate.get("exclusion_reason", "")).strip():
                errors.append(f"排除影响候选缺少排除依据: {candidate_id}")
        elif disposition == "unresolved":
            unresolved_candidate_ids.add(candidate_id)
            if candidate.get("critical") is True:
                errors.append(
                    f"[IMPACT-CRITICAL-UNRESOLVED] 关键影响候选仍未解决: {candidate_id}"
                )
        else:
            errors.append(f"影响候选处置状态非法: {candidate_id} {disposition}")

    max_required_ring = 0
    required_nodes: set[str] = set()
    node_candidate_ids: set[str] = set()
    applicable_frontiers: set[tuple[str, str]] = set()
    for node_id, node in nodes.items():
        node_ring = ring_value(node.get("ring"), f"影响节点 {node_id}", errors)
        if node.get("required") is True:
            required_nodes.add(node_id)
            max_required_ring = max(max_required_ring, node_ring)
        candidate_id = str(node.get("candidate_id", "")).strip()
        if candidate_id in node_candidate_ids:
            errors.append(f"多个影响节点引用同一候选: {candidate_id}")
        node_candidate_ids.add(candidate_id)
        candidate = candidates.get(candidate_id)
        if not candidate:
            errors.append(f"影响节点缺少有效候选来源: {node_id} {candidate_id}")
            continue
        if candidate.get("disposition") != "required":
            errors.append(f"影响节点对应候选不是 required: {node_id} {candidate_id}")
        if str(candidate.get("impact_node_id", "")) != node_id:
            errors.append(f"影响节点与候选映射不一致: {node_id} {candidate_id}")
        path_ids = candidate.get("path_edge_ids", [])
        current_ids = set(changes)
        derived_ring = 0
        for index, edge_id in enumerate(path_ids if isinstance(path_ids, list) else []):
            edge = edges.get(str(edge_id))
            if not edge:
                errors.append(f"影响候选传播路径引用未知边: {candidate_id} {edge_id}")
                continue
            source = str(edge.get("source", ""))
            if index == 0:
                if source not in changes:
                    errors.append(f"影响候选传播路径未从 Change Atom 开始: {candidate_id}")
            elif source not in current_ids:
                errors.append(f"影响候选传播路径不连续: {candidate_id} {edge_id}")
            current_ids = {str(edge.get("target", ""))}
            if edge.get("active") is True:
                derived_ring = max(
                    derived_ring,
                    ring_value(
                        edge.get("boundary_ring"), f"传播边 {edge_id}", errors
                    ),
                )
        if path_ids and node_id not in current_ids:
            errors.append(f"影响候选传播路径未到达影响节点: {candidate_id} {node_id}")
        candidate_ring = ring_value(
            candidate.get("ring"), f"影响候选 {candidate_id}", errors
        )
        if node_ring != derived_ring or candidate_ring != derived_ring:
            errors.append(
                f"影响节点圈层与传播路径不一致: {node_id} "
                f"node=R{node_ring} candidate=R{candidate_ring} derived=R{derived_ring}"
            )
        effects = node.get("observable_effects")
        if not isinstance(effects, list) or not any(str(value).strip() for value in effects):
            errors.append(f"影响节点缺少可观察影响: {node_id}")
        for edge_type in _string_set(
            node.get("applicable_edge_types"),
            f"影响节点 {node_id} applicable_edge_types",
            errors,
        ):
            applicable_frontiers.add((node_id, edge_type))

    frontier_pairs: set[tuple[str, str]] = set()
    for frontier_id, frontier in frontiers.items():
        source = str(frontier.get("source", ""))
        edge_type = str(frontier.get("edge_type", ""))
        pair = (source, edge_type)
        if pair in frontier_pairs:
            errors.append(f"搜索前沿重复: {source} {edge_type}")
        frontier_pairs.add(pair)
        if source not in nodes:
            errors.append(f"搜索前沿引用未知影响节点: {frontier_id} {source}")
        if pair not in applicable_frontiers:
            errors.append(f"搜索前沿不在节点适用边清单: {frontier_id} {source} {edge_type}")
        status = str(frontier.get("status", ""))
        targets = _string_set(
            frontier.get("target_candidate_ids"),
            f"搜索前沿 {frontier_id} target_candidate_ids",
            errors,
        )
        for candidate_id in targets:
            if candidate_id not in candidates:
                errors.append(f"搜索前沿引用未知影响候选: {frontier_id} {candidate_id}")
        if status == "expanded" and not targets:
            errors.append(f"已扩展搜索前沿缺少目标候选: {frontier_id}")
        if status not in {"expanded", "closed", "excluded", "unresolved"}:
            errors.append(f"搜索前沿状态非法: {frontier_id} {status}")
        if status == "unresolved" and frontier.get("critical") is True:
            errors.append(f"关键搜索前沿仍未闭合: {frontier_id}")
        if not str(frontier.get("reason", "")).strip():
            errors.append(f"搜索前沿缺少闭合依据: {frontier_id}")
        _validate_evidence_refs(
            test_dir,
            frontier.get("evidence_refs"),
            f"搜索前沿 {frontier_id}",
            errors,
        )
    for source, edge_type in sorted(applicable_frontiers - frontier_pairs):
        errors.append(f"影响节点存在未记录搜索前沿: {source} {edge_type}")

    reconciliation = impact.get("reconciliation")
    if isinstance(reconciliation, dict):
        if reconciliation.get("status") != "completed":
            errors.append("独立影响复核尚未完成")
        source_fields = (
            "planner_candidate_ids",
            "business_coverage_candidate_ids",
            "code_impact_candidate_ids",
            "security_evidence_candidate_ids",
        )
        source_sets = {
            field: _string_set(
                reconciliation.get(field), f"reconciliation.{field}", errors
            )
            for field in source_fields
        }
        unmerged = _string_set(
            reconciliation.get("unmerged_candidate_ids"),
            "reconciliation.unmerged_candidate_ids",
            errors,
        )
        unresolved = _string_set(
            reconciliation.get("unresolved_candidate_ids"),
            "reconciliation.unresolved_candidate_ids",
            errors,
        )
        reconciled_candidates = set().union(*source_sets.values())
        for candidate_id in reconciled_candidates | unresolved:
            if candidate_id not in candidates:
                errors.append(f"独立复核引用未知影响候选: {candidate_id}")
        if reconciled_candidates != set(candidates):
            errors.append(
                "[IMPACT-CANDIDATE-UNION] planner 与三类评审候选并集"
                "与影响候选全集不一致: "
                f"missing={sorted(set(candidates) - reconciled_candidates)} "
                f"extra={sorted(reconciled_candidates - set(candidates))}"
            )
        if unmerged:
            errors.append(f"独立复核仍有未合并影响候选: {sorted(unmerged)}")
        if unresolved != unresolved_candidate_ids:
            errors.append("独立复核未解决候选与候选处置状态不一致")
        _validate_evidence_refs(
            test_dir,
            reconciliation.get("evidence_refs"),
            "独立影响复核",
            errors,
        )

    covered_nodes: set[str] = set()
    for obligation_id, obligation in obligations.items():
        impact_ids = obligation.get("impact_ids", [])
        if not isinstance(impact_ids, list) or not impact_ids:
            errors.append(f"覆盖义务缺少 impact_ids: {obligation_id}")
            continue
        for impact_id in impact_ids:
            if impact_id not in nodes:
                errors.append(f"覆盖义务引用未知影响节点: {obligation_id} {impact_id}")
            if obligation.get("required") is True:
                covered_nodes.add(str(impact_id))
    for node_id in sorted(required_nodes - covered_nodes):
        errors.append(f"必测影响节点没有必测覆盖义务: {node_id}")

    blast = (
        impact.get("blast_radius")
        if isinstance(impact.get("blast_radius"), dict)
        else {}
    )
    confirmed_ring = ring_value(
        blast.get("confirmed_max_ring"), "确认爆炸圈层", errors
    )
    mandatory_search_ring = ring_value(
        blast.get("mandatory_search_ring"), "强制搜索圈层", errors
    )
    required_test_ring = ring_value(
        blast.get("required_test_ring"), "最终测试圈层", errors
    )
    if confirmed_ring != max_required_ring:
        errors.append(
            "确认爆炸圈层与必测影响节点不一致: "
            f"declared=R{confirmed_ring} derived=R{max_required_ring}"
        )
    minimum_search_ring = max(
        (HARD_TRIGGER_MIN_TIER.get(trigger, 0) for trigger in declared_triggers),
        default=0,
    )
    if mandatory_search_ring < minimum_search_ring:
        errors.append("强制搜索圈层低于硬触发器下限")
    derived_required_ring = max(max_required_ring, mandatory_search_ring)
    if required_test_ring != derived_required_ring:
        errors.append(
            "最终测试圈层与影响图推导不一致: "
            f"declared=R{required_test_ring} derived=R{derived_required_ring}"
        )
    blast_unresolved = _string_set(
        blast.get("unresolved_impacts"), "blast_radius.unresolved_impacts", errors
    )
    if blast_unresolved != unresolved_candidate_ids:
        errors.append("爆炸范围未解决影响与候选处置状态不一致")

    policy_ring = ring_value(policy.get("max_ring"), "测试策略", errors)
    if policy_ring != required_test_ring:
        errors.append("测试策略最大圈层与派生最终测试圈层不一致")

    tier = tier_value(policy.get("policy_tier"), "测试策略", errors)
    if tier >= 0 and policy_ring >= 0 and policy_ring < tier:
        errors.append("测试策略圈层低于策略等级要求")
    for trigger in declared_triggers:
        minimum = HARD_TRIGGER_MIN_TIER.get(str(trigger))
        if minimum is None:
            errors.append(f"未知硬触发器: {trigger}")
        elif tier < minimum:
            errors.append(
                f"硬触发器 {trigger} 不允许降级到 {policy.get('policy_tier')}"
            )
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
