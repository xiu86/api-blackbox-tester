from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from copy import deepcopy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate_all.py"
REVIEW_VALIDATOR = ROOT / "scripts" / "validate_review.py"
FIXTURES = ROOT / "tests" / "fixtures"
FIXTURE_FACTS = {
    filename: json.loads((FIXTURES / "pass_full" / filename).read_text(encoding="utf-8"))
    for filename in ("代码影响分析.json", "测试策略.json", "执行证据.json")
}


def write_machine_artifacts(target: Path) -> None:
    facts = {
        filename: deepcopy(value) for filename, value in FIXTURE_FACTS.items()
    }
    for filename, value in facts.items():
        (target / filename).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


def run_fixture(name: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory(prefix="api-blackbox-fixture-") as temporary:
        target = Path(temporary) / "fixture"
        shutil.copytree(FIXTURES / name, target)
        return run_directory(target)


def run_directory(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), str(path)],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def run_review(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(REVIEW_VALIDATOR), str(path)],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def copy_pass_fixture(tmp_path: Path) -> Path:
    target = tmp_path / "fixture"
    shutil.copytree(FIXTURES / "pass_full", target)
    write_machine_artifacts(target)
    return target


def update_json(path: Path, mutate) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    mutate(data)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def test_pass_full_fixture_passes() -> None:
    result = run_fixture("pass_full")
    assert result.returncode == 0, result.stdout


def test_fixture_runner_does_not_replace_fixture_machine_facts() -> None:
    result = run_fixture("fail_structured_route_not_in_impact")

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout


