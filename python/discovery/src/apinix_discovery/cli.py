import argparse
import json
from collections.abc import Iterable
from importlib.metadata import entry_points
from pathlib import Path

DRIVERS = entry_points(group="apinix.discovery")


def write_artifacts(output: Path, artifacts: Iterable[tuple[str, object]]) -> None:
    for filename, data in artifacts:
        target = output / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        # Keep upstream property order, including the order used in request models.
        text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
        with target.open("x", encoding="utf-8") as stream:
            stream.write(text + "\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Capture upstream API documents")
    parser.add_argument("driver", choices=sorted(DRIVERS.names))
    parser.add_argument("source", type=Path)
    parser.add_argument("--executable", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)

    try:
        driver = DRIVERS[args.driver].load()
        write_artifacts(args.output, driver.discover(args.executable, args.source))
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))
