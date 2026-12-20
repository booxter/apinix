from .collections import Collection


def delay_fields(resource: Collection) -> None:
    """Lidarr 3.1.6 ships a pre-migration OpenAPI model. Its controller
    requires DelayProfileProtocolItemResource entries instead of flat flags.
    """
    fields = resource["settings"]["properties"]
    if not isinstance(fields, dict):
        raise TypeError("Expected delay profile properties")
    for key in (
        "enableUsenet",
        "enableTorrent",
        "preferredProtocol",
        "usenetDelay",
        "torrentDelay",
    ):
        del fields[key]

    fields["name"] = {"type": "string"}
    fields["items"] = {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "protocol": {"type": "string"},
                "allowed": {"type": "boolean"},
                "delay": {"type": "integer", "format": "int32", "minimum": 0},
            },
            "required": ["name", "protocol", "allowed", "delay"],
            "additionalProperties": False,
        },
    }
