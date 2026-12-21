import argparse
import json
from importlib.metadata import entry_points
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from .documents import original, versioned

DRIVERS = entry_points(group="apinix.schema")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Translate upstream documents into Apinix schemas"
    )
    parser.add_argument("driver", choices=sorted(DRIVERS.names))
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--implementation")
    parser.add_argument("--discover", action="store_true")
    parser.add_argument("--release")
    args = parser.parse_args(argv)

    try:
        args.output.mkdir(parents=True, exist_ok=True)
        driver = DRIVERS[args.driver].load()
        if args.discover:
            directories = sorted(args.source.glob("v[0-9]*")) or [args.source]
            for directory in directories:
                target = (
                    args.output / directory.relative_to(args.source) / "openapi.json"
                )
                target.parent.mkdir(exist_ok=True)
                document = driver.discover(directory)
                OpenAPI.model_validate(document)
                target.write_text(json.dumps(document, indent=2) + "\n")
            return
        if args.release:
            if (args.source / "openapi.json").is_file():
                api = OpenAPI.model_validate(original(args.source))
                result = driver.extract(api, args.release)
                write(args.output / "schema.json", result)
            else:
                for version, directory, api in versioned(args.source):
                    result = driver.extract(api, args.release, version)
                    write(args.output / f"{directory.name}.json", result)
            return
        options = {"implementation": args.implementation} if args.implementation else {}
        for filename, result in driver.translate(args.source, **options):
            target = args.output / filename
            target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))


def write(target: Path, model: object) -> None:
    target.write_text(json.dumps(model, indent=2, sort_keys=True) + "\n")
