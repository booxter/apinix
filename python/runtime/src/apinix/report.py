import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Report:
    updated: list[str]
    created: list[str]
    restart_required: bool = False

    def render(self, *, preview: bool, machine: bool) -> str:
        if machine:
            return json.dumps({"preview": preview, **asdict(self)})
        lines = []
        if self.updated:
            action = "Would update" if preview else "Updated"
            lines.append(f"{action} {', '.join(self.updated)}")
        if self.created:
            action = "Would create" if preview else "Created"
            lines.append(f"{action} {', '.join(self.created)}")
        if not lines:
            lines.append("No changes")
        if self.restart_required:
            lines.append("Restart required")
        return "\n".join(lines)
