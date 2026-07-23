#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FACT_TERMS = ["代码影响分析.json", "测试策略.json", "执行证据.json", "scope_version"]
LAYER_TERMS = ["Contract", "Semantic", "Review", "Validation"]
REVIEW_TERMS = [
    "business_coverage_reviewer",
    "code_impact_reviewer",
    "security_evidence_reviewer",
    "review_state",
    "executor_allowed",
]
RECONCILIATION_TERMS = [
    "planner_candidate_ids",
    "business_coverage_candidate_ids",
    "code_impact_candidate_ids",
    "security_evidence_candidate_ids",
]
VIEW_TERMS = ["测试方案.md", "测试报告.md"]
EXECUTION_TERMS = [
    "exit_code",
    "category_results",
    "assertion_ids",
    "db_check_ids",
    "validation_result",
]

PROTOCOL_TERMS = (
    FACT_TERMS
    + LAYER_TERMS
    + REVIEW_TERMS
    + RECONCILIATION_TERMS
    + VIEW_TERMS
    + ["真实 Git", "八类", "T0-T4", "validation_result"]
)

FILES = {
    ROOT / "README.md": PROTOCOL_TERMS + ["planner", "必须先", "生成或刷新"],
    ROOT / "docs" / "architecture.md": PROTOCOL_TERMS + ["生命周期顺序", "planner 必须", "reporter 必须"],
    ROOT / "docs" / "usage.md": PROTOCOL_TERMS + ["validate_all.py", "planner 必须", "必须先生成或刷新"],
    ROOT / "docs" / "release.md": PROTOCOL_TERMS + ["planner 必须", "reporter 必须先"],
    ROOT / ".codex-plugin" / "plugin.json": FACT_TERMS + LAYER_TERMS + REVIEW_TERMS[:3] + VIEW_TERMS,
    ROOT / ".claude-plugin" / "plugin.json": FACT_TERMS + LAYER_TERMS + REVIEW_TERMS[:3] + VIEW_TERMS,
    ROOT / "contracts" / "artifact_schema.yaml": FACT_TERMS[:3] + VIEW_TERMS + ["gate_participation: false"],
    ROOT / "contracts" / "evidence_schema.yaml": FACT_TERMS + EXECUTION_TERMS,
    ROOT / "contracts" / "gates.yaml": ["contract:", "semantic:", "review:", "validation:", "validation_result 与独立重算的阻断事实不一致", "VALIDATION_REJECT", "completed_fail", "completed_blocked"] + FACT_TERMS[:3],
    ROOT / "contracts" / "review_roles.yaml": REVIEW_TERMS[:3] + ["executor_allowed", "隔离上下文", "不构成身份签名证明"],
    ROOT / "contracts" / "terminology.yaml": ["validation_result:", "VALIDATION_PASS", "VALIDATION_REJECT"],
    ROOT / "contracts" / "workflow.yaml": FACT_TERMS + VIEW_TERMS + REVIEW_TERMS + ["gate_order", "validation", "generates_views_before_gates: true"],
    ROOT / "skills" / "api-blackbox-tester" / "SKILL.md": PROTOCOL_TERMS,
    ROOT / "skills" / "api-blackbox-tester" / "references" / "artifact-contract.md": PROTOCOL_TERMS + EXECUTION_TERMS,
    ROOT / "skills" / "api-blackbox-tester" / "references" / "loop-state.md": ["scope_version", "VALIDATION_PASS", "VALIDATION_REJECT"],
    ROOT / "skills" / "api-blackbox-test-planner" / "SKILL.md": FACT_TERMS[:2] + RECONCILIATION_TERMS + VIEW_TERMS[:1] + ["真实 Git", "八类", "T0-T4", "max_search_combinations", "累计", "必需生成视图"],
    ROOT / "skills" / "api-blackbox-test-reviewer" / "SKILL.md": REVIEW_TERMS + RECONCILIATION_TERMS + ["T0-T4", "隔离上下文", "不能", "身份"],
    ROOT / "skills" / "api-blackbox-test-executor" / "SKILL.md": FACT_TERMS + REVIEW_TERMS[-2:] + EXECUTION_TERMS + ["运行时扩圈"],
    ROOT / "skills" / "api-blackbox-test-reporter" / "SKILL.md": FACT_TERMS + LAYER_TERMS + VIEW_TERMS[-1:] + ["客观指标", "validation_result", "不是发布审批", "必须先从三份 JSON 生成或刷新"],
    ROOT / "commands" / "blackbox.md": FACT_TERMS[:3] + LAYER_TERMS + REVIEW_TERMS[:3] + VIEW_TERMS + ["真实 Git", "八类"],
    ROOT / "commands" / "blackbox-plan.md": FACT_TERMS[:2] + VIEW_TERMS[:1] + ["真实 Git", "八类", "T0-T4"],
    ROOT / "commands" / "blackbox-review.md": REVIEW_TERMS + RECONCILIATION_TERMS,
    ROOT / "commands" / "blackbox-exec.md": FACT_TERMS + EXECUTION_TERMS + ["planner/reviewer"],
    ROOT / "commands" / "blackbox-report.md": FACT_TERMS[:3] + LAYER_TERMS + VIEW_TERMS[-1:] + ["validation_result", "不是发布审批", "先从", "生成或刷新", "再运行"],
    ROOT / "benchmarks" / "README.md": ["mutation_score", "false_reject_rate", "critical_escape_rate", "数量", "expected_gate", "base_fixture", "valid_samples", "无效基线"],
    ROOT / "benchmarks" / "manifest.json": ["expected_gate"],
    ROOT / "scripts" / "lib" / "benchmark_mutations.py": [],
    ROOT / "tests" / "fixtures" / "pass_full" / "测试方案.md": RECONCILIATION_TERMS + REVIEW_TERMS[:3] + ["真实 Git", "八类", "T0-T4"],
    ROOT / "tests" / "fixtures" / "pass_full" / "测试报告.md": FACT_TERMS[:3] + LAYER_TERMS + REVIEW_TERMS + RECONCILIATION_TERMS + ["客观效率与质量指标", "VALIDATION_PASS"],
}

