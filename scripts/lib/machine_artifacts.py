from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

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


def json_equal(left: object, right: object) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            json_equal(left[key], right[key]) for key in left
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(
            json_equal(left_item, right_item)
            for left_item, right_item in zip(left, right)
        )
    return left == right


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


def _resolve_ref(root_schema: dict[str, Any], reference: str) -> dict[str, Any]:
    if not reference.startswith("#/"):
        raise ValueError(f"unsupported schema reference: {reference}")
    current: Any = root_schema
    for part in reference[2:].split("/"):
        current = current[part.replace("~1", "/").replace("~0", "~")]
    if not isinstance(current, dict):
        raise ValueError(f"schema reference is not an object: {reference}")
    return current


def _matches_type(value: Any, expected: str) -> bool:
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    expected_type = JSON_TYPES.get(expected)
    return expected_type is None or isinstance(value, expected_type)


def _validate_schema_node(
    value: Any,
    schema: dict[str, Any],
    root_schema: dict[str, Any],
    path: str,
    errors: list[str],
) -> None:
    if "$ref" in schema:
        try:
            resolved = _resolve_ref(root_schema, str(schema["$ref"]))
        except (KeyError, ValueError) as exc:
            errors.append(f"{path}: schema reference invalid ({exc})")
            return
        _validate_schema_node(value, resolved, root_schema, path, errors)
        return

    expected = schema.get("type")
    if isinstance(expected, str) and not _matches_type(value, expected):
        errors.append(f"{path}: expected {expected}")
        return
    if isinstance(expected, list):
        allowed = [item for item in expected if isinstance(item, str)]
        if not allowed or not any(_matches_type(value, item) for item in allowed):
            errors.append(f"{path}: expected one of {allowed}")
            return
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value {value!r} is not allowed")

    if isinstance(value, dict):
        required = schema.get("required", [])
        if isinstance(required, list):
            for field in required:
                if field not in value:
                    errors.append(f"{path}.{field}: required field missing")
        properties = schema.get("properties", {})
        if isinstance(properties, dict):
            for field, child_schema in properties.items():
                if field in value and isinstance(child_schema, dict):
                    _validate_schema_node(
                        value[field], child_schema, root_schema, f"{path}.{field}", errors
                    )
            if schema.get("additionalProperties") is False:
                for field in sorted(set(value) - set(properties)):
                    errors.append(f"{path}.{field}: additional property is not allowed")
    elif isinstance(value, list):
        minimum_items = schema.get("minItems")
        if isinstance(minimum_items, int) and len(value) < minimum_items:
            errors.append(f"{path}: expected at least {minimum_items} items")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                _validate_schema_node(
                    item, item_schema, root_schema, f"{path}[{index}]", errors
                )
    elif isinstance(value, str):
        minimum_length = schema.get("minLength")
        if isinstance(minimum_length, int) and len(value) < minimum_length:
            errors.append(f"{path}: expected minimum length {minimum_length}")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        minimum = schema.get("minimum")
        if isinstance(minimum, (int, float)) and value < minimum:
            errors.append(f"{path}: value must be >= {minimum}")
        maximum = schema.get("maximum")
        if isinstance(maximum, (int, float)) and value > maximum:
            errors.append(f"{path}: value must be <= {maximum}")


def validate_contract(value: dict[str, Any], artifact_label: str, schema_filename: str, errors: list[str]) -> None:
    schema_path = ROOT / "contracts" / schema_filename
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"契约无法解析: {schema_filename} ({exc})")
        return
    _validate_schema_node(value, schema, schema, artifact_label, errors)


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
    if len(text) < 3:
        return f"证据引用必须是非空定位符: {text or '<empty>'}"
    for filename in ("测试方案.md", "测试报告.md"):
        prefix = f"{filename}#"
        if text.startswith(prefix) and len(text) > len(prefix):
            return None
    if re.fullmatch(r"[a-z][a-z0-9-]*://.+", text):
        return None
    return (
        "证据引用必须是 JSON 内部定位符或测试方案/测试报告锚点: "
        f"{text}"
    )
