"""Request contracts for handlers that merge or replace settings."""

from copy import deepcopy

from apinix_schema.components import Schema
from apinix_schema.enrich import child, credential, request
from apinix_schema.fields import properties

# Seerr's settings types do not mark credentials as passwords.
AGENTS = {
    "Discord": ("webhookUrl",),
    "Email": ("authPass", "pgpPrivateKey", "pgpPassword"),
    "Gotify": ("token",),
    "Ntfy": ("password", "token"),
    "Pushbullet": ("accessToken",),
    "Pushover": ("accessToken", "userToken"),
    "Slack": ("webhookUrl",),
    "Telegram": ("botAPI", "chatId"),
    "Webhook": ("webhookUrl", "authHeader", "customHeaders.value", "jsonPayload"),
    "Webpush": (),
}


def preferences(paths: Schema, schemas: Schema, events: Schema) -> None:
    general = child(schemas, "UserSettings")
    notifications = child(schemas, "DiscoveredUserSettingsNotificationsResponse")
    agents = properties(notifications)["notificationTypes"]
    for mask in properties(agents).values():
        mask.update(events)

    # The server returns the account identity and global defaults alongside
    # personal settings. Neither belongs to the user's editable preferences.
    for name in (
        "email",
        "globalMovieQuotaDays",
        "globalMovieQuotaLimit",
        "globalTvQuotaDays",
        "globalTvQuotaLimit",
    ):
        properties(general)[name]["readOnly"] = True
    for name in (
        "emailEnabled",
        "discordEnabled",
        "discordEnabledTypes",
        "telegramEnabled",
        "telegramBotUsername",
        "webPushEnabled",
    ):
        properties(notifications)[name]["readOnly"] = True
    for field in (
        "pushbulletAccessToken",
        "pushoverApplicationToken",
        "pushoverUserKey",
        "telegramChatId",
        "pgpKey",
    ):
        credential(notifications, field)

    properties(request(paths, "/user"))["password"] = {
        "type": "string",
        "format": "password",
        "writeOnly": True,
        "x-apinix-source": "server/routes/user/index.ts",
    }


def settings_request(
    paths: Schema, schemas: Schema, path: str, model: Schema, method: str = "post"
) -> None:
    # The handler takes its fields from the settings type. The bundled
    # validator still owns required and read-only annotations.
    original = request(paths, path, method)
    ref = original.get("$ref")
    if isinstance(ref, str):
        original = child(schemas, ref.split("/")[-1])
    contract = deepcopy(model)
    fields = properties(contract)
    for name, field in properties(original).items():
        if field.get("readOnly"):
            key = "serverId" if name == "serverID" else name
            fields[key]["readOnly"] = True
    if "required" in original:
        contract["required"] = original["required"]
    media = child(paths, path, method, "requestBody", "content", "application/json")
    media["schema"] = contract


def inputs(paths: Schema, schemas: Schema, events: Schema) -> None:
    credential(child(schemas, "DiscoveredProxySettings"), "password")
    for name in ("Main", "Jellyfin", "Tautulli", "Radarr", "Sonarr"):
        credential(child(schemas, f"Discovered{name}Settings"), "apiKey")
    for name in ("Main", "Network", "Plex", "Jellyfin", "Tautulli", "Radarr", "Sonarr"):
        model = child(schemas, f"Discovered{name}Settings")
        path = f"/settings/{name.lower()}"
        settings_request(paths, schemas, path, model)
        if name in {"Radarr", "Sonarr"}:
            settings_request(
                paths, schemas, path + "/{" + name.lower() + "Id}", model, "put"
            )

    for name, keys in AGENTS.items():
        component = "Config" if name == "Webpush" else name
        model = child(schemas, f"DiscoveredNotificationAgent{component}")
        properties(model)["types"].update(events)
        for key in keys:
            credential(model, f"options.{key}")
        settings_request(
            paths, schemas, f"/settings/notifications/{name.lower()}", model
        )
    preferences(paths, schemas, events)
