import argparse
import json
from importlib.metadata import entry_points
from pathlib import Path

DRIVERS = entry_points(group="apinix.schema")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Translate upstream documents into Apinix schemas"
    )
    parser.add_argument("driver", choices=sorted(DRIVERS.names))
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--implementation")
    args = parser.parse_args(argv)

    try:
        args.output.mkdir(parents=True, exist_ok=True)
        driver = DRIVERS[args.driver].load()
        options = {"implementation": args.implementation} if args.implementation else {}
        for filename, result in driver.translate(args.source, **options):
            target = args.output / filename
            target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))
