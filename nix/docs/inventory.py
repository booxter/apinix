"""Index the same evaluated options and model fields that readers see."""

import json
import sys
from pathlib import Path

from lxml import html


def index_table(table: html.HtmlElement, prefix: str, entries: dict) -> None:
    _, kind, notes = table.xpath("thead/tr/th/text()")
    for row in table.xpath("tbody/tr"):
        label, value, detail = row.findall("td")
        facts = {kind: value.text_content()}
        if notes != "Description":
            for br in detail.xpath(".//br"):
                br.tail = "\n" + (br.tail or "")
            facts[notes] = detail.text_content()
        for key in label.findall("code"):
            path = f"{prefix}.{key.text_content()}"
            if path in entries:
                raise ValueError(f"Duplicate reference field {path}")
            entries[path] = facts


def inventory(page: Path) -> dict:
    document = html.fromstring(page.read_bytes())
    entries = {}
    for heading in document.xpath("//article/h2[@id='setup'] | //article/h3"):
        group = heading.get("id").replace("-", ".", 1)
        if group != "setup":
            entries[group] = {}
        for element in heading.itersiblings():
            if element.tag in {"h2", "h3"}:
                break
            if element.tag == "table":
                index_table(element, group, entries)
            if element.tag == "details":
                prefix = f"{group} [{element.findtext('summary')}]"
                entries[prefix] = {}
                for table in element.findall("table"):
                    index_table(table, prefix, entries)
    if not entries:
        raise ValueError(f"Empty configuration reference {page}")
    return entries


def publish(root: Path) -> None:
    for manifest in root.glob("compare/*/versions.json"):
        for release in json.loads(manifest.read_bytes()):
            if release["configured"]:
                for view in ("options", "declarations"):
                    directory = root / view / release["path"]
                    fields = inventory(directory / "index.html")
                    (directory / "fields.json").write_text(json.dumps(fields))


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
