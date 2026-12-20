from enum import StrEnum


class PluginStatus(StrEnum):
    ACTIVE = "Active"
    DISABLED = "Disabled"
    RESTART = "Restart"
    # Both names are members of Jellyfin's published PluginStatus enum.
    SUPERSEDED = "Superseded"
    SUPERCEDED = "Superceded"
