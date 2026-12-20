import argparse
import json
from pathlib import Path

from . import jellyfin, servarr


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract a settings schema from OpenAPI"
    )
    drivers = parser.add_subparsers(dest="driver", required=True)
    drivers.add_parser("jellyfin").add_argument("stores", type=Path)
    drivers.add_parser("servarr").add_argument("assembly", type=Path)
    parser.add_argument("--executable", required=True, type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)

    try:
        args.output.mkdir(parents=True, exist_ok=True)
        if args.driver == "jellyfin":
            outputs = jellyfin.generate(args.executable, args.version, args.stores)
        else:
            outputs = servarr.generate(args.assembly, args.executable, args.version)
        for filename, result in outputs:
            target = args.output / filename
            target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))
