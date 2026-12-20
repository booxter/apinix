import argparse
import json
from importlib.metadata import distribution
from pathlib import Path

DRIVERS = distribution("apinix-schema").entry_points.select(group="apinix.schema")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract a settings schema from OpenAPI"
    )
    parser.add_argument("driver", choices=sorted(DRIVERS.names))
    parser.add_argument("source", type=Path)
    parser.add_argument("--executable", required=True, type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)

    try:
        args.output.mkdir(parents=True, exist_ok=True)
        driver = DRIVERS[args.driver].load()
        outputs = driver.generate(args.executable, args.version, args.source)
        for filename, result in outputs:
            target = args.output / filename
            target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))
