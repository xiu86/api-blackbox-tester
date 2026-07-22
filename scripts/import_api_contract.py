#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from lib.contract_import import import_openapi_json, import_proto_source


def main() -> int:
    parser = argparse.ArgumentParser(description="导入 OpenAPI/protobuf 为组合 factor 草案")
    parser.add_argument("--format", required=True, choices=["openapi", "proto"])
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--operation-id")
    parser.add_argument("--message")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.format == "openapi":
        if not args.operation_id:
            parser.error("--format openapi 必须提供 --operation-id")
        document = json.loads(args.input.read_text(encoding="utf-8"))
        result = import_openapi_json(document, args.operation_id)
    else:
        if not args.message:
            parser.error("--format proto 必须提供 --message")
        result = import_proto_source(args.input.read_text(encoding="utf-8"), args.message)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
