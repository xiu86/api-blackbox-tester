#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FACT_TERMS = ["代码影响分析.json", "测试策略.json", "执行证据.json", "scope_version"]
LAYER_TERMS = ["Contract", "Semantic", "Review", "Release"]
REVIEW_TERMS = ["证据审计", "证伪", "独立裁判", "review_state", "executor_allowed"]
EXECUTION_TERMS = ["exit_code", "category_results", "正常", "边界", "异常", "权限"]

FILES = {
    ROOT / "README.md": FACT_TERMS + LAYER_TERMS + REVIEW_TERMS,
    ROOT / "docs" / "architecture.md": FACT_TERMS + REVIEW_TERMS,
    ROOT / "docs" / "usage.md": ["validate_all.py"] + REVIEW_TERMS,
    ROOT / "docs" / "release.md": FACT_TERMS + LAYER_TERMS + REVIEW_TERMS,
    ROOT / ".codex-plugin" / "plugin.json": FACT_TERMS + LAYER_TERMS + REVIEW_TERMS[:-1],
    ROOT / ".claude-plugin" / "plugin.json": FACT_TERMS + LAYER_TERMS + ["隔离 Agent"],
    ROOT / "contracts" / "artifact_schema.yaml": ["artifacts:", "generated_views:", "gate_participation: false"],
    ROOT / "contracts" / "gates.yaml": ["contract:", "semantic:", "review:", "release:"] + FACT_TERMS[:3],
    ROOT / "contracts" / "review_roles.yaml": ["evidence_auditor", "claim_falsifier", "independent_judge", "executor_allowed"],
    ROOT / "contracts" / "workflow.yaml": FACT_TERMS + ["gate_order", "contract", "semantic", "review", "release", "generated_view"],
    ROOT / "skills" / "api-blackbox-tester" / "SKILL.md": FACT_TERMS + LAYER_TERMS + REVIEW_TERMS,
    ROOT / "skills" / "api-blackbox-tester" / "references" / "artifact-contract.md": FACT_TERMS + LAYER_TERMS + REVIEW_TERMS + EXECUTION_TERMS,
    ROOT / "skills" / "api-blackbox-test-reviewer" / "SKILL.md": REVIEW_TERMS + ["原子主张", "Markdown", "不参与"],
    ROOT / "skills" / "api-blackbox-test-reviewer" / "references" / "review-template.md": ["review_state", "agent_id", "context_id", "executor_allowed"],
    ROOT / "skills" / "api-blackbox-test-executor" / "SKILL.md": FACT_TERMS + ["review_state", "executor_allowed"] + EXECUTION_TERMS,
    ROOT / "skills" / "api-blackbox-test-executor" / "references" / "execution-template.md": ["执行证据.json"] + EXECUTION_TERMS,
    ROOT / "skills" / "api-blackbox-test-reporter" / "SKILL.md": FACT_TERMS + ["Markdown", "不参与门禁决策"],
    ROOT / "commands" / "blackbox-review.md": REVIEW_TERMS + ["原子主张", "Markdown"],
    ROOT / "commands" / "blackbox-report.md": ["三个 JSON", "Markdown", "发布决定"],
}

FORBIDDEN_PATTERNS = [
    "五角色",
    "五个角色",
    "四角色",
    "多角色评审",
    "Markdown 与 JSON 冲突",
    "scripts/validate_pass_gate.py",
    "scripts/validate_lifecycle.py",
]

SCOPED_FORBIDDEN_PATTERNS = {
    ROOT / "README.md": [
        "评审通过或有条件通过",
        "并写入 `测试方案.md`",
        "并写入 `执行记录.md`",
        "四个阶段是否仍按 `tests/【需求】_YYYYMMDD/阶段.md` 规则写入文件",
    ],
    ROOT / "docs" / "architecture.md": ["已经通过或有条件通过"],
    ROOT / "docs" / "usage.md": [
        "通过或有条件通过",
        "本阶段必须写入：\n\n```text\ntests/【需求】_YYYYMMDD/测试方案.md",
        "本阶段必须写入：\n\n```text\ntests/【需求】_YYYYMMDD/测试用例评审.md",
        "本阶段必须写入：\n\n```text\ntests/【需求】_YYYYMMDD/执行记录.md",
    ],
    ROOT / "skills" / "api-blackbox-test-executor" / "SKILL.md": [
        "通过或有条件通过"
    ],
    ROOT / "skills" / "api-blackbox-tester" / "references" / "loop-state.md": [
        "评审通过或有条件通过"
    ],
    ROOT / "skills" / "api-blackbox-test-reporter" / "references" / "report-template.md": [
        "资深测试工程师意见",
        "资深产品经理意见",
        "资深软件工程师意见",
        "安全工程师意见",
        "通过/有条件通过",
    ],
    ROOT / "commands" / "blackbox-plan.md": [
        "写入 `测试方案.md`、`代码影响分析.json`、`测试策略.json`"
    ],
    ROOT / "commands" / "blackbox-exec.md": [
        "到 `执行记录.md` 与 `执行证据.json`"
    ],
    ROOT / "contracts" / "terminology.yaml": ["有条件通过"],
}


def validate() -> list[str]:
    errors: list[str] = []
    for path in dict.fromkeys([*FILES, *SCOPED_FORBIDDEN_PATTERNS]):
        required_terms = FILES.get(path, [])
        if not path.exists():
            errors.append(f"缺少文档/入口文件: {path.relative_to(ROOT)}")
            continue
        text = path.read_text(encoding="utf-8")
        for term in required_terms:
            if term not in text:
                errors.append(f"{path.relative_to(ROOT)} 缺少关键术语: {term}")
        for pattern in FORBIDDEN_PATTERNS:
            if pattern in text:
                errors.append(f"{path.relative_to(ROOT)} 存在旧口径: {pattern}")
        for pattern in SCOPED_FORBIDDEN_PATTERNS.get(path, []):
            if pattern in text:
                errors.append(f"{path.relative_to(ROOT)} 存在旧口径: {pattern}")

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
            errors.append(f"本次能力升级要求插件版本为 0.10.0: actual={codex_version}")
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
