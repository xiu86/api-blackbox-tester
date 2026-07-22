#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from lib.machine_artifacts import load_json, ring_value
from lib.markdown_artifacts import find_conclusion, read_text


def validate(test_dir: Path) -> list[str]:
    errors: list[str] = []
    impact = load_json(test_dir, "代码影响分析.json", errors)
    policy = load_json(test_dir, "测试策略.json", errors)
    execution = load_json(test_dir, "执行证据.json", errors)
    if not impact or not policy or not execution:
        return errors

    runtime_impacts = set(execution.get("new_runtime_impacts", []))
    expanded: set[str] = set()
    for event in execution.get("expansion_events", []) if isinstance(execution.get("expansion_events"), list) else []:
        expanded.update(str(value) for value in event.get("impact_ids", []))
    for impact_id in sorted(runtime_impacts - expanded):
        errors.append(f"运行时影响未触发扩圈: {impact_id}")

    release = execution.get("release_decision")
    campaign = execution.get("test_campaign_status")
    if campaign not in {"completed_pass", "completed_fail", "completed_blocked"}:
        errors.append(f"测试活动状态非法: {campaign}")
    if release not in {"pass", "reject"}:
        errors.append(f"发布决定非法: {release}")
    if release == "pass" and campaign != "completed_pass":
        errors.append("测试活动非通过时发布决定必须拒绝")

    if release == "pass":
        if ring_value(execution.get("executed_max_ring"), "执行证据", errors) < ring_value(policy.get("max_ring"), "测试策略", errors):
            errors.append("执行圈层未达到测试策略要求")
        blast = impact.get("blast_radius", {}) if isinstance(impact.get("blast_radius"), dict) else {}
        if blast.get("unresolved_impacts"):
            errors.append("存在未解决影响时不得发布通过")
        if runtime_impacts:
            errors.append("存在计划外运行时影响时不得在当前 scope_version 发布通过")
        stop_conditions = policy.get("stop_conditions", {}) if isinstance(policy.get("stop_conditions"), dict) else {}
        for condition in ["mandatory_obligations_complete", "required_ring_reached", "no_unresolved_critical_impacts", "no_unhandled_runtime_impacts", "evidence_integrity"]:
            if stop_conditions.get(condition) is not True:
                errors.append(f"停止条件未满足: {condition}")

    conclusion = find_conclusion(read_text(test_dir / "测试报告.md"))
    expected = "通过" if release == "pass" else {"completed_fail": "失败", "completed_blocked": "阻塞"}.get(str(campaign))
    if expected and conclusion != expected:
        errors.append(f"报告结论与发布决定不一致: expected={expected} actual={conclusion}")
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
