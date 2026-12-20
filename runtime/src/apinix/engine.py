from dataclasses import dataclass
from functools import partial

import httpx

from .client import connect, retry_read
from .collections import Plan, apply_plans, plan_collections
from .manifest import Collection, Manifest, Section
from .reconcile import Settings, plan_settings
from .records import mapping, merge_lists
from .resources import HttpCollection


@dataclass
class SettingsResource:
    client: httpx.Client
    section: Section

    def read(self) -> Settings:
        response = retry_read(
            lambda: self.client.get(self.section.path).raise_for_status()
        )
        row = mapping(response.json(), self.section.name)
        if "{id}" in self.section.write.path and type(row.get("id")) is not int:
            raise ValueError("Expected a settings object with a numeric ID")
        return row

    def write(self, settings: Settings) -> None:
        identifier = settings.get("id")
        self.section.write.send(
            self.client, settings, identifier if isinstance(identifier, int) else None
        )


class Service:
    def collection(self, client: httpx.Client, model: Collection) -> HttpCollection:
        return HttpCollection(client, model)

    def plan(self, plans: list[Plan]) -> list[str]:
        return []

    def finish(self, client: httpx.Client) -> None:
        """Commit service-specific state after all resources have converged."""

    def run(
        self, url: str, headers: dict[str, str], declaration: Manifest, preview: bool
    ) -> tuple[list[str], list[str]]:
        with connect(url, headers) as client:
            plans = retry_read(
                lambda: plan_collections(
                    self.collection(client, model) for model in declaration.collections
                )
            )
            extra = self.plan(plans)
            settings = []
            changes: list[str] = []
            # Finish every initial read before allowing the first mutation.
            try:
                for section in declaration.sections:
                    resource = SettingsResource(client, section)
                    plan = plan_settings(
                        resource,
                        section.desired,
                        partial(merge_lists, identities=section.lists),
                    )
                    settings.append((section, plan))
                    changes.extend(f"{section.name}.{field}" for field in plan.changes)
                if not preview:
                    for section, plan in settings:
                        plan.apply()
            except (ValueError, httpx.HTTPError) as error:
                raise ValueError(f"{section.name}: {error}") from error

            updated, created = apply_plans(plans, preview=preview)
            if not preview:
                self.finish(client)
            return changes + extra + updated, created
