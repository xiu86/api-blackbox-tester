from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from lib.markdown_artifacts import has_section


RINGS = {f"R{index}": index for index in range(5)}
TIERS = {f"T{index}": index for index in range(5)}
ROOT = Path(__file__).resolve().parents[2]
JSON_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "boolean": bool,
}


def load_json(test_dir: Path, filename: str, errors: list[str]) -> dict[str, Any]:
    path = test_dir / filename
    if not path.exists():
        errors.append(f"缺少机器事实源: {filename}")
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"机器事实源无法解析: {filename} ({exc})")
        return {}
    if not isinstance(value, dict):
        errors.append(f"机器事实源根节点必须是对象: {filename}")
        return {}
    return value


def require_fields(value: dict[str, Any], fields: Iterable[str], label: str, errors: list[str]) -> None:
    for field in fields:
        if field not in value:
            errors.append(f"{label} 缺少字段: {field}")


def validate_contract(value: dict[str, Any], artifact_label: str, schema_filename: str, errors: list[str]) -> None:
    schema_path = ROOT / "contracts" / schema_filename
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"契约无法解析: {schema_filename} ({exc})")
        return
    require_fields(value, schema.get("required", []), artifact_label, errors)
    properties = schema.get("properties", {})
    for name, rule in properties.items():
        if name not in value or not isinstance(rule, dict):
            continue
        actual = value[name]
        if "const" in rule and actual != rule["const"]:
            errors.append(f"{artifact_label} {name} 必须为 {rule['const']}")
        if "enum" in rule and actual not in rule["enum"]:
            errors.append(f"{artifact_label} {name} 不在允许值中: {actual}")
        expected_type = JSON_TYPES.get(rule.get("type"))
        if expected_type and not isinstance(actual, expected_type):
            errors.append(f"{artifact_label} {name} 类型错误")


def unique_ids(items: Any, label: str, errors: list[str]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    if not isinstance(items, list):
        errors.append(f"{label} 必须是数组")
        return result
    for item in items:
        if not isinstance(item, dict):
            errors.append(f"{label} 包含非对象元素")
            continue
        item_id = str(item.get("id", "")).strip()
        if not item_id:
            errors.append(f"{label} 存在缺少 id 的元素")
        elif item_id in result:
            errors.append(f"{label} 存在重复 id: {item_id}")
        else:
            result[item_id] = item
    return result


def ring_value(value: Any, label: str, errors: list[str]) -> int:
    text = str(value or "")
    if text not in RINGS:
        errors.append(f"{label} 圈层非法: {text}")
        return -1
    return RINGS[text]


def tier_value(value: Any, label: str, errors: list[str]) -> int:
    text = str(value or "")
    if text not in TIERS:
        errors.append(f"{label} 策略等级非法: {text}")
        return -1
    return TIERS[text]


def validate_evidence_ref(test_dir: Path, reference: Any) -> str | None:
    text = str(reference or "").strip()
    if not text or "#" not in text:
        return f"证据引用必须包含文件和章节: {text or '<empty>'}"
    filename, anchor = text.split("#", 1)
    path = test_dir / filename
    if not path.exists():
        return f"证据文件不存在: {filename}"
    if not anchor or not has_section(path.read_text(encoding="utf-8"), anchor):
        return f"证据章节不存在: {text}"
    return None
