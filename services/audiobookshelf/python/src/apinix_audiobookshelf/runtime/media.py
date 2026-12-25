from datetime import datetime
from pathlib import PurePosixPath
from typing import override

import httpx

from apinix.operations import bind_path
from apinix.reconcile import Settings, differences, overlay
from apinix.records import mapping, rows
from apinix.resources import HttpCollection


class Podcasts(HttpCollection):
    @override
    def read(self) -> list[Settings]:
        result = []
        for library in super().read():
            if library["mediaType"] != "podcast":
                continue
            path = bind_path("/api/libraries/{id}/items", self.identifier(library))
            data = self.client.get(path).raise_for_status().json()
            items = rows(data["results"], "podcasts")
            if len(items) != data["total"]:
                raise ValueError("Incomplete podcast library")
            result.extend(item for item in items if item["path"] in self.model.entries)
        return result

    def folder(self, fields: Settings) -> object:
        path = PurePosixPath(str(fields["path"]))
        library = bind_path("/api/libraries/{id}", str(fields["libraryId"]))
        data = self.client.get(library).raise_for_status().json()
        candidates = [
            folder["id"]
            for folder in rows(data["folders"], "folders")
            if PurePosixPath(str(folder["fullPath"])) in path.parents
            and fields.get("folderId", folder["id"]) == folder["id"]
        ]
        if data["mediaType"] != "podcast" or ".." in path.parts or len(candidates) != 1:
            raise ValueError("Expected one podcast folder containing the path")
        return candidates[0]

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        if current is None:
            fields["folderId"] = self.folder(fields)
        super().write(current, fields)

    @override
    def finish_insert(self, row: Settings, response: httpx.Response) -> None:
        created = mapping(response.json(), "podcast")
        # Retention limits are accepted only by the media update handler.
        if differences(created, {"media": row["media"]}):
            super().write(created, {"media": row["media"]})


class Replaceable(HttpCollection):
    custom_writes = True

    @override
    def validate(self) -> None:
        super().validate()
        if "remove" not in self.model.spec:
            raise ValueError(f"{self.model.name}: missing removal operation")

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        result = super().fields(key, current, desired)
        replace = result.pop("replace", False)
        if current and differences(current, result) and not replace:
            raise ValueError(f"{key}: changes require replace")
        return result


class Shares(Replaceable):
    def book(self, key: str) -> Settings:
        path = bind_path(self.model.spec["path"], key)
        params = {"expanded": "1", "include": "share"}
        item = self.client.get(path, params=params).raise_for_status().json()
        if item["mediaType"] != "book" or "mediaItemShare" not in item:
            raise ValueError(f"{key}: authenticated book share readback required")
        return mapping(item, key)

    @override
    def read(self) -> list[Settings]:
        result = []
        for key in self.model.entries:
            share = self.book(key)["mediaItemShare"]
            if share:
                row = mapping(share, key)
                expires = row.get("expiresAt")
                if isinstance(expires, str):
                    row["expiresAt"] = round(
                        datetime.fromisoformat(expires).timestamp() * 1000
                    )
                elif expires is None:
                    # ShareController stores the client's zero as a null date.
                    row["expiresAt"] = 0
                result.append({"libraryItemId": key, **row})
        return result

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        row = overlay(current or {}, fields)
        key = str(row["libraryItemId"])
        media = mapping(self.book(key)["media"], key)
        payload = {
            name: row[name]
            for name in ("slug", "expiresAt", "isDownloadable")
            if row.get(name) is not None
        }
        payload.update(mediaItemId=media["id"], mediaItemType="book")
        if current:
            self.remove(current)
        self.client.post("/api/share/mediaitem", json=payload).raise_for_status()


class Feeds(Replaceable):
    @override
    def read(self) -> list[Settings]:
        feeds = super().read()
        for feed in feeds:
            feed["metadataDetails"] = feed["meta"]
        return feeds

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        row = overlay(current or {}, fields)
        kind = {"libraryItem": "item", "collection": "collection", "series": "series"}[
            str(row["entityType"])
        ]
        path = bind_path(f"/api/feeds/{kind}/{{id}}/open", str(row["entityId"]))
        options = {name: row[name] for name in ("slug", "serverAddress")}
        if "metadataDetails" in row:
            options["metadataDetails"] = row["metadataDetails"]
        if current:
            self.remove(current)
        self.client.post(path, json=options).raise_for_status()