# These strings are not current protocol. Historical changelog entries are deliberately
# excluded from this scan and remain valid when their version heading makes the context clear.
FORBIDDEN_PATTERNS = [
    "reliability",
    "85-point",
    "85 分",
    "release_decision",
    "RELEASE_PASS",
    "RELEASE_REJECT",
    "reliability-scoring.md",
    "primary_reviewer",
    "secondary_reviewer",
    "tie_breaker",
    "测试用例评审.md",
    "执行记录.md",
    "evidence_auditor",
    "claim_falsifier",
    "independent_judge",
    "可信度评分",
    "综合可信度",
    "每组独立预算",
    "每个交互组单独预算",
    "per-group budget",
    "Markdown 是可选生成视图",
    "测试方案.md  # 可选生成视图",
    "先运行 `scripts/validate_all.py`",
    "再生成 `测试报告.md`",
    "覆盖可信度",
    "证据可信度",
    "综合可信度",
    "可信度等级",
    "多角色评审摘要",
    "资深测试工程师",
    "资深产品经理",
    "资深软件工程师",
    "测试证据审计员",
    "是否允许作为发布门禁依据",
    "发布门禁必须",
]

SCOPED_FORBIDDEN_PATTERNS = {
    ROOT / "README.md": ["发布决定", "发布放行", "允许发布"],
    ROOT / "docs" / "architecture.md": ["发布决定", "发布放行", "允许发布"],
    ROOT / "docs" / "usage.md": ["发布决定", "发布放行", "允许发布"],
    ROOT / "skills" / "api-blackbox-tester" / "references" / "loop-state.md": [
        "发布决定",
        "发布放行",
    ],
}

