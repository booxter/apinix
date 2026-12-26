from typing import override

from apinix.choices import resolve_choices
from apinix.collections import Catalog
from apinix.reconcile import Settings
from apinix.records import indexed, mapping, rows
from apinix.resources import HttpCollection
from apinix_servarr.shared import CHOICE_ACTIONS, is_secret


def named_fields(resource: Settings) -> dict[str, Settings]:
    return indexed(resource.get("fields"))


class Providers(HttpCollection):
    @override
    def resolve_choices(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        _catalog: Catalog,
        /,
    ) -> Settings:
        implementation = str(
            desired.get("implementation", (current or {}).get("implementation"))
        )
        actions = CHOICE_ACTIONS.get((self.model.name, implementation))
        if not actions:
            return desired

        definitions = self.model.spec["fieldsByImplementation"].get(implementation, {})
        files = mapping(desired.get("secretFiles", {}), "secretFiles")
        for name in files:
            if "dynamicChoices" in definitions.get(name, {}):
                raise ValueError(f"Use fields.{name} to select choices")
        if "fields" not in desired:
            return desired
        fields = mapping(desired["fields"], "fields")

        def load(action: str) -> list[Settings]:
            if action not in actions.values():
                raise ValueError(f"Unsupported choice action: {action}")
            path = f"{self.model.spec['path']}/action/{action}"
            body = self.action_body(key, current, desired)
            response = self.client.post(path, json=body).raise_for_status()
            return rows(mapping(response.json(), action).get("options"), action)

        return desired | {"fields": resolve_choices(definitions, fields, load)}

    def action_body(
        self, key: str, current: Settings | None, desired: Settings
    ) -> Settings:
        # The action needs just the source connection. Other fields may still
        # contain names or depend on local resources awaiting creation.
        endpoint = (
            ("baseUrl", "apiPath") if self.model.name == "indexer" else ("baseUrl",)
        )

        def selected(group: str) -> Settings:
            values = mapping(desired.get(group, {}), group)
            return {k: values[k] for k in (*endpoint, "apiKey") if k in values}

        fields = selected("fields")
        files = selected("secretFiles")
        connection: Settings = {"fields": fields, "secretFiles": files}
        for selector in ("implementation", "templateName"):
            if selector in desired:
                connection[selector] = desired[selector]

        changes = self.prepare_fields(key, current, connection, verify=False)
        body = (current or {}) | changes
        if current and "apiKey" not in fields and "apiKey" not in files:
            before = named_fields(current)
            after = named_fields(body)
            if any(before[k].get("value") != after[k].get("value") for k in endpoint):
                raise ValueError("Supply an API key for lookup on a new source")
        return body


def tracker_templates(candidates: list[Settings], desired: Settings) -> list[Settings]:
    if "templateName" in desired:
        candidates = [
            item for item in candidates if item.get("name") == desired["templateName"]
        ]
    definition = mapping(desired.get("fields", {}), "fields").get("definitionFile")
    if definition is not None:
        candidates = [
            entry
            for entry in candidates
            if named_fields(entry).get("definitionFile", {}).get("value") == definition
        ]
    if len(candidates) > 1:
        raise ValueError(
            "Ambiguous indexer template. Set templateName or fields.definitionFile."
        )
    return candidates


def check_field(key: str, field: Settings, value: object) -> bool:
    if field.get("type") == "checkbox" and not isinstance(value, bool):
        raise TypeError(f"Expected a boolean for {key}")
    return is_secret(field.get("type"), field.get("privacy", "normal"))
