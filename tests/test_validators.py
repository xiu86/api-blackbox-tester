from __future__ import annotations

import json
import hashlib
import shutil
import subprocess
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate_all.py"
REVIEW_VALIDATOR = ROOT / "scripts" / "validate_review.py"
FIXTURES = ROOT / "tests" / "fixtures"
FIXTURE_FACTS = {
    filename: json.loads((FIXTURES / "pass_full" / filename).read_text(encoding="utf-8"))
    for filename in ("代码影响分析.json", "测试策略.json", "执行证据.json")
}


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def scope_fingerprint(paths: list[str]) -> str:
    payload = "\n".join(sorted(paths)).encode("utf-8")
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


def align_fixture_git_scope(
    fixture: Path,
    repo: Path,
    base_commit: str,
    changed_paths: list[str],
) -> None:
    impact_path = fixture / "代码影响分析.json"
    if not impact_path.exists():
        return
    impact = json.loads(impact_path.read_text(encoding="utf-8"))
    if "analysis_baseline" not in impact:
        return
    head_commit = run_git(repo, "rev-parse", "HEAD")
    impact["analysis_commit"] = head_commit
    impact["analysis_baseline"].update(
        {
            "base_commit": base_commit,
            "head_commit": head_commit,
            "changed_paths": sorted(changed_paths),
            "diff_fingerprint": scope_fingerprint(changed_paths),
        }
    )
    impact_path.write_text(
        json.dumps(impact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def prepare_git_fixture(root: Path, fixture_name: str) -> tuple[Path, Path, str]:
    repo = root / "repo"
    repo.mkdir()
    run_git(repo, "init", "-q")
    run_git(repo, "config", "user.name", "Fixture User")
    run_git(repo, "config", "user.email", "fixture@example.invalid")
    (repo / ".gitignore").write_text("tests/campaign/\n", encoding="utf-8")
    api_dir = repo / "api"
    api_dir.mkdir()
    (api_dir / "user.go").write_text("package api\n", encoding="utf-8")
    (api_dir / "deleted.go").write_text("package api\n", encoding="utf-8")
    run_git(repo, "add", ".gitignore", "api/user.go", "api/deleted.go")
    run_git(repo, "commit", "-q", "-m", "fixture base")
    base_commit = run_git(repo, "rev-parse", "HEAD")

    fixture = repo / "tests" / "campaign"
    fixture.parent.mkdir()
    shutil.copytree(FIXTURES / fixture_name, fixture)
    if fixture_name == "pass_full":
        write_machine_artifacts(fixture)
    (api_dir / "user.go").write_text("package api\n// changed\n", encoding="utf-8")
    align_fixture_git_scope(fixture, repo, base_commit, ["api/user.go"])
    return fixture, repo, base_commit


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
        target, _, _ = prepare_git_fixture(Path(temporary), name)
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


def run_review_directory(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(REVIEW_VALIDATOR), str(path)],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def copy_pass_fixture(tmp_path: Path) -> Path:
    target, _, _ = prepare_git_fixture(tmp_path, "pass_full")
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


def test_four_source_impact_candidate_union_is_accepted(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def use_four_sources(data: dict) -> None:
        data["reconciliation"] = {
            "status": "completed",
            "planner_candidate_ids": ["CAND-001", "CAND-002"],
            "business_coverage_candidate_ids": ["CAND-001"],
            "code_impact_candidate_ids": ["CAND-001", "CAND-002"],
            "security_evidence_candidate_ids": ["CAND-001"],
            "unmerged_candidate_ids": [],
            "unresolved_candidate_ids": [],
            "evidence_refs": ["review://impact-reconciliation"],
        }

    update_json(fixture / "代码影响分析.json", use_four_sources)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


def test_four_source_impact_union_cannot_omit_a_candidate(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def omit_candidate(data: dict) -> None:
        data["reconciliation"] = {
            "status": "completed",
            "planner_candidate_ids": ["CAND-001"],
            "business_coverage_candidate_ids": ["CAND-001"],
            "code_impact_candidate_ids": ["CAND-001"],
            "security_evidence_candidate_ids": ["CAND-001"],
            "unmerged_candidate_ids": [],
            "unresolved_candidate_ids": [],
            "evidence_refs": ["review://impact-reconciliation"],
        }

    update_json(fixture / "代码影响分析.json", omit_candidate)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[IMPACT-CANDIDATE-UNION]" in result.stdout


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


def test_critical_unresolved_impact_candidate_blocks_validation(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def make_unresolved(data: dict) -> None:
        candidate = data["impact_candidates"][0]
        candidate["disposition"] = "unresolved"
        data["reconciliation"]["unresolved_candidate_ids"] = [candidate["id"]]
        data["blast_radius"]["unresolved_impacts"] = [candidate["id"]]

    update_json(fixture / "代码影响分析.json", make_unresolved)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[IMPACT-CRITICAL-UNRESOLVED]" in result.stdout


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
    assert "semantic: FAIL" in result.stdout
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


def test_decision_rule_uses_structured_evidence_bindings(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


def test_decision_rule_rejects_unknown_evidence_binding(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def bind_unknown_evidence(data: dict) -> None:
        rule = data["combination_model"]["decision_rules"][0]
        rule["assertion_ids"] = ["ASSERT-UNKNOWN"]
        rule["db_check_ids"] = []

    update_json(fixture / "测试策略.json", bind_unknown_evidence)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-DECISION-EVIDENCE]" in result.stdout


def test_decision_rule_cannot_borrow_evidence_from_another_case(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def bind_other_case(data: dict) -> None:
        rule = data["combination_model"]["decision_rules"][0]
        rule["assertion_ids"] = ["ASSERT-001"]
        rule["db_check_ids"] = ["DB-001"]

    update_json(fixture / "测试策略.json", bind_other_case)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-DECISION-EVIDENCE-CASE]" in result.stdout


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


def test_combination_search_limit_is_global_across_required_groups(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def exceed_global_limit(data: dict) -> None:
        model = data["combination_model"]
        second_group = deepcopy(model["interaction_groups"][0])
        second_group["id"] = "GROUP-CREATE-IDENTITY-SECOND"
        model["interaction_groups"].append(second_group)
        model["max_search_combinations"] = 7

    update_json(fixture / "测试策略.json", exceed_global_limit)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[COMBINATION-GLOBAL-BUDGET]" in result.stdout


def test_combination_search_global_limit_accepts_exact_boundary(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def use_exact_limit(data: dict) -> None:
        model = data["combination_model"]
        second_group = deepcopy(model["interaction_groups"][0])
        second_group["id"] = "GROUP-CREATE-IDENTITY-SECOND"
        model["interaction_groups"].append(second_group)
        model["max_search_combinations"] = 8

    update_json(fixture / "测试策略.json", use_exact_limit)
    result = run_directory(fixture)

    assert "[COMBINATION-GLOBAL-BUDGET]" not in result.stdout


def test_markdown_views_do_not_participate_in_gate_decisions(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    report = (fixture / "测试报告.md").read_text(encoding="utf-8")
    for stale_term in (
        "覆盖可信度",
        "证据可信度",
        "综合可信度",
        "多角色评审摘要",
        "资深测试工程师",
        "是否允许作为发布门禁依据",
    ):
        assert stale_term not in report
    report = report.replace("计划用例总数 | 4", "计划用例总数 | 99")
    report = report.replace("已执行用例数 | 4", "已执行用例数 | 99")
    report = report.replace("通过用例数 | 4", "通过用例数 | 99")
    (fixture / "测试报告.md").write_text(report, encoding="utf-8")

    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("filename", ["测试方案.md", "测试报告.md"])
def test_plan_and_report_markdown_views_are_required(
    tmp_path: Path,
    filename: str,
) -> None:
    fixture = copy_pass_fixture(tmp_path)
    (fixture / filename).unlink()

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[CONTRACT-HUMAN-VIEW]" in result.stdout
    assert filename in result.stdout


def test_review_and_execution_markdown_views_are_not_required(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    for filename in ("测试用例评审.md", "执行记录.md"):
        assert not (fixture / filename).exists()

    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


def test_deleted_markdown_artifact_cannot_be_an_evidence_reference(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "代码影响分析.json",
        lambda data: data["analysis_baseline"].update(
            {"evidence_ref": "执行记录.md#伪造证据"}
        ),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[CONTRACT-EVIDENCE-REF]" in result.stdout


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


def test_review_responsibility_roles_replace_adversarial_roles(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    roles = [
        "business_coverage_reviewer",
        "code_impact_reviewer",
        "security_evidence_reviewer",
    ]

    def replace_roles(data: dict) -> None:
        for reviewer, role in zip(data["review_state"]["reviewers"], roles):
            reviewer["role"] = role

    update_json(fixture / "测试策略.json", replace_roles)
    result = run_review_directory(fixture)

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("tier", ["T0", "T1", "T2", "T3", "T4"])
def test_every_policy_tier_requires_all_three_review_responsibilities(
    tmp_path: Path,
    tier: str,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def remove_role(data: dict) -> None:
        data["policy_tier"] = tier
        data["review_state"]["reviewers"] = [
            {
                **reviewer,
                "role": role,
            }
            for reviewer, role in zip(
                data["review_state"]["reviewers"][:2],
                ["business_coverage_reviewer", "code_impact_reviewer"],
            )
        ]

    update_json(fixture / "测试策略.json", remove_role)
    result = run_review_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[REVIEW-RESPONSIBILITIES]" in result.stdout


def test_runtime_impact_requires_expansion(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_runtime_impact(data: dict) -> None:
        data["new_runtime_impacts"] = ["IMP-RUNTIME-001"]

    update_json(fixture / "执行证据.json", add_runtime_impact)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "semantic: FAIL" in result.stdout
    assert "运行时影响" in result.stdout


def test_runtime_expansion_must_advance_scope_version(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def invalid_expansion(data: dict) -> None:
        data["new_runtime_impacts"] = ["CAND-002"]
        data["expansion_events"] = [
            {
                "impact_ids": ["CAND-002"],
                "from_scope_version": 1,
                "to_scope_version": 1,
            }
        ]
        data["efficiency_metrics"]["expansion_count"] = 1

    update_json(fixture / "执行证据.json", invalid_expansion)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-EXPANSION-SCOPE]" in result.stdout


def test_handled_runtime_impact_is_valid_in_next_scope(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    for filename in ("代码影响分析.json", "测试策略.json"):
        update_json(
            fixture / filename,
            lambda data: data.update({"scope_version": 2}),
        )

    def expand(data: dict) -> None:
        data["scope_version"] = 2
        data["new_runtime_impacts"] = ["CAND-002"]
        data["expansion_events"] = [
            {
                "impact_ids": ["CAND-002"],
                "from_scope_version": 1,
                "to_scope_version": 2,
            }
        ]
        data["efficiency_metrics"]["expansion_count"] = 1

    update_json(fixture / "执行证据.json", expand)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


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


def test_policy_uses_v2_group_scoped_combination_contract() -> None:
    policy = FIXTURE_FACTS["测试策略.json"]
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
    assert labels == ["contract", "semantic", "review", "validation"], result.stdout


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


def test_activity_failure_blocks_validation_pass(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def fail_activity(data: dict) -> None:
        data["activities"][0]["exit_code"] = 1
        data["activities"][0]["status"] = "failed"

    update_json(fixture / "执行证据.json", fail_activity)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "validation: FAIL" in result.stdout
    assert "[VALIDATION-ACTIVITY-FAILURE]" in result.stdout


def test_empty_machine_artifacts_fail_contract(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    for filename in FIXTURE_FACTS:
        (fixture / filename).write_text("{}\n", encoding="utf-8")

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "contract: FAIL" in result.stdout
    assert "[CONTRACT-SCHEMA]" in result.stdout


def test_validation_pass_requires_non_empty_assertions(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(fixture / "执行证据.json", lambda data: data.update({"assertions": []}))

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[VALIDATION-ASSERTION]" in result.stdout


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


def test_failed_assertion_blocks_validation_pass(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def fail_assertion(data: dict) -> None:
        assertion = data["assertions"][0]
        assertion["actual"] = "500"
        assertion["passed"] = False

    update_json(fixture / "执行证据.json", fail_assertion)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "validation: FAIL" in result.stdout
    assert "[VALIDATION-ASSERTION]" in result.stdout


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


def test_unknown_assertion_type_is_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def use_contains_assertion(data: dict) -> None:
        assertion = data["assertions"][0]
        assertion["type"] = "body_contains"
        assertion["expected"] = "user"
        assertion["actual"] = "created user id=1"
        assertion["passed"] = True

    update_json(fixture / "执行证据.json", use_contains_assertion)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-ASSERTION-TYPE]" in result.stdout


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


def test_failed_get_db_check_blocks_validation_pass(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def add_failed_get_db_check(data: dict) -> None:
        data["db_checks"].append(
            {
                "id": "DB-GET-FAILED",
                "case_id": "API-002",
                "expected": 1,
                "actual": True,
                "passed": False,
                "evidence_ref": "db-check://DB-GET-FAILED",
            }
        )
        data["efficiency_metrics"]["db_operations"] += 1

    update_json(fixture / "执行证据.json", add_failed_get_db_check)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "validation: FAIL" in result.stdout
    assert "[VALIDATION-DB-CHECK]" in result.stdout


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


def test_validation_result_replaces_release_decision_and_reliability(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


def test_legacy_release_and_reliability_fields_are_rejected(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "执行证据.json",
        lambda data: data.update(
            {
                "release_decision": "pass",
                "reliability": {"coverage": 90, "evidence": 90, "overall": 90},
            }
        ),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[CONTRACT-SCHEMA]" in result.stdout
    assert "release_decision" in result.stdout
    assert "reliability" in result.stdout


def test_coherent_failed_campaign_is_a_valid_rejected_validation(tmp_path: Path) -> None:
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
        data["validation_result"] = "VALIDATION_REJECT"
        data["report_counts"].update({"passed": 3, "failed": 1})

    update_json(fixture / "执行证据.json", record_failed_campaign)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout
    gates_contract = (ROOT / "contracts" / "gates.yaml").read_text(encoding="utf-8")
    assert "validation_result 与独立重算的阻断事实不一致" in gates_contract
    assert "completed_fail 或 completed_blocked 可通过 Validation 层一致性校验" in gates_contract
    assert "测试活动未完成通过" not in gates_contract


def test_campaign_cannot_self_report_reject_without_blocking_facts(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def forge_rejected_campaign(data: dict) -> None:
        data["test_campaign_status"] = "completed_fail"
        data["validation_result"] = "VALIDATION_REJECT"

    update_json(fixture / "执行证据.json", forge_rejected_campaign)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "validation: FAIL" in result.stdout
    assert "[VALIDATION-CAMPAIGN-CONFLICT]" in result.stdout


def test_coherent_blocked_campaign_is_a_valid_rejected_validation(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def record_blocked_campaign(data: dict) -> None:
        result = next(
            item for item in data["case_results"] if item["case_id"] == "API-002"
        )
        result.update({"status": "blocked", "reason": "dependency unavailable"})
        activity = next(
            item for item in data["activities"] if item["case_id"] == "API-002"
        )
        activity["status"] = "blocked"
        obligation = next(
            item
            for item in data["obligation_results"]
            if item["obligation_id"] == "OBL-CONSISTENCY-001"
        )
        obligation["status"] = "blocked"
        data["test_campaign_status"] = "completed_blocked"
        data["validation_result"] = "VALIDATION_REJECT"
        data["report_counts"].update(
            {"executed": 3, "passed": 3, "blocked": 1}
        )
        data["efficiency_metrics"]["executed_cases"] = 3

    update_json(fixture / "执行证据.json", record_blocked_campaign)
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


def test_decision_rule_cannot_borrow_evidence_from_undeclared_case(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def borrow_unrelated_case(data: dict) -> None:
        rule = data["combination_model"]["decision_rules"][0]
        rule["assertion_ids"] = ["ASSERT-001"]
        rule["db_check_ids"] = ["DB-001"]

    def bind_unrelated_case(data: dict) -> None:
        result = next(
            item
            for item in data["interaction_results"]
            if item["target_id"] == "RULE-NO-TOKEN-401"
        )
        result["case_ids"].append("API-001")
        result["evidence_refs"] = [
            "assertion://ASSERT-001",
            "db-check://DB-001",
        ]

    update_json(fixture / "测试策略.json", borrow_unrelated_case)
    update_json(fixture / "执行证据.json", bind_unrelated_case)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[SEMANTIC-DECISION-CASE]" in result.stdout


def test_decision_rule_allows_multiple_declared_supporting_cases(
    tmp_path: Path,
) -> None:
    fixture = copy_pass_fixture(tmp_path)

    def declare_second_supporting_case(data: dict) -> None:
        rule = data["combination_model"]["decision_rules"][0]
        rule["when"] = {"F-NAME": "L-NAME-VALID"}
        case = next(item for item in data["candidate_cases"] if item["id"] == "API-001")
        case["decision_rule_ids"].append("RULE-NO-TOKEN-401")

    def record_second_supporting_case(data: dict) -> None:
        result = next(
            item
            for item in data["interaction_results"]
            if item["target_id"] == "RULE-NO-TOKEN-401"
        )
        result["case_ids"].append("API-001")

    update_json(fixture / "测试策略.json", declare_second_supporting_case)
    update_json(fixture / "执行证据.json", record_second_supporting_case)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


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


def test_real_git_scope_rejects_omitted_untracked_path(tmp_path: Path) -> None:
    fixture, repo, _ = prepare_git_fixture(tmp_path, "pass_full")
    (repo / "api" / "untracked.go").write_text("package api\n", encoding="utf-8")

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[GIT-SCOPE-MISMATCH]" in result.stdout
    assert "api/untracked.go" in result.stdout


def test_real_git_scope_rejects_unresolvable_base_commit(tmp_path: Path) -> None:
    fixture, _, _ = prepare_git_fixture(tmp_path, "pass_full")
    update_json(
        fixture / "代码影响分析.json",
        lambda data: data["analysis_baseline"].update(
            {"base_commit": "missing-base-commit"}
        ),
    )

    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[GIT-BASE-COMMIT]" in result.stdout


def test_real_git_scope_rejects_self_reported_head_commit(tmp_path: Path) -> None:
    fixture, _, _ = prepare_git_fixture(tmp_path, "pass_full")

    def forge_head(data: dict) -> None:
        data["analysis_commit"] = "f" * 40
        data["analysis_baseline"]["head_commit"] = "f" * 40

    update_json(fixture / "代码影响分析.json", forge_head)
    result = run_directory(fixture)

    assert result.returncode != 0, result.stdout
    assert "[GIT-HEAD-COMMIT]" in result.stdout


def test_real_git_scope_covers_head_index_worktree_deletion_and_untracked(
    tmp_path: Path,
) -> None:
    fixture, repo, base_commit = prepare_git_fixture(tmp_path, "pass_full")
    api_dir = repo / "api"
    (api_dir / "committed.go").write_text("package api\n", encoding="utf-8")
    run_git(repo, "add", "api/committed.go")
    run_git(repo, "commit", "-q", "-m", "fixture head change")
    (api_dir / "staged.go").write_text("package api\n", encoding="utf-8")
    run_git(repo, "add", "api/staged.go")
    (api_dir / "unstaged.go").write_text("package api\n", encoding="utf-8")
    run_git(repo, "add", "api/unstaged.go")
    run_git(repo, "commit", "-q", "-m", "track unstaged fixture")
    (api_dir / "staged.go").write_text(
        "package api\n// staged\n", encoding="utf-8"
    )
    run_git(repo, "add", "api/staged.go")
    (api_dir / "unstaged.go").write_text(
        "package api\n// unstaged\n", encoding="utf-8"
    )
    (api_dir / "deleted.go").unlink()
    (api_dir / "untracked.go").write_text("package api\n", encoding="utf-8")

    changed_paths = [
        "api/committed.go",
        "api/deleted.go",
        "api/staged.go",
        "api/unstaged.go",
        "api/untracked.go",
        "api/user.go",
    ]
    align_fixture_git_scope(fixture, repo, base_commit, changed_paths)

    def add_change_atoms(data: dict) -> None:
        for index, path in enumerate(changed_paths[:-1], start=2):
            data["change_atoms"].append(
                {
                    "id": f"CHG-{index:03d}",
                    "path": path,
                    "direction": "configuration",
                    "semantic_change": False,
                    "no_runtime_impact_evidence_ref": f"git://{path}",
                    "risk_flags": [],
                }
            )
        data["analysis_baseline"]["change_atom_ids"] = sorted(
            item["id"] for item in data["change_atoms"]
        )

    update_json(fixture / "代码影响分析.json", add_change_atoms)
    result = run_directory(fixture)

    assert result.returncode == 0, result.stdout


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


def test_docs_sync_guards_converged_quality_protocol() -> None:
    scripts_path = str(ROOT)
    sys.path.insert(0, scripts_path)
    try:
        from scripts import validate_docs_sync
    finally:
        sys.path.remove(scripts_path)

    for term in (
        "reliability",
        "85-point",
        "release_decision",
        "RELEASE_PASS",
        "RELEASE_REJECT",
        "reliability-scoring.md",
        "primary_reviewer",
        "secondary_reviewer",
        "tie_breaker",
        "evidence_auditor",
        "claim_falsifier",
        "independent_judge",
        "测试用例评审.md",
        "执行记录.md",
        "per-group budget",
    ):
        assert term in validate_docs_sync.FORBIDDEN_PATTERNS
    assert validate_docs_sync.LAYER_TERMS == [
        "Contract",
        "Semantic",
        "Review",
        "Validation",
    ]
    assert not any(
        path.name in {"review-template.md", "execution-template.md"}
        for path in validate_docs_sync.FILES
    )
    assert validate_docs_sync.validate() == []


@pytest.mark.parametrize(
    "stale_text, expected",
    [
        ("reliability: 85", "reliability"),
        ("release_decision: RELEASE_PASS", "release_decision"),
        ("primary_reviewer", "primary_reviewer"),
        ("测试用例评审.md", "测试用例评审.md"),
        ("执行记录.md", "执行记录.md"),
        ("per-group budget", "per-group budget"),
        ("Markdown 是可选生成视图", "Markdown 是可选生成视图"),
        ("先运行 `scripts/validate_all.py` 再生成 `测试报告.md`", "先运行 `scripts/validate_all.py`"),
        ("覆盖可信度：90", "覆盖可信度"),
        ("证据可信度：90", "证据可信度"),
        ("综合可信度：90", "综合可信度"),
        ("资深测试工程师", "资深测试工程师"),
        ("是否允许作为发布门禁依据：是", "是否允许作为发布门禁依据"),
    ],
)
def test_docs_sync_rejects_stale_protocol_wording(
    stale_text: str, expected: str
) -> None:
    scripts_path = str(ROOT)
    sys.path.insert(0, scripts_path)
    try:
        from scripts import validate_docs_sync
    finally:
        sys.path.remove(scripts_path)

    assert expected in validate_docs_sync.find_forbidden_patterns(stale_text)


def test_docs_sync_rejects_release_authority_wording() -> None:
    scripts_path = str(ROOT)
    sys.path.insert(0, scripts_path)
    try:
        from scripts import validate_docs_sync
    finally:
        sys.path.remove(scripts_path)

    assert "允许发布" in validate_docs_sync.find_forbidden_patterns(
        "插件结论允许发布", ["发布决定", "发布放行", "允许发布"]
    )


def test_docs_sync_rejects_report_generated_after_gates() -> None:
    scripts_path = str(ROOT)
    sys.path.insert(0, scripts_path)
    try:
        from scripts import validate_docs_sync
    finally:
        sys.path.remove(scripts_path)

    before = "生成或刷新必需的 `测试报告.md`"
    after = "运行 `scripts/validate_all.py`"
    wrong_order = f"先{after}，完成后再{before}。"
    errors = validate_docs_sync.find_order_errors(
        wrong_order, [(before, after)]
    )
    assert errors == [f"{before} 必须出现在 {after} 之前"]


def test_benchmark_covers_confirmed_critical_escapes() -> None:
    manifest = json.loads((ROOT / "benchmarks" / "manifest.json").read_text(encoding="utf-8"))
    mutation_ids = {item["id"] for item in manifest["mutations"]}

    assert all(
        item.get("expected_gate") in {"contract", "semantic", "review", "validation"}
        for item in manifest["mutations"]
    )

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
        "MUT-UNTRACKED-SCOPE-OMISSION",
        "MUT-FOUR-SOURCE-UNION-OMISSION",
        "MUT-UNKNOWN-ASSERTION-TYPE",
        "MUT-DECISION-RULE-UNKNOWN-EVIDENCE",
        "MUT-GLOBAL-COMBINATION-BUDGET",
    } <= mutation_ids


def test_benchmark_wrong_gate_does_not_count_as_killed() -> None:
    scripts_path = str(ROOT / "scripts")
    sys.path.insert(0, scripts_path)
    try:
        import run_quality_benchmark
    finally:
        sys.path.remove(scripts_path)

    mutation = {"expected_gate": "validation"}
    assert not run_quality_benchmark._matches_expected_gate(mutation, ["contract"])
    assert run_quality_benchmark._matches_expected_gate(
        mutation, ["contract", "validation"]
    )


def test_benchmark_schema_requires_expected_gate() -> None:
    scripts_path = str(ROOT / "scripts")
    sys.path.insert(0, scripts_path)
    try:
        import run_quality_benchmark
    finally:
        sys.path.remove(scripts_path)

    manifest = {
        "schema_version": 1,
        "valid_samples": [],
        "mutations": [
            {
                "id": "MUT-MISSING-GATE",
                "base_fixture": "tests/fixtures/pass_full",
                "operator": "noop",
                "critical": False,
                "equivalent": False,
            }
        ],
        "thresholds": {},
    }
    with pytest.raises(ValueError, match="expected_gate"):
        run_quality_benchmark._validate_manifest(manifest)


def test_benchmark_schema_rejects_invalid_expected_gate() -> None:
    scripts_path = str(ROOT / "scripts")
    sys.path.insert(0, scripts_path)
    try:
        import run_quality_benchmark
    finally:
        sys.path.remove(scripts_path)

    manifest = {
        "schema_version": 1,
        "valid_samples": [],
        "mutations": [
            {
                "id": "MUT-INVALID-GATE",
                "base_fixture": "tests/fixtures/pass_full",
                "operator": "noop",
                "expected_gate": "release",
                "critical": False,
                "equivalent": False,
            }
        ],
        "thresholds": {
            "minimum_mutation_score": 1.0,
            "maximum_false_reject_rate": 0.0,
            "maximum_critical_escape_rate": 0.0,
        },
    }
    with pytest.raises(ValueError, match="value 'release' is not allowed"):
        run_quality_benchmark._validate_manifest(manifest)


def test_benchmark_schema_rejects_empty_valid_samples() -> None:
    scripts_path = str(ROOT / "scripts")
    sys.path.insert(0, scripts_path)
    try:
        import run_quality_benchmark
    finally:
        sys.path.remove(scripts_path)

    manifest = {
        "schema_version": 1,
        "valid_samples": [],
        "mutations": [
            {
                "id": "MUT-NO-VALID-BASE",
                "base_fixture": "tests/fixtures/pass_full",
                "operator": "noop",
                "expected_gate": "semantic",
                "critical": True,
                "equivalent": False,
            }
        ],
        "thresholds": {
            "minimum_mutation_score": 1.0,
            "maximum_false_reject_rate": 0.0,
            "maximum_critical_escape_rate": 0.0,
        },
    }
    with pytest.raises(ValueError, match="expected at least 1 items"):
        run_quality_benchmark._validate_manifest(manifest)


def test_benchmark_mutation_base_must_be_a_valid_sample_fixture() -> None:
    scripts_path = str(ROOT / "scripts")
    sys.path.insert(0, scripts_path)
    try:
        import run_quality_benchmark
    finally:
        sys.path.remove(scripts_path)

    manifest = json.loads(
        (ROOT / "benchmarks" / "manifest.json").read_text(encoding="utf-8")
    )
    manifest["mutations"][0]["base_fixture"] = "tests/fixtures/not-a-valid-sample"
    with pytest.raises(ValueError, match="必须对应 valid_samples.fixture"):
        run_quality_benchmark._validate_manifest(manifest)


def test_benchmark_rejects_failing_mutation_base_before_noop(
    tmp_path: Path,
) -> None:
    scripts_path = str(ROOT / "scripts")
    sys.path.insert(0, scripts_path)
    try:
        import run_quality_benchmark
    finally:
        sys.path.remove(scripts_path)

    failing_fixture = tmp_path / "failing-base"
    shutil.copytree(FIXTURES / "pass_full", failing_fixture)
    update_json(
        failing_fixture / "执行证据.json",
        lambda data: data["assertions"][0].update(
            {"expected": "201", "actual": "500", "passed": True}
        ),
    )
    fixture_path = str(failing_fixture)
    manifest = {
        "schema_version": 1,
        "valid_samples": [{"id": "INVALID-BASE", "fixture": fixture_path}],
        "mutations": [
            {
                "id": "MUT-NOOP-INVALID-BASE",
                "base_fixture": fixture_path,
                "operator": "noop",
                "expected_gate": "semantic",
                "critical": True,
                "equivalent": False,
            }
        ],
        "thresholds": {
            "minimum_mutation_score": 1.0,
            "maximum_false_reject_rate": 0.0,
            "maximum_critical_escape_rate": 0.0,
        },
    }
    manifest_path = tmp_path / "invalid-base-manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="base_fixture 未通过全部门禁") as exc_info:
        run_quality_benchmark.run_benchmark(manifest_path, ROOT)
    assert "semantic" in str(exc_info.value)


def test_benchmark_prepares_real_git_scope_fixture(tmp_path: Path) -> None:
    scripts_path = str(ROOT / "scripts")
    sys.path.insert(0, scripts_path)
    try:
        import run_quality_benchmark
    finally:
        sys.path.remove(scripts_path)

    fixture = run_quality_benchmark._prepare_git_fixture(
        FIXTURES / "pass_full", str(tmp_path)
    )
    repository = fixture.parents[1]
    impact = json.loads((fixture / "代码影响分析.json").read_text(encoding="utf-8"))
    baseline = impact["analysis_baseline"]

    assert baseline["base_commit"] == run_git(repository, "rev-parse", "HEAD")
    assert baseline["head_commit"] == run_git(repository, "rev-parse", "HEAD")
    assert baseline["changed_paths"] == ["api/user.go"]
    assert baseline["diff_fingerprint"] == scope_fingerprint(["api/user.go"])
    assert run_git(repository, "diff", "--name-only") == "api/user.go"
    assert run_git(repository, "check-ignore", "tests/campaign/测试策略.json")
    result = run_directory(fixture)
    assert result.returncode == 0, result.stdout
