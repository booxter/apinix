import argparse
import json
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from .servarr import collections, discover, specifications


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract a settings schema from OpenAPI"
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("--application", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)

    try:
        sources = specifications(args.source, args.application)
        args.output.mkdir(parents=True, exist_ok=True)
        for version, source in sources.items():
            api = OpenAPI.model_validate_json(source.read_bytes())
            result = {
                "version": args.version,
                "sections": discover(api, version),
                "resources": collections(api, version),
            }
            target = args.output / f"v{version}.json"
            target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    except (OSError, TypeError, ValueError) as error:
        parser.error(str(error))
