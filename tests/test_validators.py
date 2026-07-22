from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate_all.py"
FIXTURES = ROOT / "tests" / "fixtures"


def run_fixture(name: str) -> subprocess.CompletedProcess[str]:
    return run_directory(FIXTURES / name)


def run_directory(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), str(path)],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def copy_pass_fixture(tmp_path: Path) -> Path:
    target = tmp_path / "fixture"
    shutil.copytree(FIXTURES / "pass_full", target)
    return target


def update_json(path: Path, mutate) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    mutate(data)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def test_pass_full_fixture_passes() -> None:
    result = run_fixture("pass_full")
    assert result.returncode == 0, result.stdout


def test_structured_route_analysis_fixture_passes() -> None:
    result = run_fixture("pass_structured_route_analysis")
    assert result.returncode == 0, result.stdout


def test_machine_artifacts_are_required(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    (fixture / "测试策略.json").unlink()

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "impact_policy: FAIL" in result.stdout


def test_hard_trigger_cannot_be_downgraded(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def downgrade(data: dict) -> None:
        data["policy_tier"] = "T1"
        data["max_ring"] = "R1"
        data["hard_triggers"] = ["global_permission"]

    update_json(fixture / "测试策略.json", downgrade)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "impact_policy: FAIL" in result.stdout
    assert "硬触发器" in result.stdout


def test_hard_trigger_cannot_be_omitted_from_change_facts(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_change_risk(data: dict) -> None:
        data["change_atoms"][0]["risk_flags"] = ["global_permission"]

    update_json(fixture / "代码影响分析.json", add_change_risk)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "impact_policy: FAIL" in result.stdout
    assert "改动事实中的硬触发器未进入测试策略" in result.stdout


def test_non_semantic_change_requires_verifiable_evidence(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def mark_non_semantic(data: dict) -> None:
        data["change_atoms"][0]["semantic_change"] = False

    update_json(fixture / "代码影响分析.json", mark_non_semantic)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "impact_policy: FAIL" in result.stdout
    assert "无运行时语义变化缺少可验证证据" in result.stdout


def test_impact_discovery_planes_are_required(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    update_json(
        fixture / "代码影响分析.json",
        lambda data: data.pop("discovery_planes", None),
    )
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "影响发现平面缺失" in result.stdout


def test_analysis_baseline_change_inventory_is_required(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    update_json(
        fixture / "代码影响分析.json",
        lambda data: data.pop("analysis_baseline", None),
    )
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "变更分析基线缺失" in result.stdout


def test_all_discovery_planes_must_be_disposed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_plane(data: dict) -> None:
        planes = data.setdefault("discovery_planes", [])
        if planes:
            planes.pop()

    update_json(fixture / "代码影响分析.json", remove_plane)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "影响发现平面不完整" in result.stdout


def test_impact_candidate_universe_is_required(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    update_json(
        fixture / "代码影响分析.json",
        lambda data: data.pop("impact_candidates", None),
    )
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "影响候选全集缺失" in result.stdout


def test_search_frontier_closure_is_required(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    update_json(
        fixture / "代码影响分析.json",
        lambda data: data.pop("frontier_closure", None),
    )
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "搜索前沿闭合记录缺失" in result.stdout


def test_independent_impact_reconciliation_is_required(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    update_json(
        fixture / "代码影响分析.json",
        lambda data: data.pop("reconciliation", None),
    )
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "独立影响复核缺失" in result.stdout


def test_declared_blast_radius_must_match_derived_required_ring(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def understate(data: dict) -> None:
        data["blast_radius"]["required_test_ring"] = "R1"

    update_json(fixture / "代码影响分析.json", understate)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "最终测试圈层与影响图推导不一致" in result.stdout


def test_node_ring_must_match_evidence_backed_path_boundary(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def underclassify(data: dict) -> None:
        data["impact_edges"][1]["boundary_ring"] = "R3"

    update_json(fixture / "代码影响分析.json", underclassify)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "影响节点圈层与传播路径不一致" in result.stdout


def test_critical_unresolved_frontier_blocks_completeness(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def leave_open(data: dict) -> None:
        frontiers = data.setdefault(
            "frontier_closure",
            [
                {
                    "id": "FRONTIER-TEST",
                    "source": "IMP-002",
                    "edge_type": "CLIENT_DEPENDS",
                    "status": "unresolved",
                    "critical": True,
                    "target_candidate_ids": [],
                    "evidence_refs": ["测试方案.md#接口编排/集成测试"],
                    "reason": "关键客户端影响仍未核实",
                }
            ],
        )
        frontiers[0]["status"] = "unresolved"
        frontiers[0]["critical"] = True

    update_json(fixture / "代码影响分析.json", leave_open)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "关键搜索前沿仍未闭合" in result.stdout


def test_required_candidate_needs_observable_effect_and_node_mapping(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def invalidate_candidate(data: dict) -> None:
        candidates = data.setdefault(
            "impact_candidates",
            [
                {
                    "id": "CAND-TEST",
                    "target": "POST /api/users",
                    "discovered_by": ["PLANE-ENTRY", "PLANE-CALL"],
                    "path_edge_ids": ["EDGE-001"],
                    "disposition": "required",
                    "impact_node_id": "IMP-MISSING",
                    "ring": "R1",
                    "critical": True,
                    "confidence": "high",
                    "observable_effects": [],
                    "reason": "候选被错误提升为必测",
                    "evidence_refs": ["测试方案.md#变更代码影响接口清单"],
                }
            ],
        )
        candidates[0]["disposition"] = "required"
        candidates[0]["impact_node_id"] = "IMP-MISSING"
        candidates[0]["observable_effects"] = []

    update_json(fixture / "代码影响分析.json", invalidate_candidate)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "必测影响候选引用未知影响节点" in result.stdout
    assert "必测影响候选缺少可观察影响" in result.stdout


def test_unmerged_secondary_discovery_gap_blocks_completeness(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_gap(data: dict) -> None:
        reconciliation = data.setdefault(
            "reconciliation",
            {
                "status": "completed",
                "primary_candidate_ids": [],
                "secondary_candidate_ids": [],
                "unmerged_candidate_ids": [],
                "unresolved_candidate_ids": [],
                "evidence_refs": ["测试用例评审.md#影响范围独立复核"],
            },
        )
        reconciliation["unmerged_candidate_ids"] = ["CAND-SECONDARY-ONLY"]

    update_json(fixture / "代码影响分析.json", add_gap)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "独立复核仍有未合并影响候选" in result.stdout


def test_redundant_selected_case_requires_reason(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_redundant(data: dict) -> None:
        data["candidate_cases"].append(
            {
                "id": "API-REDUNDANT",
                "fingerprint": "POST:/api/users:valid-name-copy",
                "obligation_ids": ["OBL-CONTRACT-001"],
                "selected": True,
                "redundancy_reason": "",
            }
        )

    update_json(fixture / "测试策略.json", add_redundant)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "selection: FAIL" in result.stdout
    assert "独有覆盖" in result.stdout


def test_unselected_candidate_requires_exclusion_reason(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_unselected(data: dict) -> None:
        data["candidate_cases"].append(
            {
                "id": "API-EXCLUDED",
                "fingerprint": "POST:/api/users:duplicate-equivalent",
                "obligation_ids": ["OBL-CONTRACT-001"],
                "selected": False,
                "redundancy_reason": "",
            }
        )

    update_json(fixture / "测试策略.json", add_unselected)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "selection: FAIL" in result.stdout
    assert "未选候选用例缺少排除记录" in result.stdout


def test_excluded_candidate_cannot_enter_execution_results(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_excluded(data: dict) -> None:
        data["candidate_cases"].append(
            {
                "id": "API-EXCLUDED",
                "fingerprint": "POST:/api/users:duplicate-equivalent",
                "obligation_ids": ["OBL-CONTRACT-001"],
                "selected": False,
                "redundancy_reason": "",
            }
        )
        data["excluded_cases"].append({"case_id": "API-EXCLUDED", "reason": "已由 API-001 等价覆盖"})

    def add_execution_result(data: dict) -> None:
        data["case_results"].append(
            {
                "case_id": "API-EXCLUDED",
                "status": "not_executed",
                "reason": "excluded",
                "evidence_refs": [],
            }
        )

    update_json(fixture / "测试策略.json", add_excluded)
    update_json(fixture / "执行证据.json", add_execution_result)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "evidence_integrity: FAIL" in result.stdout
    assert "非选中用例不得进入执行结果" in result.stdout


def test_obligation_pass_must_be_backed_by_selected_passed_case(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_obligation(data: dict) -> None:
        data["obligation_results"][0]["case_ids"] = ["API-UNKNOWN"]

    update_json(fixture / "执行证据.json", forge_obligation)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "evidence_integrity: FAIL" in result.stdout
    assert "覆盖义务没有选中且通过的支撑用例" in result.stdout


def test_required_valid_interaction_must_be_covered(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_interaction_coverage(data: dict) -> None:
        case = next(item for item in data["candidate_cases"] if item["id"] == "BND-001")
        case["interaction_ids"] = []

    update_json(fixture / "测试策略.json", remove_interaction_coverage)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "combination_coverage: FAIL" in result.stdout
    assert "必测有效交互未被选中用例覆盖" in result.stdout


def test_required_decision_rule_must_be_covered(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_rule_coverage(data: dict) -> None:
        case = next(item for item in data["candidate_cases"] if item["id"] == "SEC-001")
        case["decision_rule_ids"] = []

    update_json(fixture / "测试策略.json", remove_rule_coverage)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "combination_coverage: FAIL" in result.stdout
    assert "必测决策规则未被选中用例覆盖" in result.stdout


def test_combination_coverage_proof_is_recomputed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_proof(data: dict) -> None:
        data["combination_model"]["coverage_proof"]["covered_interactions"] = 999

    update_json(fixture / "测试策略.json", forge_proof)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "combination_coverage: FAIL" in result.stdout
    assert "coverage_proof 与实际覆盖不一致" in result.stdout


def test_excluded_interaction_requires_constraint_and_evidence(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_exclusion_evidence(data: dict) -> None:
        excluded = data["combination_model"]["excluded_interactions"][0]
        excluded["constraint_id"] = ""
        excluded["evidence_ref"] = ""

    update_json(fixture / "测试策略.json", remove_exclusion_evidence)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "combination_coverage: FAIL" in result.stdout
    assert "排除交互缺少约束或证据" in result.stdout


def test_interaction_strength_cannot_exceed_policy_tier(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def lower_tier(data: dict) -> None:
        data["policy_tier"] = "T1"

    update_json(fixture / "测试策略.json", lower_tier)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "combination_coverage: FAIL" in result.stdout
    assert "交互强度超过策略等级" in result.stdout


def test_tampered_markdown_views_are_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    execution = (fixture / "执行记录.md").read_text(encoding="utf-8")
    execution = execution.replace("201 {id:1,name:codex_api_test_user}", "500 internal error")
    execution = execution.replace("| 1 行 | 1 行 | 通过 |", "| 1 行 | 0 行 | 失败 |")
    (fixture / "执行记录.md").write_text(execution, encoding="utf-8")
    report = (fixture / "测试报告.md").read_text(encoding="utf-8")
    report = report.replace("计划用例总数 | 4", "计划用例总数 | 99")
    report = report.replace("已执行用例数 | 4", "已执行用例数 | 99")
    report = report.replace("通过用例数 | 4", "通过用例数 | 99")
    report = report.replace("综合可信度：90", "综合可信度：999")
    (fixture / "测试报告.md").write_text(report, encoding="utf-8")

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "evidence_integrity: FAIL" in result.stdout


def test_final_blocked_review_cannot_be_shadowed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    review = (fixture / "测试用例评审.md").read_text(encoding="utf-8")
    review = review.replace("# 测试用例评审", "# 测试用例评审\n\n结果：通过（过程备注）", 1)
    review = review.replace("- 结果：通过", "- 结果：阻塞")
    review = review.replace("- 是否允许进入 executor：是", "- 是否允许进入 executor：否")
    (fixture / "测试用例评审.md").write_text(review, encoding="utf-8")

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "review_gate: FAIL" in result.stdout


def test_runtime_impact_requires_expansion(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_runtime_impact(data: dict) -> None:
        data["new_runtime_impacts"] = ["IMP-RUNTIME-001"]

    update_json(fixture / "执行证据.json", add_runtime_impact)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "adaptive_stop: FAIL" in result.stdout
    assert "运行时影响" in result.stdout


def test_anti_happy_claims_require_real_planned_cases(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    plan_path = fixture / "测试方案.md"
    plan_lines = plan_path.read_text(encoding="utf-8").splitlines()
    removed_markers = ["| SCN-001 | 边界/异常 |", "| SCN-001 | 权限/安全 |", "| BND-001 | 缺失用户名 |", "| SEC-001 | 未鉴权创建 |"]
    plan_path.write_text(
        "\n".join(line for line in plan_lines if not any(marker in line for marker in removed_markers)) + "\n",
        encoding="utf-8",
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "selection: FAIL" in result.stdout
    assert "Anti-Happy-Path" in result.stdout


def test_machine_artifact_schema_version_is_enforced(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def change_version(data: dict) -> None:
        data["schema_version"] = 99

    update_json(fixture / "代码影响分析.json", change_version)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "impact_policy: FAIL" in result.stdout
    assert "schema_version" in result.stdout


def test_policy_uses_v2_group_scoped_combination_contract() -> None:
    policy = json.loads((FIXTURES / "pass_full" / "测试策略.json").read_text(encoding="utf-8"))
    assert policy["schema_version"] == 2
    assert "combination_strategy" not in policy
    assert "combination_model" in policy


def test_global_combination_strategy_is_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_global_strategy(data: dict) -> None:
        data["combination_strategy"] = {"type": "pairwise"}

    update_json(fixture / "测试策略.json", add_global_strategy)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "combination_coverage: FAIL" in result.stdout
    assert "接口级全局 combination_strategy 已废弃" in result.stdout


def test_execution_uses_v2_interaction_and_efficiency_contract() -> None:
    execution = json.loads((FIXTURES / "pass_full" / "执行证据.json").read_text(encoding="utf-8"))
    assert execution["schema_version"] == 2
    assert "interaction_results" in execution
    assert "efficiency_metrics" in execution


def test_interaction_pass_requires_selected_passed_support(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_support(data: dict) -> None:
        data["interaction_results"][0]["case_ids"] = ["API-UNKNOWN"]

    update_json(fixture / "执行证据.json", forge_support)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "evidence_integrity: FAIL" in result.stdout
    assert "交互目标没有选中且通过的支撑用例" in result.stdout


def test_efficiency_case_counts_are_recomputed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_counts(data: dict) -> None:
        data["efficiency_metrics"]["selected_cases"] = 99

    update_json(fixture / "执行证据.json", forge_counts)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "efficiency_metrics: FAIL" in result.stdout
    assert "效能用例统计与机器事实不一致" in result.stdout


def test_efficiency_reduction_rate_is_recomputed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_reduction(data: dict) -> None:
        data["efficiency_metrics"]["test_reduction_rate"] = 0.9999

    update_json(fixture / "执行证据.json", forge_reduction)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "efficiency_metrics: FAIL" in result.stdout
    assert "测试缩减率与机器事实不一致" in result.stdout


def test_efficiency_external_metrics_must_be_non_negative(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def make_negative(data: dict) -> None:
        data["efficiency_metrics"]["duration_ms"] = -1

    update_json(fixture / "执行证据.json", make_negative)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "efficiency_metrics: FAIL" in result.stdout
    assert "效能指标必须是非负数" in result.stdout


def test_invalid_fixtures_fail() -> None:
    invalid = [
        "fail_missing_structured_route_analysis",
        "fail_structured_route_not_in_impact",
        "fail_missing_change_impact_list",
        "fail_missing_role_review",
        "fail_required_matrix_skipped",
        "fail_only_http_200_no_assertions",
        "fail_no_db_for_write_api",
        "fail_no_db_for_implicit_post",
        "fail_cross_interface_missing_independent_evidence",
        "fail_non_pass_without_closure_plan",
    ]
    for name in invalid:
        result = run_fixture(name)
        assert result.returncode != 0, f"{name} unexpectedly passed\n{result.stdout}"
