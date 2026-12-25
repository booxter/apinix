"""Publish the installed declaration schemas alongside checked examples."""

import json
import sys
from pathlib import Path

from ruamel.yaml import YAML

from apinix.catalog import select
from apinix.json_schema import declaration_schema
from apinix.manifest import load_manifest


def publish(index: Path) -> None:
    yaml = YAML(typ="safe", pure=True)
    yaml.default_flow_style = False
    for directory, entry in json.loads(index.read_bytes()).items():
        release = select(
            entry["name"], entry["packageVersion"], entry["version"], strict=True
        )
        schema = declaration_schema(json.loads(release.schema.read_bytes()))
        target = Path("docs", directory)
        target.joinpath("schema.json").write_text(json.dumps(schema, indent=2))
        example = target / "example.yaml"
        yaml.dump(entry["config"], example)
        load_manifest(release.schema, example, offline=True)


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
