from dataclasses import dataclass

import httpx

from ..collections import Lookup
from ..manifest import Collection
from ..reconcile import Settings
from ..records import mapping, rows


@dataclass
class Resource:
    client: httpx.Client
    model: Collection

    def identifier(self, row: Settings) -> str:
        identifier = row.get("Id")
        if not isinstance(identifier, str) or not identifier:
            raise ValueError(f"{self.model.name}: missing ID")
        return identifier


class ScheduledTasks(Resource):
    def read(self) -> object:
        return self.client.get(self.model.path).raise_for_status().json()

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        if "triggers" not in desired:
            return {}
        triggers = rows(desired["triggers"], key)
        for trigger in triggers:
            kind = trigger.get("Type")
            if not kind:
                raise ValueError(f"{key}: missing trigger type")
            if (
                kind in ("DailyTrigger", "WeeklyTrigger")
                and "TimeOfDayTicks" not in trigger
            ):
                raise ValueError(f"{key}: missing TimeOfDayTicks")
            if kind == "WeeklyTrigger" and "DayOfWeek" not in trigger:
                raise ValueError(f"{key}: missing DayOfWeek")
            if kind == "IntervalTrigger" and "IntervalTicks" not in trigger:
                raise ValueError(f"{key}: missing IntervalTicks")
        return {"Triggers": triggers}

    def write(self, current: Settings | None, fields: Settings) -> None:
        assert current is not None
        path = f"{self.model.path}/{self.identifier(current)}/Triggers"
        self.client.post(path, json=fields["Triggers"]).raise_for_status()


class Devices(Resource):
    def identifier(self, row: Settings) -> str:
        return str(row["DeviceId"])

    def read(self) -> object:
        result = []
        for key in self.model.entries:
            response = self.client.get(self.model.path, params={"id": key})
            # Jellyfin creates an options row only after a device is customized.
            if response.status_code != 404:
                result.append(mapping(response.raise_for_status().json(), key))
        return result

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        if not desired.get("CustomName"):
            raise ValueError(f"{key}: provide a device name")
        return {"DeviceId": key, **desired}

    def write(self, current: Settings | None, fields: Settings) -> None:
        params = {"id": self.identifier(fields)}
        self.client.post(self.model.path, params=params, json=fields).raise_for_status()


class ApiKeys(Resource):
    def read(self) -> object:
        payload = self.client.get(self.model.path).raise_for_status().json()
        # The listing includes every token. Keep only the application names.
        return [{"AppName": item["AppName"]} for item in rows(payload["Items"], "keys")]

    def identifier(self, row: Settings) -> str:
        return str(row["AppName"])

    def prepare(
        self,
        key: str,
        current: Settings | None,
        desired: Settings,
        lookup: Lookup,
        *,
        verify: bool,
    ) -> Settings:
        return {"AppName": key}

    def write(self, current: Settings | None, fields: Settings) -> None:
        self.client.post(
            self.model.path, params={"app": self.identifier(fields)}
        ).raise_for_status()
