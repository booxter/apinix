CLIENT = 'MediaBrowser Client="Apinix", Device="NixOS", DeviceId="apinix", Version="1"'


def authorization(key: str) -> str:
    if '"' in key or "\\" in key:
        raise ValueError("Invalid Jellyfin API key")
    return f'{CLIENT}, Token="{key}"'
