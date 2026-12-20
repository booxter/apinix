VARIANTS = frozenset({"provider", "indexer", "specifications"})
ADAPTERS = VARIANTS | {"profile", "delay"}

CHOICE_FIELDS = ("items", "primaryAlbumTypes", "secondaryAlbumTypes", "releaseStatuses")
CHOICE_KEYS = ("quality", "albumType", "releaseStatus")


def choice(item: dict[str, object]) -> dict[str, object]:
    for key in CHOICE_KEYS:
        value = item.get(key)
        if value is not None:
            if not isinstance(value, dict):
                raise TypeError(f"Expected an object for {key}")
            return value
    # A quality group has its own name and ID.
    return item


def choice_name(item: dict[str, object]) -> str:
    name = choice(item).get("name")
    if not isinstance(name, str) or not name:
        raise ValueError("Unnamed profile choice")
    return name


def is_secret(name: str, widget: object, privacy: object) -> bool:
    # Some providers advertise API keys as ordinary text boxes.
    return privacy != "normal" or widget == "password" or name.casefold() == "apikey"
