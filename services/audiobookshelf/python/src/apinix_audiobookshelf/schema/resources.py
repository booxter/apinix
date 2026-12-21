from apinix_core.contract import Write
from apinix_core.model import Collection
from apinix_schema.components import mapping
from apinix_schema.fields import object_schema, properties
from apinix_schema.openapi import RequestFields
from apinix_schema.resources import collection


def libraries(fields: RequestFields) -> Collection:
    path = "/api/libraries"
    write = Write(method="PATCH", path=path + "/{id}")
    model = fields.request(write)
    options = properties(model)
    options.pop("name")
    model.pop("required", None)

    # Creation takes paths. Replacing the list without existing IDs deletes
    # indexed items, so never send folders on a library update.
    folders = options["folders"]
    path_field = properties(mapping(folders["items"]))["fullPath"]
    folders.update(
        {
            "items": object_schema({"fullPath": path_field}, required=["fullPath"]),
            "createOnly": True,
        }
    )
    options["mediaType"]["immutable"] = True
    model["onCreate"] = {"required": ["folders"]}
    return collection(
        path,
        "name",
        model,
        identifier="id",
        envelope="libraries",
        kind="libraries",
        partial=True,
        insert=Write(method="POST", path=path),
        write=write,
    )
