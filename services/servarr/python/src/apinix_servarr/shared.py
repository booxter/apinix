VARIANTS = frozenset({"provider", "indexer", "specifications"})
HANDLER_KINDS = VARIANTS | {"profile", "delay"}
INVENTORIES = {
    "language": "languages.json",
    "localization/options": "locales.json",
    "indexer/categories": "categories.json",
}

CHOICE_FIELDS = ("items", "primaryAlbumTypes", "secondaryAlbumTypes", "releaseStatuses")
CHOICE_KEYS = ("quality", "albumType", "releaseStatus")

# These actions return integer IDs from the configured source.
_COMMON_ACTIONS = {"profileIds": "getProfiles", "tagIds": "getTags"}
_CATEGORIES = {
    "categories": "newznabCategories",
    "animeCategories": "newznabCategories",
}
CHOICE_ACTIONS = {
    ("indexer", "Newznab"): _CATEGORIES,
    ("indexer", "Torznab"): _CATEGORIES,
    ("importlist", "RadarrImport"): _COMMON_ACTIONS,
    ("importlist", "LidarrImport"): _COMMON_ACTIONS,
    # Modern Sonarr can still filter lists from older sources with language profiles.
    ("importlist", "SonarrImport"): _COMMON_ACTIONS
    | {"languageProfileIds": "getLanguageProfiles"},
}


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
