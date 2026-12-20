import argparse
import json
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from .openapi import extract


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract a settings schema from OpenAPI"
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--path", required=True)
    parser.add_argument("--exclude", nargs="*", default=[])
    args = parser.parse_args(argv)

    try:
        api = OpenAPI.model_validate_json(args.source.read_bytes())
        settings = extract(api, args.path, set(args.exclude))
    except (OSError, TypeError, ValueError) as error:
        parser.error(str(error))

    result = {"version": args.version, "path": args.path, "settings": settings}
    print(json.dumps(result, indent=2, sort_keys=True))
