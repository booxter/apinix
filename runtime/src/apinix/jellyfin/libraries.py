from ..reconcile import Settings, overlay
from ..records import mapping, merge_lists
from .resources import Resource


class Libraries(Resource):
    id_field = "ItemId"

    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        kind = desired.get("collectionType")
        options = mapping(desired.get("libraryOptions", {}), key)
        if current is None:
            if not kind or not options.get("PathInfos"):
                raise ValueError(
                    f"{key}: a new library needs collectionType and PathInfos"
                )
        elif kind and current.get("CollectionType") != kind:
            raise ValueError(f"{key}: cannot change library type")

        previous = mapping((current or {}).get("LibraryOptions", {}), key)
        options = merge_lists(previous, options, {"TypeOptions": "Type"})

        if current is None:
            return {"Name": key, "CollectionType": kind, "LibraryOptions": options}
        return {"LibraryOptions": options}

    def write(self, current: Settings | None, fields: Settings) -> None:
        body = overlay(current or {}, fields)
        options = {"LibraryOptions": body["LibraryOptions"]}
        if current is None:
            params = {
                "name": str(body["Name"]),
                "collectionType": str(body["CollectionType"]),
                "refreshLibrary": "true",
            }
            self.client.post(
                self.model.path, params=params, json=options
            ).raise_for_status()
        else:
            self.client.post(
                self.model.path + "/LibraryOptions",
                json={"Id": self.identifier(current), **options},
            ).raise_for_status()
