"""Express only describes the registered download controls and date format."""

from pathlib import Path

from apinix_core.model import Collection, Section
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import settings_section


def configuration(
    fields: RequestFields, _source: Path
) -> tuple[dict[str, Section], dict[str, Collection]]:
    result = settings_section(fields, "/settings")
    result["partial"] = True
    options = properties(result["settings"])
    result["settings"] = object_schema(
        {key: options[key] for key in ("dateTimeFormat", "integrations")}
    )
    return {"server": result}, {}
