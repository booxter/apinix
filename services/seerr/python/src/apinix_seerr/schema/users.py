from apinix_core.contract import Pagination, Write
from apinix_core.model import Collection
from apinix_schema.fields import object_schema, properties, secret
from apinix_schema.openapi import RequestFields, protect
from apinix_schema.resources import collection

PAGES = Pagination(
    query="skip", offset=True, metadata="pageInfo", page="page", total="results"
)
BASE = "/user/{userId}/settings"


def users(fields: RequestFields) -> Collection:
    general = fields.posted(f"{BASE}/main")
    notifications = fields.posted(f"{BASE}/notifications")

    # The server returns the account identity and global defaults alongside
    # personal settings. Neither belongs to the user's editable preferences.
    for name in (
        "email",
        "globalMovieQuotaDays",
        "globalMovieQuotaLimit",
        "globalTvQuotaDays",
        "globalTvQuotaLimit",
    ):
        properties(general).pop(name)
    for name in (
        "emailEnabled",
        "discordEnabled",
        "discordEnabledTypes",
        "telegramEnabled",
        "telegramBotUsername",
        "webPushEnabled",
    ):
        properties(notifications).pop(name)
    for field in (
        "pushbulletAccessToken",
        "pushoverApplicationToken",
        "pushoverUserKey",
        "telegramChatId",
        "pgpKey",
    ):
        protect(notifications, field)
    permissions = properties(fields.posted(f"{BASE}/permissions"))["permissions"]
    settings = object_schema(
        {
            "general": general,
            "notifications": notifications,
            "permissions": permissions,
            # POST /user accepts an initial password or sends an invitation.
            # Require an explicit credential to avoid sending mail on creation.
            "passwordFile": secret(
                "password", "Initial local password file. Used only at creation."
            )
            | {"createOnly": True},
        },
        on_create={"required": ["passwordFile"]},
    )

    return collection(
        "/user",
        "email",
        settings,
        identifier="id",
        pattern="[^A-Z]+",
        envelope="results",
        pagination=PAGES,
        insert=Write(
            method="POST",
            path="/user",
            omit=["general", "notifications", "permissions"],
        ),
        readParts=["general", "notifications"],
        parts={
            "general": Write(method="POST", path=f"{BASE}/main", body="general"),
            "notifications": Write(
                method="POST", path=f"{BASE}/notifications", body="notifications"
            ),
            "permissions": Write(
                method="POST",
                path=f"{BASE}/permissions",
                project={"permissions": "permissions"},
            ),
        },
    )
