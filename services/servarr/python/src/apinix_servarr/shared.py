VARIANTS = frozenset({"provider", "indexer", "specifications"})
HANDLER_KINDS = VARIANTS | {"profile", "delay"}
LANGUAGE_LISTS = {"language": "languages.json", "localization/options": "locales.json"}

CHOICE_FIELDS = ("items", "primaryAlbumTypes", "secondaryAlbumTypes", "releaseStatuses")
CHOICE_KEYS = ("quality", "albumType", "releaseStatus")

# These import list actions return integer IDs from the source server.
IMPORT_PROVIDERS = frozenset({"RadarrImport", "SonarrImport", "LidarrImport"})
IMPORT_ACTIONS = {"profileIds": "getProfiles", "tagIds": "getTags"}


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


def is_secret(widget: object, privacy: object) -> bool:
    return privacy != "normal" or widget == "password"