ORDERED_TERMS = {
    ROOT / "README.md": [("reporter 必须先", "再运行 Contract")],
    ROOT / "docs" / "architecture.md": [("先生成/刷新必需测试报告.md", "四层校验 + validation_result")],
    ROOT / "docs" / "usage.md": [("必须先生成或刷新必需的 `测试报告.md`", "python3 scripts/validate_all.py")],
    ROOT / "docs" / "release.md": [("reporter 必须先", "再执行四层校验")],
    ROOT / "skills" / "api-blackbox-test-reporter" / "SKILL.md": [("必须先从三份 JSON 生成或刷新", "再运行 `scripts/validate_all.py`")],
    ROOT / "commands" / "blackbox-report.md": [("先从 `代码影响分析.json`", "再运行 `scripts/validate_all.py`")],
}


def find_forbidden_patterns(text: str, scoped: list[str] | None = None) -> list[str]:
    patterns = [*FORBIDDEN_PATTERNS, *(scoped or [])]
    return [pattern for pattern in patterns if pattern in text]


def find_order_errors(text: str, ordered_terms: list[tuple[str, str]]) -> list[str]:
    errors: list[str] = []
    for before, after in ordered_terms:
        before_index = text.find(before)
        after_index = text.find(after)
        if before_index < 0 or after_index < 0 or before_index >= after_index:
            errors.append(f"{before} 必须出现在 {after} 之前")
    return errors


def validate() -> list[str]:
    errors: list[str] = []
    for path in dict.fromkeys([*FILES, *SCOPED_FORBIDDEN_PATTERNS, *ORDERED_TERMS]):
        required_terms = FILES.get(path, [])
        if not path.exists():
            errors.append(f"缺少文档/入口文件: {path.relative_to(ROOT)}")
            continue
        text = path.read_text(encoding="utf-8")
        for term in required_terms:
            if term not in text:
                errors.append(f"{path.relative_to(ROOT)} 缺少关键术语: {term}")
        for pattern in find_forbidden_patterns(
            text, SCOPED_FORBIDDEN_PATTERNS.get(path, [])
        ):
            errors.append(f"{path.relative_to(ROOT)} 存在旧口径: {pattern}")
        for order_error in find_order_errors(text, ORDERED_TERMS.get(path, [])):
            errors.append(f"{path.relative_to(ROOT)} 生命周期顺序错误: {order_error}")

    codex_manifest = ROOT / ".codex-plugin" / "plugin.json"
    claude_manifest = ROOT / ".claude-plugin" / "plugin.json"
    try:
        codex_version = json.loads(codex_manifest.read_text(encoding="utf-8"))["version"]
        claude_version = json.loads(claude_manifest.read_text(encoding="utf-8"))["version"]
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        errors.append(f"插件清单版本无法读取: {exc}")
    else:
        if codex_version != claude_version:
            errors.append(
                f"双平台插件版本不一致: Codex={codex_version} Claude={claude_version}"
            )
        if codex_version != "0.10.0":
            errors.append(f"当前任务不得提升插件版本: actual={codex_version}")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        badge_match = re.search(r"version-([0-9]+\.[0-9]+\.[0-9]+)-", readme)
        if not badge_match or badge_match.group(1) != codex_version:
            errors.append(f"README 版本徽章与插件清单不一致: expected={codex_version}")

    try:
        mcp = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))
        db_mcp = mcp["mcpServers"]["db-mcp"]
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        errors.append(f"Claude MCP 配置无法读取: {exc}")
    else:
        if db_mcp.get("type") != "http" or db_mcp.get("url") != "http://127.0.0.1:8080/mcp":
            errors.append("db-mcp 必须使用 HTTP http://127.0.0.1:8080/mcp")
    return errors


def main() -> int:
    errors = validate()
    if errors:
        print("FAIL")
        for error in errors:
            print(f"- {error}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
