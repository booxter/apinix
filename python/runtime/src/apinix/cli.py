import argparse
import json
import sys
from pathlib import Path

import httpx

from .catalog import select
from .inventory import inventory
from .json_schema import declaration_schema
from .manifest import Manifest, RestartRequiredError, load_manifest
from .provision import provision, provision_command
from .report import Report
from .runner import Target, state_directory


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Reconcile application settings")
    commands = root.add_subparsers(dest="command", required=True)
    provision_command(
        commands.add_parser("provision", help="Initialize a fresh server")
    )
    for name in (
        "list-services",
        "list-versions",
        "schema",
        "validate",
        "preview",
        "apply",
    ):
        command = commands.add_parser(name)
        command.add_argument("--json", action="store_true")
        if name != "list-services":
            command.add_argument("service")
        if name.startswith("list-"):
            continue
        if name != "schema":
            command.add_argument("--config", type=Path, required=True)
        version = command.add_mutually_exclusive_group()
        version.add_argument("--package-version")
        command.add_argument("--api-version", type=int)
        command.add_argument("--strict", action="store_true")
        command.add_argument("--quiet-fallback", action="store_true")
        command.add_argument("--schema", type=Path, help=argparse.SUPPRESS)
        if name in {"preview", "apply"}:
            command.add_argument("--url", required=True)
            command.add_argument("--api-key-file", type=Path, required=True)
            version.add_argument("--detect-version", action="store_true")
            state = command.add_mutually_exclusive_group()
            state.add_argument("--state", type=Path, help=argparse.SUPPRESS)
            state.add_argument("--state-dir", type=Path)
        if name == "preview":
            command.add_argument("--check", action="store_true", help="Exit 3 on drift")
        if name == "apply":
            command.add_argument("--restart-marker", type=Path, help=argparse.SUPPRESS)
    return root


def resolve(args: argparse.Namespace) -> tuple[str, Path]:
    # The NixOS module has already selected and checked its exact schema.
    if args.schema:
        return args.service, args.schema
    if getattr(args, "detect_version", False):
        default = select(args.service, None, args.api_version, strict=True)
        target = Target(default.family, args.url, args.api_key_file, None)
        args.package_version = target.detect_version(default.api)
    choice = select(
        args.service,
        args.package_version,
        args.api_version,
        strict=args.strict,
        warn_fallback=not args.quiet_fallback,
    )
    for warning in choice.warnings:
        print(f"apinix: {warning}", file=sys.stderr)
    return choice.family, choice.schema


def validation_report(declaration: Manifest, *, machine: bool) -> str:
    if machine:
        report: dict[str, object] = {"valid": True}
        if declaration.skipped:
            report["skippedResourceFiles"] = declaration.skipped
        if declaration.skipped_settings:
            report["skippedSettingsFiles"] = declaration.skipped_settings
        return json.dumps(report)

    skipped = declaration.skipped + declaration.skipped_settings
    if skipped:
        return f"Valid (private files not checked: {', '.join(skipped)})"
    return "Valid"


def execute(args: argparse.Namespace) -> int:
    if args.command == "provision":
        print(f"Saved API key to {provision(args)}")
        return 0
    if args.command.startswith("list-"):
        print(inventory(getattr(args, "service", None), machine=args.json))
        return 0
    family, schema = resolve(args)
    if args.command == "schema":
        print(json.dumps(declaration_schema(json.loads(schema.read_bytes())), indent=2))
        return 0
    offline = args.command == "validate"
    declaration = load_manifest(schema, args.config, offline=offline)
    if offline:
        print(validation_report(declaration, machine=args.json))
        return 0
    preview = args.command == "preview"
    state = args.state
    if not args.schema:
        directory = args.state_dir or state_directory(args.service, args.url)
        if not preview:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        state = directory / "credentials.json"
    target = Target(family, args.url, args.api_key_file, state)
    changes = target.reconcile(declaration, preview=preview)
    restart = bool(state and state.with_name("restart-required").exists())
    report = Report(*changes, restart_required=restart)
    print(report.render(preview=preview, machine=args.json))
    if preview and args.check and (report.updated or report.created):
        return 3
    return 0


def run(args: argparse.Namespace) -> int:
    try:
        return execute(args)
    except RestartRequiredError:
        if args.command != "apply" or not args.restart_marker:
            raise
        args.restart_marker.touch()
        print("Restart required before continuing")
        return 0


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return run(args)
    except (
        KeyError,
        OSError,
        TypeError,
        ValueError,
        httpx.HTTPError,
        httpx.InvalidURL,
    ) as error:
        print(f"apinix: {error}", file=sys.stderr)
        return 1
