#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GLOBAL_REQUIRED_TERMS = [
    "结构化路由影响分析",
    "变更代码影响接口清单",
    "风险驱动用例生成矩阵",
    "断言计划",
    "多角色评审",
    "测试证据审计员",
    "证据包",
    "覆盖可信度",
    "证据可信度",
    "综合可信度",
    "非通过闭环",
]
RISK_LAYERED_TERMS = [
    "Change Atom",
    "R0-R4",
    "T0-T4",
    "覆盖义务",
    "scope_version",
    "测试活动状态",
    "发布决定",
]
COMBINATION_QUALITY_TERMS = [
    "约束驱动的风险交互组",
    "必测有效交互覆盖率",
    "必测决策规则覆盖率",
    "禁止接口级全局 pairwise",
    "mutation_score",
    "false_reject_rate",
    "critical_escape_rate",
    "efficiency_metrics",
]
FILES = {
    ROOT / "README.md": GLOBAL_REQUIRED_TERMS + RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / "docs" / "usage.md": GLOBAL_REQUIRED_TERMS + RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / "docs" / "architecture.md": GLOBAL_REQUIRED_TERMS + RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / "docs" / "release.md": GLOBAL_REQUIRED_TERMS + RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / ".codex-plugin" / "plugin.json": GLOBAL_REQUIRED_TERMS + RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / ".claude-plugin" / "plugin.json": RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / "skills" / "api-blackbox-tester" / "SKILL.md": GLOBAL_REQUIRED_TERMS + RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / "skills" / "api-blackbox-tester" / "agents" / "openai.yaml": GLOBAL_REQUIRED_TERMS + RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / "skills" / "api-blackbox-tester" / "references" / "artifact-contract.md": GLOBAL_REQUIRED_TERMS + RISK_LAYERED_TERMS + COMBINATION_QUALITY_TERMS,
    ROOT / "skills" / "api-blackbox-tester" / "references" / "loop-state.md": ["scope_version", "测试活动状态", "发布决定"],
    ROOT / "skills" / "api-blackbox-test-planner" / "SKILL.md": [
        "结构化路由影响分析",
        "变更代码影响接口清单",
        "风险驱动用例生成矩阵",
        "断言计划",
        "证据采集计划",
        "代码影响分析.json",
        "测试策略.json",
        "Change Atom",
        "R0-R4",
        "T0-T4",
        "覆盖义务",
        "最小充分用例集",
        "约束驱动的风险交互组",
        "必测有效交互覆盖率",
        "必测决策规则覆盖率",
        "禁止接口级全局 pairwise",
    ],
    ROOT / "skills" / "api-blackbox-test-reviewer" / "SKILL.md": [
        "结构化路由影响分析",
        "变更代码影响接口清单",
        "多角色评审",
        "测试证据审计员",
        "断言计划",
        "证据包",
        "代码影响分析.json",
        "测试策略.json",
        "覆盖完整性门禁",
        "测试效率门禁",
        "full-cartesian",
        "必测有效交互覆盖率",
        "必测决策规则覆盖率",
        "禁止接口级全局 pairwise",
    ],
    ROOT / "skills" / "api-blackbox-test-executor" / "SKILL.md": [
        "结构化路由分析工具",
        "多角色评审",
        "断言计划",
        "证据采集计划",
        "证据包",
        "DB/副作用",
        "执行证据.json",
        "scope_version",
        "自适应扩圈",
        "interaction_results",
        "efficiency_metrics",
    ],
    ROOT / "skills" / "api-blackbox-test-reporter" / "SKILL.md": [
        "多角色评审",
        "证据包",
        "覆盖可信度",
        "证据可信度",
        "综合可信度",
        "执行证据.json",
        "测试活动状态",
        "发布决定",
        "必测有效交互覆盖率",
        "必测决策规则覆盖率",
        "efficiency_metrics",
    ],
    ROOT / "skills" / "api-blackbox-test-reviewer" / "references" / "review-template.md": ["覆盖完整性门禁", "测试效率门禁", "full-cartesian", "必测有效交互覆盖率", "必测决策规则覆盖率", "禁止接口级全局 pairwise"],
    ROOT / "skills" / "api-blackbox-test-executor" / "references" / "execution-template.md": ["执行证据.json", "scope_version", "自适应扩圈", "interaction_results", "efficiency_metrics"],
    ROOT / "skills" / "api-blackbox-test-reporter" / "references" / "report-template.md": ["执行证据.json", "测试活动状态", "发布决定", "必测有效交互覆盖率", "必测决策规则覆盖率", "efficiency_metrics"],
    ROOT / "skills" / "api-blackbox-test-planner" / "agents" / "openai.yaml": ["R0-R4", "T0-T4", "覆盖义务", "最小充分用例集", "约束驱动的风险交互组", "禁止接口级全局 pairwise"],
    ROOT / "skills" / "api-blackbox-test-reviewer" / "agents" / "openai.yaml": ["覆盖完整性门禁", "测试效率门禁", "必测有效交互覆盖率", "必测决策规则覆盖率", "禁止接口级全局 pairwise"],
    ROOT / "skills" / "api-blackbox-test-executor" / "agents" / "openai.yaml": ["执行证据.json", "自适应扩圈", "interaction_results", "efficiency_metrics"],
    ROOT / "skills" / "api-blackbox-test-reporter" / "agents" / "openai.yaml": ["测试活动状态", "发布决定", "必测有效交互覆盖率", "必测决策规则覆盖率", "efficiency_metrics"],
    ROOT / "commands" / "blackbox.md": ["R0-R4", "T0-T4", "覆盖义务", "测试活动状态", "发布决定", "约束驱动的风险交互组", "必测有效交互覆盖率", "必测决策规则覆盖率", "efficiency_metrics"],
    ROOT / "commands" / "blackbox-plan.md": ["Change Atom", "R0-R4", "T0-T4", "最小充分用例集", "约束驱动的风险交互组", "禁止接口级全局 pairwise"],
    ROOT / "commands" / "blackbox-review.md": ["覆盖完整性门禁", "测试效率门禁", "必测有效交互覆盖率", "必测决策规则覆盖率", "禁止接口级全局 pairwise"],
    ROOT / "commands" / "blackbox-exec.md": ["执行证据.json", "自适应扩圈", "interaction_results", "efficiency_metrics"],
    ROOT / "commands" / "blackbox-report.md": ["测试活动状态", "发布决定", "必测有效交互覆盖率", "必测决策规则覆盖率", "efficiency_metrics"],
}
FORBIDDEN_PATTERNS = [
    "四角色",
    "reporter，reporter",
    "scripts/validate_test_artifacts.py 检查本契约",
    "独立参数默认 pairwise",
    "独立参数使用 pairwise",
]


def validate() -> list[str]:
    errors: list[str] = []
    for path, required_terms in FILES.items():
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

    codex_manifest = ROOT / ".codex-plugin" / "plugin.json"
    claude_manifest = ROOT / ".claude-plugin" / "plugin.json"
    try:
        codex_version = json.loads(codex_manifest.read_text(encoding="utf-8"))["version"]
        claude_version = json.loads(claude_manifest.read_text(encoding="utf-8"))["version"]
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        errors.append(f"插件清单版本无法读取: {exc}")
    else:
        if codex_version != claude_version:
            errors.append(f"双平台插件版本不一致: Codex={codex_version} Claude={claude_version}")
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
