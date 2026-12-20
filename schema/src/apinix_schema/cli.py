import argparse
import json
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from .servarr import discover, specifications


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract a settings schema from OpenAPI"
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("--application", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--api-version", required=True, type=int)
    args = parser.parse_args(argv)

    try:
        sources = specifications(args.source, args.application)
        if args.api_version not in sources:
            raise ValueError(f"Missing API v{args.api_version} in {args.source}")
        api = OpenAPI.model_validate_json(sources[args.api_version].read_bytes())
        sections = discover(api, args.api_version)
    except (OSError, TypeError, ValueError) as error:
        parser.error(str(error))

    result = {"version": args.version, "sections": sections}
    print(json.dumps(result, indent=2, sort_keys=True))
