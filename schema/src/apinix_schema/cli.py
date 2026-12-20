import argparse
import json
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from .servarr import discover


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract a settings schema from OpenAPI"
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--api-version", required=True, type=int)
    args = parser.parse_args(argv)

    try:
        api = OpenAPI.model_validate_json(args.source.read_bytes())
        sections = discover(api, args.api_version)
    except (OSError, TypeError, ValueError) as error:
        parser.error(str(error))

    result = {"version": args.version, "sections": sections}
    print(json.dumps(result, indent=2, sort_keys=True))
