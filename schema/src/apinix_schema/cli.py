import argparse
import json
from pathlib import Path

from .servarr import extract
from .servarr.server import serve
from .swagger import documents


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract a settings schema from OpenAPI"
    )
    parser.add_argument("assembly", type=Path)
    parser.add_argument("--executable", required=True, type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)

    try:
        args.output.mkdir(parents=True, exist_ok=True)
        apis = list(documents(args.assembly))
        with serve(args.executable) as server:
            for version, api in apis:
                result = extract(api, version, args.version, server.get)
                target = args.output / f"v{version}.json"
                target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))
