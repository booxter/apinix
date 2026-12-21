"""Describe installed services without loading their runtime adapters."""

import json

import msgspec

from .catalog import catalog, version_key


def inventory(service: str | None, *, machine: bool) -> str:
    installed = catalog()
    if service is None:
        names = sorted(installed)
        return json.dumps(names) if machine else "\n".join(names)
    if service not in installed:
        raise ValueError(f"Unknown service {service}")
    info = installed[service]
    if machine:
        return msgspec.json.encode(info).decode()
    lines = []
    for version in sorted(info.releases, key=version_key, reverse=True):
        release = info.releases[version]
        labels = []
        for api in release.available:
            if api is not None:
                label = f"v{api}"
                if api == release.default:
                    label += " (default)"
                if api not in release.tested:
                    label += " (untested)"
                labels.append(label)
        summary = version + (" (default)" if version == info.package_version else "")
        lines.append("  ".join([summary, *labels]))
    return "\n".join(lines)
