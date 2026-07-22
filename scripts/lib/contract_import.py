from __future__ import annotations

import re
from itertools import combinations
from typing import Any


HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def _slug(value: str) -> str:
    text = re.sub(r"[^A-Za-z0-9]+", "-", value).strip("-").lower()
    return text or "value"


def _local_ref(document: dict[str, Any], schema: Any) -> dict[str, Any]:
    if not isinstance(schema, dict):
        return {}
    reference = schema.get("$ref")
    if not reference:
        return schema
    if not isinstance(reference, str) or not reference.startswith("#/"):
        raise ValueError(f"只支持 OpenAPI 本地 $ref: {reference}")
    current: Any = document
    for token in reference[2:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        if not isinstance(current, dict) or token not in current:
            raise ValueError(f"OpenAPI $ref 不存在: {reference}")
        current = current[token]
    if not isinstance(current, dict):
        raise ValueError(f"OpenAPI $ref 目标必须是对象: {reference}")
    return _local_ref(document, current)


def _level(factor_id: str, suffix: str, level_class: str, representative: Any) -> dict[str, Any]:
    return {
        "id": f"L-{_slug(factor_id.removeprefix('F-'))}-{_slug(suffix)}",
        "class": level_class,
        "representative": representative,
    }


def _factor_from_schema(
    document: dict[str, Any], name: str, source: str, required: bool, raw_schema: Any
) -> dict[str, Any]:
    schema = _local_ref(document, raw_schema)
    factor_id = f"F-{_slug(source)}-{_slug(name)}"
    schema_type = str(schema.get("type", "string"))
    levels: list[dict[str, Any]] = []
    enum_values = schema.get("enum")
    if isinstance(enum_values, list) and enum_values:
        for value in enum_values:
            levels.append(_level(factor_id, f"enum-{value}", "valid", value))
        levels.append(_level(factor_id, "enum-invalid", "format_invalid", "<invalid-enum>"))
    elif schema_type in {"integer", "number"}:
        minimum = schema.get("minimum")
        maximum = schema.get("maximum")
        normal = minimum if isinstance(minimum, (int, float)) else 1
        levels.append(_level(factor_id, "valid", "valid", normal))
        if isinstance(minimum, (int, float)):
            levels.append(_level(factor_id, "minimum", "boundary", minimum))
            levels.append(_level(factor_id, "below-minimum", "format_invalid", minimum - 1))
        if isinstance(maximum, (int, float)):
            levels.append(_level(factor_id, "maximum", "boundary", maximum))
            levels.append(_level(factor_id, "above-maximum", "format_invalid", maximum + 1))
    elif schema_type == "boolean":
        levels.extend([_level(factor_id, "true", "valid", True), _level(factor_id, "false", "valid", False)])
    elif schema_type == "array":
        minimum = schema.get("minItems", 0)
        maximum = schema.get("maxItems")
        levels.append(_level(factor_id, "valid", "valid", ["value"]))
        levels.append(_level(factor_id, "minimum-items", "boundary", ["value"] * int(minimum)))
        if isinstance(maximum, int):
            levels.append(_level(factor_id, "maximum-items", "boundary", ["value"] * maximum))
            levels.append(_level(factor_id, "above-maximum-items", "format_invalid", ["value"] * (maximum + 1)))
    else:
        min_length = schema.get("minLength")
        max_length = schema.get("maxLength")
        valid_length = max(int(min_length or 1), 1)
        levels.append(_level(factor_id, "valid", "valid", "x" * valid_length))
        if isinstance(min_length, int):
            levels.append(_level(factor_id, "minimum-length", "boundary", "x" * min_length))
            if min_length > 0:
                levels.append(_level(factor_id, "below-minimum-length", "format_invalid", "x" * (min_length - 1)))
        if isinstance(max_length, int):
            levels.append(_level(factor_id, "maximum-length", "boundary", "x" * max_length))
            levels.append(_level(factor_id, "above-maximum-length", "format_invalid", "x" * (max_length + 1)))
    if required:
        levels.append(_level(factor_id, "missing", "format_invalid", "<omitted>"))
    else:
        levels.append(_level(factor_id, "inactive", "inactive", "<omitted>"))

    unique: dict[str, dict[str, Any]] = {}
    for item in levels:
        unique[item["id"]] = item
    return {
        "id": factor_id,
        "parameter": name,
        "source": source,
        "required": required,
        "schema_type": schema_type,
        "levels": list(unique.values()),
    }


def import_openapi_json(document: dict[str, Any], operation_id: str) -> dict[str, Any]:
    operation: dict[str, Any] | None = None
    path_parameters: list[dict[str, Any]] = []
    for path_item in document.get("paths", {}).values():
        if not isinstance(path_item, dict):
            continue
        inherited = path_item.get("parameters", []) if isinstance(path_item.get("parameters"), list) else []
        for method, candidate in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(candidate, dict):
                continue
            if candidate.get("operationId") == operation_id:
                operation = candidate
                path_parameters = inherited
                break
        if operation is not None:
            break
    if operation is None:
        raise ValueError(f"OpenAPI operationId 不存在: {operation_id}")

    factors: list[dict[str, Any]] = []
    parameters = path_parameters + (operation.get("parameters", []) if isinstance(operation.get("parameters"), list) else [])
    for parameter in parameters:
        parameter = _local_ref(document, parameter)
        factors.append(
            _factor_from_schema(
                document,
                str(parameter.get("name", "parameter")),
                str(parameter.get("in", "query")),
                parameter.get("required") is True,
                parameter.get("schema", {}),
            )
        )

    request_body = _local_ref(document, operation.get("requestBody", {}))
    content = request_body.get("content", {}) if isinstance(request_body, dict) else {}
    media = content.get("application/json", {}) if isinstance(content, dict) else {}
    body_schema = _local_ref(document, media.get("schema", {}) if isinstance(media, dict) else {})
    if body_schema:
        if body_schema.get("type") != "object" and "properties" not in body_schema:
            raise ValueError("当前 OpenAPI 导入器只支持 object requestBody")
        required_fields = set(body_schema.get("required", []))
        for name, schema in body_schema.get("properties", {}).items():
            factors.append(_factor_from_schema(document, str(name), "body", name in required_fields, schema))
    return {"source": {"format": "openapi", "operation_id": operation_id}, "factors": factors, "constraints": [], "warnings": []}


def _strip_proto_comments(source: str) -> str:
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    return re.sub(r"//.*", "", source)


def _block(source: str, kind: str, name: str) -> str:
    match = re.search(rf"\b{re.escape(kind)}\s+{re.escape(name)}\s*\{{", source)
    if not match:
        raise ValueError(f"protobuf {kind} 不存在: {name}")
    start = match.end()
    depth = 1
    index = start
    while index < len(source) and depth:
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
        index += 1
    if depth:
        raise ValueError(f"protobuf {kind} 未闭合: {name}")
    return source[start : index - 1]


def _proto_factor(name: str, field_type: str, label: str, enum_values: list[str] | None = None) -> dict[str, Any]:
    factor_id = f"F-proto-{_slug(name)}"
    levels: list[dict[str, Any]] = []
    if enum_values:
        levels.extend(_level(factor_id, value, "valid", value) for value in enum_values)
        levels.append(_level(factor_id, "unknown-enum", "format_invalid", 999999))
    elif label == "repeated":
        levels.extend(
            [
                _level(factor_id, "empty", "boundary", []),
                _level(factor_id, "one", "valid", ["value"]),
                _level(factor_id, "many", "boundary", ["value", "value"]),
            ]
        )
    else:
        representative: Any = 1 if field_type in {"int32", "int64", "uint32", "uint64", "sint32", "sint64", "double", "float"} else "value"
        if field_type == "bool":
            levels.extend([_level(factor_id, "true", "valid", True), _level(factor_id, "false", "valid", False)])
        else:
            levels.append(_level(factor_id, "set", "valid", representative))
        if label in {"optional", "oneof"}:
            levels.append(_level(factor_id, "unset", "inactive", "<unset>"))
    return {
        "id": factor_id,
        "parameter": name,
        "source": "proto",
        "required": label == "required",
        "schema_type": field_type,
        "label": label or "singular",
        "levels": levels,
    }


def import_proto_source(source: str, message_name: str) -> dict[str, Any]:
    clean = _strip_proto_comments(source)
    enums: dict[str, list[str]] = {}
    for match in re.finditer(r"\benum\s+(\w+)\s*\{(.*?)\}", clean, flags=re.DOTALL):
        values = re.findall(r"\b(\w+)\s*=\s*-?\d+\s*;", match.group(2))
        enums[match.group(1)] = values

    body = _block(clean, "message", message_name)
    factors: list[dict[str, Any]] = []
    constraints: list[dict[str, Any]] = []
    oneof_ranges: list[tuple[int, int]] = []
    for match in re.finditer(r"\boneof\s+(\w+)\s*\{(.*?)\}", body, flags=re.DOTALL):
        oneof_ranges.append(match.span())
        oneof_factors: list[dict[str, Any]] = []
        for field in re.finditer(r"\b([\w.]+)\s+(\w+)\s*=\s*\d+(?:\s*\[[^]]*\])?\s*;", match.group(2)):
            factor = _proto_factor(field.group(2), field.group(1).split(".")[-1], "oneof", enums.get(field.group(1).split(".")[-1]))
            factors.append(factor)
            oneof_factors.append(factor)
        for left, right in combinations(oneof_factors, 2):
            left_set = next(item["id"] for item in left["levels"] if item["class"] == "valid")
            right_set = next(item["id"] for item in right["levels"] if item["class"] == "valid")
            constraints.append(
                {
                    "id": f"CONSTRAINT-oneof-{_slug(match.group(1))}-{_slug(left['parameter'])}-{_slug(right['parameter'])}",
                    "type": "forbidden",
                    "assignments": {left["id"]: left_set, right["id"]: right_set},
                    "reason": f"protobuf oneof {match.group(1)} 同时只能设置一个字段",
                }
            )

    body_without_oneof = body
    for start, end in reversed(oneof_ranges):
        body_without_oneof = body_without_oneof[:start] + " " * (end - start) + body_without_oneof[end:]
    field_pattern = re.compile(
        r"\b(?:(optional|required|repeated)\s+)?([\w.]+)\s+(\w+)\s*=\s*\d+(?:\s*\[[^]]*\])?\s*;"
    )
    for field in field_pattern.finditer(body_without_oneof):
        label, field_type, name = field.groups()
        normalized_type = field_type.split(".")[-1]
        factors.append(_proto_factor(name, normalized_type, label or "singular", enums.get(normalized_type)))
    return {
        "source": {"format": "proto", "message": message_name},
        "factors": factors,
        "constraints": constraints,
        "warnings": [],
    }
