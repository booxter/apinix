from apinix_core.contract import Write
from apinix_core.model import Collection, Reference
from apinix_schema.fields import add_references, object_schema, properties
from apinix_schema.openapi import RequestFields, array_item
from apinix_schema.resources import collection, paired_settings

from .users import PAGES


def rules(fields: RequestFields) -> Collection:
    path = "/overrideRule"
    insert = Write(method="POST", path=path)
    write = Write(method="PUT", path=path + "/{ruleId}")
    model = paired_settings(fields, insert, write)
    options = properties(model)
    # Seerr matches rules by server and conditions. Actions can change in place.
    identity = [
        "radarrServiceId",
        "sonarrServiceId",
        "users",
        "genre",
        "language",
        "keywords",
    ]
    if not set(identity).issubset(options):
        raise ValueError("Missing override rule conditions")
    write["project"] = {name: name for name in properties(fields.request(write))}
    links = {
        name: Reference(resource=name, field=f"{name}ServiceId", many=False)
        for name in ("radarr", "sonarr")
    }
    add_references(options, links)
    users = {"userEmails": Reference(resource="users", field="users", many=True)}
    add_references(options, users, nonempty=True, unique=True)
    options["userEmails"]["description"] = (
        "Seerr user emails. Omit or use an empty list for all users."
    )
    options["genre"].update(
        dynamicChoices={"source": "genres", "many": True},
        description=(
            "English genre names or TMDB IDs, or comma-separated IDs. "
            "Radarr uses movie genres and Sonarr uses TV genres."
        ),
    )
    options["tags"].update(
        dynamicChoices={"source": "tags", "many": True},
        description="Tag labels or IDs on the selected server, or comma-separated IDs.",
    )
    options["profileName"] = {
        "type": "string",
        "minLength": 1,
        "dynamicChoices": {"source": "qualityProfiles", "field": "profileId"},
        "description": "Quality profile name on the selected Radarr or Sonarr server.",
    }
    return collection(
        path,
        identity,
        model,
        optionalIdentity=identity,
        unorderedIdentity=["users", "genre"],
        kind="overrideRule",
        requires={link["field"]: link["resource"] for link in links.values()},
        identifier="id",
        references=links | users,
        insert=insert,
        write=write,
    )


def sliders(fields: RequestFields) -> Collection:
    # PUT cannot change visibility or order. The array POST does both and
    # creates entries missing an ID. Built-ins have no title.
    path = "/settings/discover"
    write = Write(method="POST", path=path)
    item = array_item(fields.api, fields.request_model(write))
    options = properties(fields.field(item))
    options.pop("id")
    return collection(
        path,
        ["type", "title"],
        object_schema(
            options, required=["type"], on_create={"required": item.required}
        ),
        optionalIdentity=["title"],
        ordered=True,
        insert=write,
        write=write,
    )


def blocklist(fields: RequestFields) -> Collection:
    insert = Write(method="POST", path="/blocklist")
    model = fields.request(insert)
    options = properties(model)
    identity = ["mediaType", "tmdbId"]
    # The unique key identifies a block. The API has no update operation.
    for name, field in options.items():
        if name not in identity:
            field["createOnly"] = True
    links = {"userEmail": Reference(resource="users", field="user", many=False)}
    add_references(options, links)
    return collection(
        "/blocklist",
        identity,
        object_schema(
            options, required=identity, on_create={"required": model["required"]}
        ),
        pagination=PAGES,
        references=links,
        insert=insert,
    )
