import argparse
import json
from importlib.metadata import entry_points
from pathlib import Path

from openapi_pydantic.v3.v3_0 import OpenAPI

from .documents import original, versioned

DRIVERS = entry_points(group="apinix.schema")


def identify(
    document: dict[str, object], service: str, release: Path, directory: Path
) -> None:
    version = None if directory == release else int(directory.name[1:])
    document["x-apinix-release"] = {
        "service": service,
        "packageVersion": release.name,
        "apiVersion": version,
    }
    # The same document is available at both permanent and latest URLs.
    document["x-apinix-availability"] = {
        "url": f"https://booxter.github.io/apinix/api/{service}/availability.json"
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Translate upstream documents into Apinix schemas"
    )
    parser.add_argument("driver", choices=sorted(DRIVERS.names))
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--service", help="Application name when discovering from a store path"
    )
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--discover", action="store_true")
    stage.add_argument("--release")
    args = parser.parse_args(argv)

    try:
        args.output.mkdir(parents=True, exist_ok=True)
        driver = DRIVERS[args.driver].load()
        if args.discover:
            service = args.service or args.source.parent.name
            directories = sorted(args.source.glob("v[0-9]*")) or [args.source]
            for directory in directories:
                target = (
                    args.output / directory.relative_to(args.source) / "openapi.json"
                )
                target.parent.mkdir(exist_ok=True)
                document = driver.discover(directory)
                identify(document, service, args.source, directory)
                OpenAPI.model_validate(document)
                target.write_text(json.dumps(document, indent=2) + "\n")
            return
        if (args.source / "openapi.json").is_file():
            api = OpenAPI.model_validate(original(args.source))
            write(args.output / "schema.json", driver.extract(api, args.release))
        else:
            for version, directory, api in versioned(args.source):
                result = driver.extract(api, args.release, version)
                write(args.output / f"{directory.name}.json", result)
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.error(str(error))


def write(target: Path, model: object) -> None:
    target.write_text(json.dumps(model, indent=2, sort_keys=True) + "\n")