def test_machine_artifacts_are_required(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    (fixture / "测试策略.json").unlink()

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout


def test_hard_trigger_cannot_be_downgraded(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def downgrade(data: dict) -> None:
        data["policy_tier"] = "T1"
        data["max_ring"] = "R1"
        data["hard_triggers"] = ["global_permission"]

    update_json(fixture / "测试策略.json", downgrade)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "硬触发器" in result.stdout


def test_hard_trigger_cannot_be_omitted_from_change_facts(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_change_risk(data: dict) -> None:
        data["change_atoms"][0]["risk_flags"] = ["global_permission"]

    update_json(fixture / "代码影响分析.json", add_change_risk)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "改动事实中的硬触发器未进入测试策略" in result.stdout


def test_non_semantic_change_requires_verifiable_evidence(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def mark_non_semantic(data: dict) -> None:
        data["change_atoms"][0]["semantic_change"] = False

    update_json(fixture / "代码影响分析.json", mark_non_semantic)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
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


def test_redundant_selected_case_cannot_use_reason_as_value(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_redundant(data: dict) -> None:
        data["candidate_cases"].append(
            {
                    "id": "API-REDUNDANT",
                    "fingerprint": "POST:/api/users:valid-name-copy",
                    "obligation_ids": ["OBL-CONTRACT-001"],
                    "impact_ids": ["IMP-001"],
                    "factor_levels": {},
                    "interaction_ids": [],
                    "decision_rule_ids": [],
                    "estimated_cost": 1,
                    "primary_fault": "",
                    "selected": True,
                    "redundancy_reason": "高风险冗余不能替代独有落地目标",
                    "categories": ["normal"],
            }
        )

    update_json(fixture / "测试策略.json", add_redundant)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "选中用例没有独有落地目标" in result.stdout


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
    assert "semantic: FAIL" in result.stdout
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
    assert "semantic: FAIL" in result.stdout
    assert "非选中用例不得进入执行结果" in result.stdout


def test_obligation_pass_must_be_backed_by_selected_passed_case(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_obligation(data: dict) -> None:
        data["obligation_results"][0]["case_ids"] = ["API-UNKNOWN"]

    update_json(fixture / "执行证据.json", forge_obligation)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "覆盖义务没有选中且通过的支撑用例" in result.stdout


def test_each_impact_target_requires_its_own_passed_support(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def require_each_impact(data: dict) -> None:
        obligation = next(
            item
            for item in data["coverage_obligations"]
            if item["id"] == "OBL-CONTRACT-001"
        )
        obligation["impact_ids"].append("IMP-002")
        obligation["coverage_mode"] = "each_impact"
        read_case = next(
            item for item in data["candidate_cases"] if item["id"] == "API-002"
        )
        read_case["obligation_ids"].append("OBL-CONTRACT-001")
        frozen = data["review_state"]["convergence"]["frozen_target_ids"]
        frozen.remove("obligation:OBL-CONTRACT-001")
        frozen.extend(
            [
                "obligation:OBL-CONTRACT-001:impact:IMP-001",
                "obligation:OBL-CONTRACT-001:impact:IMP-002",
            ]
        )

    update_json(fixture / "测试策略.json", require_each_impact)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "落地目标没有选中且通过的支撑用例" in result.stdout
    assert "obligation:OBL-CONTRACT-001:impact:IMP-002" in result.stdout
    assert "[RELEASE-TARGET] 必测落地目标未通过" in result.stdout


def test_required_valid_interaction_must_be_covered(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_interaction_coverage(data: dict) -> None:
        case = next(item for item in data["candidate_cases"] if item["id"] == "BND-001")
        case["interaction_ids"] = []

    update_json(fixture / "测试策略.json", remove_interaction_coverage)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "必测有效交互未被选中用例覆盖" in result.stdout


def test_required_decision_rule_must_be_covered(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_rule_coverage(data: dict) -> None:
        case = next(item for item in data["candidate_cases"] if item["id"] == "SEC-001")
        case["decision_rule_ids"] = []

    update_json(fixture / "测试策略.json", remove_rule_coverage)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "必测决策规则未被选中用例覆盖" in result.stdout


def test_required_decision_rule_must_reference_grounded_target(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def point_to_unknown_target(data: dict) -> None:
        data["combination_model"]["decision_rules"][0]["target_id"] = (
            "obligation:OBL-UNKNOWN"
        )

    update_json(fixture / "测试策略.json", point_to_unknown_target)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "必测决策规则引用未知落地目标" in result.stdout


def test_required_decision_rules_cannot_share_grounded_target(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def duplicate_target_binding(data: dict) -> None:
        duplicate = deepcopy(data["combination_model"]["decision_rules"][0])
        duplicate["id"] = "RULE-DUPLICATE-TARGET"
        data["combination_model"]["decision_rules"].append(duplicate)

    update_json(fixture / "测试策略.json", duplicate_target_binding)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "同一落地目标绑定多条必测决策规则" in result.stdout


def test_rule_case_must_cover_the_rule_grounded_target(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def bind_rule_to_uncovered_target(data: dict) -> None:
        data["combination_model"]["decision_rules"][0]["target_id"] = (
            "obligation:OBL-CONTRACT-001"
        )

    update_json(fixture / "测试策略.json", bind_rule_to_uncovered_target)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "用例声明决策规则但未覆盖其落地目标" in result.stdout


def test_combination_coverage_proof_is_recomputed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_proof(data: dict) -> None:
        data["combination_model"]["coverage_proof"]["covered_interactions"] = 999

    update_json(fixture / "测试策略.json", forge_proof)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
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
    assert "semantic: FAIL" in result.stdout
    assert "排除交互缺少约束或证据" in result.stdout


def test_interaction_strength_cannot_exceed_policy_tier(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def lower_tier(data: dict) -> None:
        data["policy_tier"] = "T1"

    update_json(fixture / "测试策略.json", lower_tier)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "交互强度超过策略等级" in result.stdout


def test_markdown_views_do_not_participate_in_gate_decisions(tmp_path: Path) -> None:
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

    assert result.returncode == 0, result.stdout


def test_missing_markdown_views_do_not_participate_in_gate_decisions(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    for path in fixture.glob("*.md"):
        path.unlink()

    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


def test_final_blocked_review_cannot_be_shadowed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def block_role(data: dict) -> None:
        data["review_state"]["reviewers"][0]["decision"] = "reject"
        data["review_state"]["final_verdict"] = "pass"
        data["review_state"]["executor_allowed"] = True

    update_json(fixture / "测试策略.json", block_role)

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "review: FAIL" in result.stdout
    assert "[REVIEW-ROLE-BLOCK]" in result.stdout


def test_review_requires_frozen_dispute_set(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def unfreeze(data: dict) -> None:
        data["review_state"]["convergence"]["discovery_closed"] = False

    update_json(fixture / "测试策略.json", unfreeze)
    result = run_review(fixture)

    assert result.returncode != 0, result.stdout
    assert "[REVIEW-CONVERGENCE] 首次评审完成后必须冻结争议集合" in result.stdout


def test_review_recomputes_frozen_grounded_targets(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_frozen_target(data: dict) -> None:
        data["review_state"]["convergence"]["frozen_target_ids"].pop()

    update_json(fixture / "测试策略.json", remove_frozen_target)
    result = run_review(fixture)

    assert result.returncode != 0, result.stdout
    assert "frozen_target_ids 与当前落地目标集合不一致" in result.stdout


def test_review_detects_coverage_mode_change_after_freeze(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def change_coverage_granularity(data: dict) -> None:
        data["coverage_obligations"][0]["coverage_mode"] = "each_impact"

    update_json(fixture / "测试策略.json", change_coverage_granularity)
    result = run_review(fixture)

    assert result.returncode != 0, result.stdout
    assert "frozen_target_ids 与当前落地目标集合不一致" in result.stdout


def test_review_rejects_new_dispute_without_critical_escape(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_unfrozen_dispute(data: dict) -> None:
        data["review_state"]["disputes"].append(
            {
                "id": "DSP-NEW",
                "claim_id": "CLM-NEW",
                "status": "supports_report",
                "evidence_refs": ["claim://CLM-NEW/decisive-evidence"],
                "resolution": "新增问题没有 critical escape 依据",
            }
        )

    update_json(fixture / "测试策略.json", add_unfrozen_dispute)
    result = run_review(fixture)

    assert result.returncode != 0, result.stdout
    assert "冻结后新增争议必须且只能来自 critical_escape" in result.stdout


def test_review_rejects_critical_escape_without_required_obligation(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_unproved_escape(data: dict) -> None:
        data["review_state"]["disputes"].append(
            {
                "id": "DSP-ESCAPE",
                "claim_id": "CLM-ESCAPE",
                "status": "supports_report",
                "evidence_refs": ["claim://CLM-ESCAPE/decisive-evidence"],
                "resolution": "等待必测义务证明",
            }
        )
        data["review_state"]["convergence"]["critical_escapes"] = [
            {
                "dispute_id": "DSP-ESCAPE",
                "obligation_id": "OBL-UNKNOWN",
                "propagation_evidence_refs": ["impact://IMP-ESCAPE/path"],
                "coverage_gap_evidence_refs": ["coverage-gap://DSP-ESCAPE/current-cases"],
            }
        ]

    update_json(fixture / "测试策略.json", add_unproved_escape)
    result = run_review(fixture)

    assert result.returncode != 0, result.stdout
    assert "critical_escape 必须引用新增必测覆盖义务" in result.stdout


def test_review_accepts_bounded_critical_escape(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_proved_escape(data: dict) -> None:
        data["coverage_obligations"].append(
            {
                "id": "OBL-ESCAPE",
                "type": "authorization",
                "impact_ids": ["IMP-001"],
                "required": True,
                "risk": "high",
            }
        )
        data["candidate_cases"][2]["obligation_ids"].append("OBL-ESCAPE")
        data["review_state"]["disputes"].append(
            {
                "id": "DSP-ESCAPE",
                "claim_id": "CLM-ESCAPE",
                "status": "supports_report",
                "evidence_refs": ["claim://CLM-ESCAPE/decisive-evidence"],
                "resolution": "新增必测义务已进入当前最小充分用例集",
            }
        )
        data["review_state"]["convergence"]["critical_escapes"] = [
            {
                "dispute_id": "DSP-ESCAPE",
                "obligation_id": "OBL-ESCAPE",
                "propagation_evidence_refs": ["impact://IMP-001/authorization-path"],
                "coverage_gap_evidence_refs": ["coverage-gap://DSP-ESCAPE/current-cases"],
            }
        ]

    update_json(fixture / "测试策略.json", add_proved_escape)
    result = run_review(fixture)

    assert result.returncode == 0, result.stdout


def test_review_rejects_critical_escape_reusing_frozen_obligation(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def reuse_frozen_obligation(data: dict) -> None:
        data["review_state"]["disputes"].append(
            {
                "id": "DSP-ESCAPE",
                "claim_id": "CLM-ESCAPE",
                "status": "supports_report",
                "evidence_refs": ["claim://CLM-ESCAPE/decisive-evidence"],
                "resolution": "复用已有义务伪装成新增漏测",
            }
        )
        data["review_state"]["convergence"]["critical_escapes"] = [
            {
                "dispute_id": "DSP-ESCAPE",
                "obligation_id": "OBL-AUTH-001",
                "propagation_evidence_refs": ["impact://IMP-001/authorization-path"],
                "coverage_gap_evidence_refs": ["coverage-gap://DSP-ESCAPE/current-cases"],
            }
        ]

    update_json(fixture / "测试策略.json", reuse_frozen_obligation)
    result = run_review(fixture)

    assert result.returncode != 0, result.stdout
    assert "critical_escape 不得复用冻结前已有义务" in result.stdout


def test_runtime_impact_requires_expansion(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_runtime_impact(data: dict) -> None:
        data["new_runtime_impacts"] = ["IMP-RUNTIME-001"]

    update_json(fixture / "执行证据.json", add_runtime_impact)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "运行时影响" in result.stdout


def test_exception_and_permission_categories_cannot_be_deleted_in_sync(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_policy_categories(data: dict) -> None:
        data["required_categories"] = ["normal", "boundary"]
        for case in data["candidate_cases"]:
            case["categories"] = [
                category
                for category in case.get("categories", [])
                if category not in {"exception", "permission"}
            ]

    def remove_execution_categories(data: dict) -> None:
        data["category_results"] = [
            item
            for item in data["category_results"]
            if item["category"] not in {"exception", "permission"}
        ]

    update_json(fixture / "测试策略.json", remove_policy_categories)
    update_json(fixture / "执行证据.json", remove_execution_categories)

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "[SEMANTIC-CATEGORY-COVERAGE]" in result.stdout


def test_machine_artifact_schema_version_is_enforced(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def change_version(data: dict) -> None:
        data["schema_version"] = 99

    update_json(fixture / "代码影响分析.json", change_version)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "schema_version" in result.stdout


def test_policy_uses_v3_grounded_group_scoped_contract() -> None:
    policy = FIXTURE_FACTS["测试策略.json"]
    assert policy["schema_version"] == 3
    assert "combination_strategy" not in policy
    assert "combination_model" in policy


def test_policy_v3_requires_obligation_coverage_mode(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "测试策略.json",
        lambda data: data["coverage_obligations"][0].pop("coverage_mode"),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "coverage_mode" in result.stdout


def test_policy_v3_requires_candidate_impact_ids(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "测试策略.json",
        lambda data: data["candidate_cases"][0].pop("impact_ids"),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "impact_ids" in result.stdout


def test_policy_v3_requires_rule_grounding_fields(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_grounding(data: dict) -> None:
        rule = data["combination_model"]["decision_rules"][0]
        rule.pop("target_id")
        rule.pop("evidence_refs")

    update_json(fixture / "测试策略.json", remove_grounding)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "target_id" in result.stdout
    assert "evidence_refs" in result.stdout


def test_policy_v3_requires_frozen_target_ids(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "测试策略.json",
        lambda data: data["review_state"]["convergence"].pop("frozen_target_ids"),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "frozen_target_ids" in result.stdout


def test_global_combination_strategy_is_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_global_strategy(data: dict) -> None:
        data["combination_strategy"] = {"type": "pairwise"}

    update_json(fixture / "测试策略.json", add_global_strategy)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "接口级全局 combination_strategy 已废弃" in result.stdout


def test_execution_uses_v2_interaction_and_efficiency_contract() -> None:
    execution = FIXTURE_FACTS["执行证据.json"]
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
    assert "semantic: FAIL" in result.stdout
    assert "交互目标没有选中且通过的支撑用例" in result.stdout


def test_efficiency_case_counts_are_recomputed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_counts(data: dict) -> None:
        data["efficiency_metrics"]["selected_cases"] = 99

    update_json(fixture / "执行证据.json", forge_counts)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "效能用例统计与机器事实不一致" in result.stdout


def test_efficiency_reduction_rate_is_recomputed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_reduction(data: dict) -> None:
        data["efficiency_metrics"]["test_reduction_rate"] = 0.9999

    update_json(fixture / "执行证据.json", forge_reduction)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "测试缩减率与机器事实不一致" in result.stdout


def test_efficiency_external_metrics_must_be_non_negative(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def make_negative(data: dict) -> None:
        data["efficiency_metrics"]["duration_ms"] = -1

    update_json(fixture / "执行证据.json", make_negative)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "效能指标必须是非负数" in result.stdout


def test_validate_all_exposes_exactly_four_layers(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    result = run_directory(fixture)

    labels = [line.split(":", 1)[0] for line in result.stdout.splitlines() if ": " in line]
    assert labels == ["contract", "semantic", "review", "release"], result.stdout


def test_deep_schema_required_is_enforced(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "测试策略.json",
        lambda data: data["combination_model"]["coverage_proof"].pop("uncovered_ids"),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "[CONTRACT-SCHEMA]" in result.stdout
    assert "combination_model.coverage_proof.uncovered_ids" in result.stdout


def test_deep_schema_minimum_is_enforced(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "代码影响分析.json",
        lambda data: data["analysis_baseline"].update({"changed_paths": []}),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[CONTRACT-SCHEMA]" in result.stdout
    assert "analysis_baseline.changed_paths" in result.stdout


def test_scope_version_must_match_all_fact_sources(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data.update({"scope_version": data["scope_version"] + 1}),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[CONTRACT-SCOPE]" in result.stdout


def test_executor_permission_must_match_final_review_verdict(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def conflict(data: dict) -> None:
        data["review_state"]["final_verdict"] = "reject"
        data["review_state"]["reviewers"][2]["decision"] = "reject"
        data["review_state"]["executor_allowed"] = True

    update_json(fixture / "测试策略.json", conflict)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[REVIEW-EXECUTOR-CONFLICT]" in result.stdout


def test_cross_interface_requests_require_independent_evidence(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def reuse_evidence(data: dict) -> None:
        by_case = {item["case_id"]: item for item in data["requests"]}
        by_case["API-002"]["evidence_ref"] = by_case["API-001"]["evidence_ref"]

    update_json(fixture / "执行证据.json", reuse_evidence)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-EVIDENCE-REUSE]" in result.stdout


def test_failed_activity_cannot_self_report_success(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_success(data: dict) -> None:
        data["activities"][0]["exit_code"] = 1
        data["activities"][0]["status"] = "passed"

    update_json(fixture / "执行证据.json", forge_success)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-ACTIVITY-CONFLICT]" in result.stdout


def test_activity_failure_blocks_release_pass(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def fail_activity(data: dict) -> None:
        data["activities"][0]["exit_code"] = 1
        data["activities"][0]["status"] = "failed"

    update_json(fixture / "执行证据.json", fail_activity)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "release: FAIL" in result.stdout
    assert "[RELEASE-ACTIVITY-FAILURE]" in result.stdout


def test_empty_machine_artifacts_fail_contract(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    for filename in FIXTURE_FACTS:
        (fixture / filename).write_text("{}\n", encoding="utf-8")

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "[CONTRACT-SCHEMA]" in result.stdout


def test_release_pass_requires_non_empty_assertions(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(fixture / "执行证据.json", lambda data: data.update({"assertions": []}))

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[RELEASE-ASSERTION]" in result.stdout


def test_every_executed_case_requires_an_assertion(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_case_assertion(data: dict) -> None:
        data["assertions"] = [
            item for item in data["assertions"] if item["case_id"] != "API-002"
        ]

    update_json(fixture / "执行证据.json", remove_case_assertion)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-ASSERTION-MISSING]" in result.stdout


def test_failed_assertion_blocks_release_pass(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def fail_assertion(data: dict) -> None:
        assertion = data["assertions"][0]
        assertion["actual"] = "500"
        assertion["passed"] = False

    update_json(fixture / "执行证据.json", fail_assertion)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "release: FAIL" in result.stdout
    assert "[RELEASE-ASSERTION]" in result.stdout


def test_non_status_assertion_expected_actual_conflict_is_rejected(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_body_assertion(data: dict) -> None:
        assertion = data["assertions"][0]
        assertion["type"] = "equals"
        assertion["expected"] = {"ok": True}
        assertion["actual"] = {"ok": False}
        assertion["passed"] = True

    update_json(fixture / "执行证据.json", forge_body_assertion)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-ASSERTION-CONFLICT]" in result.stdout


def test_equals_assertion_uses_json_type_sensitive_comparison(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_typed_assertion(data: dict) -> None:
        assertion = data["assertions"][0]
        assertion["type"] = "equals"
        assertion["expected"] = 1
        assertion["actual"] = True
        assertion["passed"] = True

    update_json(fixture / "执行证据.json", forge_typed_assertion)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-ASSERTION-CONFLICT]" in result.stdout


def test_non_equality_assertion_does_not_require_exact_values(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def use_contains_assertion(data: dict) -> None:
        assertion = data["assertions"][0]
        assertion["type"] = "body_contains"
        assertion["expected"] = "user"
        assertion["actual"] = "created user id=1"
        assertion["passed"] = True

    update_json(fixture / "执行证据.json", use_contains_assertion)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


def test_db_check_expected_actual_conflict_is_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_db_check(data: dict) -> None:
        check = data["db_checks"][0]
        check["expected"] = "1 row"
        check["actual"] = "0 rows"
        check["passed"] = True

    update_json(fixture / "执行证据.json", forge_db_check)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-DB-CHECK-CONFLICT]" in result.stdout


def test_db_check_uses_json_type_sensitive_comparison(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_typed_db_check(data: dict) -> None:
        check = data["db_checks"][0]
        check["expected"] = 1
        check["actual"] = True
        check["passed"] = True

    update_json(fixture / "执行证据.json", forge_typed_db_check)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-DB-CHECK-CONFLICT]" in result.stdout


def test_request_fields_must_be_well_formed(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def corrupt_request(data: dict) -> None:
        data["requests"][0].update(
            {
                "method": "",
                "target": "",
                "status": {"forged": 201},
                "passed": True,
            }
        )

    update_json(fixture / "执行证据.json", corrupt_request)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "[CONTRACT-SCHEMA]" in result.stdout
    assert "requests[0].method" in result.stdout


def test_request_allows_non_empty_string_status(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def use_grpc_status(data: dict) -> None:
        data["requests"][0]["status"] = "OK"
        data["assertions"][0]["expected"] = "OK"
        data["assertions"][0]["actual"] = "OK"

    update_json(fixture / "执行证据.json", use_grpc_status)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


def test_numeric_request_status_above_599_is_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def use_invalid_http_status(data: dict) -> None:
        data["requests"][0]["status"] = 999
        data["assertions"][0]["expected"] = "999"
        data["assertions"][0]["actual"] = "999"

    update_json(fixture / "执行证据.json", use_invalid_http_status)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[CONTRACT-SCHEMA]" in result.stdout
    assert "requests[0].status" in result.stdout


def test_string_request_status_must_be_a_grpc_status(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def use_invalid_grpc_status(data: dict) -> None:
        data["requests"][0]["status"] = "999"
        data["assertions"][0]["expected"] = "999"
        data["assertions"][0]["actual"] = "999"

    update_json(fixture / "执行证据.json", use_invalid_grpc_status)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-REQUEST-STATUS]" in result.stdout


def test_coherent_failed_campaign_is_a_valid_rejected_release(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def record_failed_campaign(data: dict) -> None:
        result = next(item for item in data["case_results"] if item["case_id"] == "API-001")
        result.update({"status": "failed", "reason": "unexpected status"})
        request = next(item for item in data["requests"] if item["case_id"] == "API-001")
        request.update({"status": 500, "passed": False})
        assertion = next(item for item in data["assertions"] if item["case_id"] == "API-001")
        assertion.update({"expected": "201", "actual": "500", "passed": False})
        check = next(item for item in data["db_checks"] if item["case_id"] == "API-001")
        check.update({"expected": "1 行", "actual": "0 行", "passed": False})
        for item in data["obligation_results"]:
            if "API-001" in item["case_ids"]:
                item["status"] = "failed"
        for item in data["interaction_results"]:
            if "API-001" in item["case_ids"]:
                item["status"] = "failed"
        data["test_campaign_status"] = "completed_fail"
        data["release_decision"] = "reject"
        data["report_counts"].update({"passed": 3, "failed": 1})

    update_json(fixture / "执行证据.json", record_failed_campaign)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


def test_duplicate_obligation_result_is_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def duplicate(data: dict) -> None:
        duplicate_result = deepcopy(data["obligation_results"][0])
        duplicate_result["status"] = "failed"
        data["obligation_results"].insert(0, duplicate_result)

    update_json(fixture / "执行证据.json", duplicate)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-OBLIGATION-RESULT-DUPLICATE]" in result.stdout


def test_duplicate_interaction_result_is_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def duplicate(data: dict) -> None:
        duplicate_result = deepcopy(data["interaction_results"][0])
        duplicate_result["status"] = "failed"
        data["interaction_results"].insert(0, duplicate_result)

    update_json(fixture / "执行证据.json", duplicate)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-INTERACTION-RESULT-DUPLICATE]" in result.stdout


def test_interaction_result_type_must_match_target(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data["interaction_results"][0].update(
            {"target_type": "decision_rule"}
        ),
    )
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-INTERACTION-TYPE]" in result.stdout


def test_assertion_cannot_reference_unknown_case(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_unknown(data: dict) -> None:
        data["assertions"].append(
            {
                "id": "ASSERT-UNKNOWN",
                "case_id": "CASE-UNKNOWN",
                "type": "body_contains",
                "expected": "user",
                "actual": "user created",
                "passed": True,
                "evidence_ref": "assertion://ASSERT-UNKNOWN",
            }
        )

    update_json(fixture / "执行证据.json", add_unknown)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-ASSERTION-CASE]" in result.stdout


def test_db_check_cannot_reference_unknown_case(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_unknown(data: dict) -> None:
        data["db_checks"].append(
            {
                "id": "DB-UNKNOWN",
                "case_id": "CASE-UNKNOWN",
                "expected": "1 row",
                "actual": "1 row",
                "passed": True,
                "evidence_ref": "db-check://DB-UNKNOWN",
            }
        )
        data["efficiency_metrics"]["db_operations"] += 1

    update_json(fixture / "执行证据.json", add_unknown)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-DB-CHECK-CASE]" in result.stdout


def test_case_cannot_have_multiple_request_results(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_duplicate(data: dict) -> None:
        request = deepcopy(data["requests"][0])
        request.update(
            {
                "status": 500,
                "passed": True,
                "evidence_ref": "request://API-001/retry",
            }
        )
        data["requests"].append(request)
        data["efficiency_metrics"]["http_requests"] += 1

    update_json(fixture / "执行证据.json", add_duplicate)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-REQUEST-DUPLICATE]" in result.stdout


def test_obligation_result_items_are_structured(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data["obligation_results"].append({"garbage": True}),
    )
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[CONTRACT-SCHEMA]" in result.stdout
    assert "obligation_results" in result.stdout


def test_request_must_match_candidate_fingerprint(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data["requests"][0].update({"method": "GET"}),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-REQUEST-FINGERPRINT]" in result.stdout


def test_request_status_must_match_status_assertion(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_status_assertion(data: dict) -> None:
        assertion = data["assertions"][0]
        assertion["expected"] = "500"
        assertion["actual"] = "500"
        assertion["passed"] = True

    update_json(fixture / "执行证据.json", forge_status_assertion)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-ASSERTION-STATUS]" in result.stdout


def test_every_changed_path_must_map_to_change_atom(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "代码影响分析.json",
        lambda data: data["analysis_baseline"]["changed_paths"].append(
            "api/unmapped.go"
        ),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-IMPACT] 变更路径没有全部映射为 Change Atom" in result.stdout


def test_request_evidence_ref_must_bind_to_case(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data["requests"][0].update(
            {"evidence_ref": "request://OTHER/POST-api-users"}
        ),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-EVIDENCE-BINDING]" in result.stdout


def test_assertion_evidence_ref_must_bind_to_assertion(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data["assertions"][0].update(
            {"evidence_ref": "assertion://OTHER"}
        ),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-EVIDENCE-BINDING]" in result.stdout


def test_db_check_evidence_ref_must_bind_to_check(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data["db_checks"][0].update(
            {"evidence_ref": "db-check://OTHER"}
        ),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-EVIDENCE-BINDING]" in result.stdout


def test_activity_evidence_ref_must_bind_to_activity(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data["activities"][0].update(
            {"evidence_ref": "activity://OTHER"}
        ),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-EVIDENCE-BINDING]" in result.stdout


def test_docs_sync_guards_old_execution_admission_language() -> None:
    scripts_path = str(ROOT)
    sys.path.insert(0, scripts_path)
    try:
        from scripts import validate_docs_sync
    finally:
        sys.path.remove(scripts_path)

    assert "五个角色" in validate_docs_sync.FORBIDDEN_PATTERNS
    usage_patterns = validate_docs_sync.SCOPED_FORBIDDEN_PATTERNS[
        ROOT / "docs" / "usage.md"
    ]
    assert "通过或有条件通过" in usage_patterns
    assert "本阶段必须写入：\n\n```text\ntests/【需求】_YYYYMMDD/测试方案.md" in usage_patterns
    assert (
        "四个阶段是否仍按 `tests/【需求】_YYYYMMDD/阶段.md` 规则写入文件"
        in validate_docs_sync.SCOPED_FORBIDDEN_PATTERNS[ROOT / "README.md"]
    )
    assert "有条件通过" in validate_docs_sync.SCOPED_FORBIDDEN_PATTERNS[
        ROOT / "contracts" / "terminology.yaml"
    ]


def test_benchmark_covers_confirmed_critical_escapes() -> None:
    manifest = json.loads((ROOT / "benchmarks" / "manifest.json").read_text(encoding="utf-8"))
    mutation_ids = {item["id"] for item in manifest["mutations"]}

    assert {
        "MUT-EMPTY-ARTIFACTS",
        "MUT-NO-ASSERTIONS",
        "MUT-FAILED-ASSERTION",
        "MUT-MALFORMED-REQUEST",
        "MUT-UNMAPPED-CHANGED-PATH",
        "MUT-UNBOUND-EVIDENCE",
        "MUT-NON-STATUS-ASSERTION-CONFLICT",
        "MUT-DB-CHECK-CONFLICT",
        "MUT-INVALID-NUMERIC-STATUS",
        "MUT-TYPED-EQUALITY-CONFLICT",
        "MUT-TYPED-DB-CHECK-CONFLICT",
        "MUT-INVALID-STRING-STATUS",
        "MUT-DUPLICATE-OBLIGATION-RESULT",
        "MUT-DUPLICATE-INTERACTION-RESULT",
        "MUT-INTERACTION-TYPE-MISMATCH",
        "MUT-ASSERTION-UNKNOWN-CASE",
        "MUT-DB-UNKNOWN-CASE",
        "MUT-DUPLICATE-REQUEST",
        "MUT-MALFORMED-OBLIGATION-RESULT",
    } <= mutation_ids
