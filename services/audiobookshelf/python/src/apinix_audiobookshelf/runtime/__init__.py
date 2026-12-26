import json
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import ClassVar, override

import httpx

from apinix.collections import Catalog, Deferral, Lookup
from apinix.engine import Handler, Reconciliation, Service, SettingsResource
from apinix.manifest import Manifest, Section
from apinix.masked import Credentials
from apinix.operations import bind_path
from apinix.reconcile import Settings, SettingsPlan, plan_settings
from apinix.records import indexed, rows
from apinix.resources import HttpCollection

from .libraries import Libraries
from .lifecycle import ApiKeys, Providers
from .media import Feeds, Podcasts, Shares
from .membership import Membership


class Users(HttpCollection):
    @override
    def deferral(self, key: str, catalog: Catalog) -> Deferral | None:
        entry = self.model.entries.get(key, {})
        if not entry.get("providedByOpenID"):
            return None
        # Private resource files supply an embedded password under a different key.
        if "passwordFile" in entry:
            raise ValueError("OpenID users cannot declare passwords")

        user = catalog.rows["users"].get(key)
        if user is None:
            return Deferral("waiting for OpenID login")
        if not user.get("hasOpenIDLink"):
            raise ValueError("Expected an OpenID-linked account")
        return None

    @override
    def remove(self, row: Settings) -> None:
        if row["type"] == "root":
            raise ValueError("Cannot remove the root account")
        super().remove(row)

    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        result = super().fields(key, current, desired)
        result.pop("providedByOpenID", None)
        if result.pop("unlinkOpenID", False) and current:
            result["hasOpenIDLink"] = False
        if result.pop("managePassword", False):
            if not self.credentials or "passwordFile" not in desired:
                raise ValueError(f"{key}: managePassword requires passwordFile")
            value = self.credentials.read(desired["passwordFile"])
            if current and self.credentials.changed(
                "users", self.identifier(current), "password", value
            ):
                result["password"] = value
        return result

    @override
    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        result = super().prepare(key, current, desired, lookup, verify=verify)
        if verify:
            # The server invalidates sessions and never returns password hashes.
            result.pop("password", None)
        return result

    @override
    def write(self, current: Settings | None, fields: Settings) -> None:
        if (
            current
            and fields.pop("hasOpenIDLink", None) is False
            and current["hasOpenIDLink"]
        ):
            path = bind_path("/api/users/{id}/openid-unlink", self.identifier(current))
            self.client.patch(path).raise_for_status()
        # UserController processes list changes only inside its permissions block.
        if current and {"librariesAccessible", "itemTagsSelected"} & fields.keys():
            fields = {"permissions": {}, **fields}
        super().write(current, fields)


class Notifications(HttpCollection):
    @override
    def fields(self, key: str, current: Settings | None, desired: Settings) -> Settings:
        fields = super().fields(key, current, desired)
        value = fields.get("urls")
        if isinstance(value, str):
            urls = json.loads(value)
            if (
                not isinstance(urls, list)
                or not urls
                or not all(isinstance(url, str) and url for url in urls)
            ):
                raise ValueError(f"{key}: expected a nonempty JSON array of URLs")
            fields["urls"] = urls
        return fields


def device_users(client: httpx.Client) -> Callable[[str], object]:
    users = indexed(
        client.get("/api/users").raise_for_status().json()["users"], "username"
    )

    def lookup(name: str) -> object:
        if name not in users:
            raise ValueError("Unknown device user")
        return users[name]["id"]

    return lookup


def device_plan(
    client: httpx.Client, section: Section, lookup: Callable[[str], object]
) -> SettingsPlan:
    devices = []
    for row in rows(section.desired["ereaderDevices"], "ereaderDevices"):
        device = row.copy()
        names = device.pop("userNames", None)
        if isinstance(names, list):
            device["users"] = [lookup(name) for name in names]
        devices.append(device)
    return plan_settings(
        SettingsResource(client, section), {"ereaderDevices": devices}, partial=True
    )


def plan_devices(plan: Reconciliation, client: httpx.Client, section: Section) -> None:
    accounts = next(
        (item for item in plan.collections if item.resource.model.name == "users"), None
    )
    field = "email.ereaderDevices"

    if accounts is None:
        preview = device_users(client)
    else:

        def preview(name: str) -> object:
            # Keep checking the rest of the list for undeclared or removed users.
            if wait := accounts.deferred.get(name):
                plan.deferred_settings[field] = wait
            return accounts.catalog.preview("users", name)

    devices = device_plan(client, section, preview)
    if devices.changes and field not in plan.deferred_settings:
        # Resolve newly assigned IDs after user creation, never during preview.
        def apply_devices(connection: httpx.Client) -> None:
            lookup = (
                partial(accounts.catalog.lookup, "users")
                if accounts
                else device_users(connection)
            )
            device_plan(connection, section, lookup).apply()

        plan.finalizers[field] = apply_devices


class Audiobookshelf(Service):
    @override
    def plan(self, client: httpx.Client, declaration: Manifest) -> Reconciliation:
        sections = []
        deferred = None
        for section in declaration.sections:
            devices = rows(section.desired.get("ereaderDevices", []), "devices")
            if any("userNames" in device for device in devices):
                deferred = section
                other = section.desired.copy()
                del other["ereaderDevices"]
                if other:
                    sections.append(replace(section, desired=other))
            else:
                sections.append(section)
        result = super().plan(client, replace(declaration, sections=sections))
        if deferred:
            plan_devices(result, client, deferred)
        return result

    handlers: ClassVar[dict[str, Handler]] = {
        "libraries": Libraries,
        "users": Users,
        "notifications": Notifications,
        "apiKeys": ApiKeys,
        "providers": Providers,
        "podcasts": Podcasts,
        "feeds": Feeds,
        "shares": Shares,
        "membership": Membership,
    }


def run(
    url: str, declaration: Manifest, key: str, state: Path | None, *, preview: bool
) -> tuple[list[str], list[str]]:
    marker = state.with_name("restart-required") if state else None
    service = Audiobookshelf(
        restart_marker=marker, credentials=Credentials(state, key.encode())
    )
    return service.run(
        url, {"Authorization": f"Bearer {key}"}, declaration, preview=preview
    )
