#!/usr/bin/env python3
"""Manage deterministic port blocks for vibe coding projects."""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


START_PORT = 3100
BLOCK_SIZE = 10
REGISTRY_ENV = "VIBE_PORT_HOME"
NOW_ENV = "VIBE_PORT_NOW"
OCCUPIED_PORTS_ENV = "VIBE_PORT_OCCUPIED_PORTS"

PORT_ROLES = [
    ("frontend", "Frontend dev server"),
    ("api", "API / backend server"),
    ("websocket", "WebSocket / realtime server"),
    ("storybook-docs", "Storybook / docs server"),
    ("db-admin", "Database / admin UI"),
    ("reserved-5", "Reserved"),
    ("reserved-6", "Reserved"),
    ("reserved-7", "Reserved"),
    ("reserved-8", "Reserved"),
    ("reserved-9", "Reserved"),
]


@dataclass(frozen=True)
class ProjectIdentity:
    name: str
    root: str
    git_root: Optional[str]
    git_remote: Optional[str]
    identity_kind: str
    identity_key: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "root": self.root,
            "git_root": self.git_root,
            "git_remote": self.git_remote,
            "identity": {
                "kind": self.identity_kind,
                "key": self.identity_key,
            },
        }


def now_iso() -> str:
    injected = os.environ.get(NOW_ENV)
    if injected:
        return injected
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def registry_dir() -> Path:
    configured = os.environ.get(REGISTRY_ENV)
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".vibe-coding"


def registry_json_path() -> Path:
    return registry_dir() / "ports.json"


def registry_markdown_path() -> Path:
    return registry_dir() / "ports.md"


def run_git(project_root: Path, *args: str) -> Optional[str]:
    try:
        result = subprocess.run(
            ["git", "-C", str(project_root), *args],
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    if result.returncode != 0:
        return None
    value = result.stdout.strip()
    return value or None


def detect_project(project_root_arg: str) -> ProjectIdentity:
    project_root = Path(project_root_arg).expanduser().resolve()
    git_root_value = run_git(project_root, "rev-parse", "--show-toplevel")
    if git_root_value:
        git_root = str(Path(git_root_value).resolve())
        git_remote = run_git(Path(git_root), "config", "--get", "remote.origin.url")
        root = git_root
        remote_part = git_remote or "no-remote"
        identity_key = f"git-root:{git_root}|remote:{remote_part}"
        identity_kind = "git"
    else:
        git_root = None
        git_remote = None
        root = str(project_root)
        identity_key = f"path:{root}"
        identity_kind = "path"

    return ProjectIdentity(
        name=Path(root).name,
        root=root,
        git_root=git_root,
        git_remote=git_remote,
        identity_kind=identity_kind,
        identity_key=identity_key,
    )


def empty_registry() -> Dict[str, Any]:
    return {
        "version": 1,
        "settings": {
            "start_port": START_PORT,
            "block_size": BLOCK_SIZE,
            "registry_doc": str(registry_markdown_path()),
            "project_snapshot": "docs/vibe-ports.md",
            "roles": [
                {"offset": offset, "role": role, "label": label}
                for offset, (role, label) in enumerate(PORT_ROLES)
            ],
        },
        "projects": [],
    }


def load_registry() -> Dict[str, Any]:
    path = registry_json_path()
    if not path.exists():
        return empty_registry()
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("version", 1)
    data.setdefault("settings", empty_registry()["settings"])
    data.setdefault("projects", [])
    return data


def write_registry(registry: Dict[str, Any]) -> None:
    path = registry_json_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def ports_for_base(base_port: int) -> List[Dict[str, Any]]:
    return [
        {
            "offset": offset,
            "port": base_port + offset,
            "role": role,
            "label": label,
        }
        for offset, (role, label) in enumerate(PORT_ROLES)
    ]


def range_label(base_port: int) -> str:
    return f"{base_port}-{base_port + BLOCK_SIZE - 1}"


def find_active_project(
    registry: Dict[str, Any], project: ProjectIdentity
) -> Optional[Dict[str, Any]]:
    for record in registry.get("projects", []):
        if (
            record.get("status") == "active"
            and record.get("identity", {}).get("key") == project.identity_key
        ):
            return record
    return None


def find_any_project_matches(
    registry: Dict[str, Any], project: ProjectIdentity
) -> List[Dict[str, Any]]:
    return [
        record
        for record in registry.get("projects", [])
        if record.get("identity", {}).get("key") == project.identity_key
    ]


def port_is_free(port: int) -> bool:
    simulated_occupied = {
        int(value.strip())
        for value in os.environ.get(OCCUPIED_PORTS_ENV, "").split(",")
        if value.strip().isdigit()
    }
    if port in simulated_occupied:
        return False

    checks: List[Tuple[int, Tuple[Any, ...]]] = [
        (socket.AF_INET, ("127.0.0.1", port)),
    ]
    if socket.has_ipv6:
        checks.append((socket.AF_INET6, ("::1", port, 0, 0)))

    for family, address in checks:
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(0.05)
        try:
            if sock.connect_ex(address) == 0:
                return False
        except OSError:
            # If the platform cannot probe this address family, do not treat
            # the probe itself as an occupied development port.
            continue
        finally:
            sock.close()
    return True


def occupied_ports_in_block(base_port: int) -> List[int]:
    occupied = []
    for port in range(base_port, base_port + BLOCK_SIZE):
        if not port_is_free(port):
            occupied.append(port)
    return occupied


def block_overlaps_record(base_port: int, record: Dict[str, Any]) -> bool:
    other_base = int(record["base_port"])
    return not (
        base_port + BLOCK_SIZE - 1 < other_base
        or other_base + BLOCK_SIZE - 1 < base_port
    )


def allocate_block(registry: Dict[str, Any]) -> Tuple[int, List[Dict[str, Any]]]:
    skipped: List[Dict[str, Any]] = []
    base_port = START_PORT
    projects = registry.get("projects", [])

    while True:
        if base_port + BLOCK_SIZE - 1 > 65535:
            raise RuntimeError("no free port block found before port 65535")

        blocking_records = [
            record for record in projects if block_overlaps_record(base_port, record)
        ]
        if blocking_records:
            skipped.append(
                {
                    "base_port": base_port,
                    "port_range": range_label(base_port),
                    "reason": "reserved in registry",
                    "projects": [
                        {
                            "name": record.get("name"),
                            "status": record.get("status"),
                            "port_range": record.get("port_range"),
                        }
                        for record in blocking_records
                    ],
                }
            )
            base_port += BLOCK_SIZE
            continue

        occupied = occupied_ports_in_block(base_port)
        if occupied:
            skipped.append(
                {
                    "base_port": base_port,
                    "port_range": range_label(base_port),
                    "reason": "port occupied by local process",
                    "occupied_ports": occupied,
                }
            )
            base_port += BLOCK_SIZE
            continue

        return base_port, skipped


def make_record(project: ProjectIdentity, base_port: int, note: Optional[str]) -> Dict[str, Any]:
    timestamp = now_iso()
    notes = [note] if note else []
    return {
        "id": str(uuid.uuid4()),
        "name": project.name,
        "root": project.root,
        "git_root": project.git_root,
        "git_remote": project.git_remote,
        "identity": {
            "kind": project.identity_kind,
            "key": project.identity_key,
        },
        "base_port": base_port,
        "port_range": range_label(base_port),
        "ports": ports_for_base(base_port),
        "status": "active",
        "created_at": timestamp,
        "updated_at": timestamp,
        "notes": notes,
    }


def active_records(registry: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        record
        for record in registry.get("projects", [])
        if record.get("status") == "active"
    ]


def sorted_records(registry: Dict[str, Any]) -> List[Dict[str, Any]]:
    return sorted(
        registry.get("projects", []),
        key=lambda item: (int(item.get("base_port", 0)), item.get("name", "")),
    )


def markdown_escape(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def render_registry_markdown(
    registry: Dict[str, Any], current_project: ProjectIdentity
) -> str:
    records = sorted_records(registry)
    current = find_active_project(registry, current_project)
    lines: List[str] = [
        "# Vibe Coding Port Registry",
        "",
        f"Updated: {now_iso()}",
        "",
        "## Current project",
        "",
    ]

    if current:
        lines.extend(
            [
                f"- Project: `{current['name']}`",
                f"- Root: `{current['root']}`",
                f"- Identity: `{current['identity']['key']}`",
                f"- Active port range: `{current['port_range']}`",
            ]
        )
    else:
        lines.append("- No active port block is assigned to the current project.")

    lines.extend(
        [
            "",
            "## Port role convention",
            "",
            "| Offset | Role | Label |",
            "|---:|---|---|",
        ]
    )
    for offset, (role, label) in enumerate(PORT_ROLES):
        lines.append(f"| +{offset} | `{role}` | {label} |")

    lines.extend(
        [
            "",
            "## All project allocations",
            "",
            "| Status | Project | Range | Frontend | API | WebSocket | Docs | DB/Admin | Root | Identity |",
            "|---|---|---:|---:|---:|---:|---:|---:|---|---|",
        ]
    )
    if records:
        for record in records:
            ports = {item["offset"]: item["port"] for item in record.get("ports", [])}
            lines.append(
                "| {status} | {name} | {range} | {frontend} | {api} | {ws} | {docs} | {db} | {root} | {identity} |".format(
                    status=markdown_escape(record.get("status")),
                    name=markdown_escape(record.get("name")),
                    range=markdown_escape(record.get("port_range")),
                    frontend=ports.get(0, ""),
                    api=ports.get(1, ""),
                    ws=ports.get(2, ""),
                    docs=ports.get(3, ""),
                    db=ports.get(4, ""),
                    root=markdown_escape(f"`{record.get('root')}`"),
                    identity=markdown_escape(f"`{record.get('identity', {}).get('key')}`"),
                )
            )
    else:
        lines.append("| - | No projects yet | - | - | - | - | - | - | - | - |")

    if current:
        lines.extend(
            [
                "",
                "## Current project detailed ports",
                "",
                "| Port | Role | Label |",
                "|---:|---|---|",
            ]
        )
        for port in current.get("ports", []):
            lines.append(
                f"| {port['port']} | `{markdown_escape(port['role'])}` | {markdown_escape(port['label'])} |"
            )

    historical = [
        record for record in records if record.get("status") == "historical"
    ]
    if historical:
        lines.extend(
            [
                "",
                "## Historical allocations",
                "",
                "Historical ranges are retained and not reused automatically.",
                "",
                "| Project | Historical range | Replaced at | Notes |",
                "|---|---:|---|---|",
            ]
        )
        for record in historical:
            lines.append(
                "| {name} | {range} | {updated} | {notes} |".format(
                    name=markdown_escape(record.get("name")),
                    range=markdown_escape(record.get("port_range")),
                    updated=markdown_escape(record.get("updated_at")),
                    notes=markdown_escape("; ".join(record.get("notes", []))),
                )
            )

    lines.append("")
    return "\n".join(lines)


def write_markdown_docs(registry: Dict[str, Any], current_project: ProjectIdentity) -> None:
    markdown = render_registry_markdown(registry, current_project)
    global_doc = registry_markdown_path()
    global_doc.parent.mkdir(parents=True, exist_ok=True)
    global_doc.write_text(markdown, encoding="utf-8")

    project_doc = Path(current_project.root) / "docs" / "vibe-ports.md"
    project_doc.parent.mkdir(parents=True, exist_ok=True)
    project_doc.write_text(markdown, encoding="utf-8")


def command_status(args: argparse.Namespace) -> Dict[str, Any]:
    project = detect_project(args.project_root)
    registry = load_registry()
    active = find_active_project(registry, project)
    matches = find_any_project_matches(registry, project)
    return {
        "action": "status",
        "matched": active is not None,
        "project": project.to_dict(),
        "active_record": active,
        "all_matches": matches,
        "registry_json": str(registry_json_path()),
        "registry_doc": str(registry_markdown_path()),
        "project_doc": str(Path(project.root) / "docs" / "vibe-ports.md"),
    }


def command_assign(args: argparse.Namespace) -> Dict[str, Any]:
    project = detect_project(args.project_root)
    registry = load_registry()
    active = find_active_project(registry, project)
    skipped: List[Dict[str, Any]] = []

    if active and args.decision == "reuse":
        active["updated_at"] = now_iso()
        action = "reused"
        record = active
    else:
        if active and args.decision == "new":
            active["status"] = "historical"
            active["updated_at"] = now_iso()
            notes = active.setdefault("notes", [])
            notes.append("Replaced because user chose not to reuse this port block.")

        base_port, skipped = allocate_block(registry)
        record = make_record(project, base_port, "Assigned by vibe-port-manager.")
        registry.setdefault("projects", []).append(record)
        action = "assigned"

    write_registry(registry)
    write_markdown_docs(registry, project)
    return {
        "action": action,
        "project": project.to_dict(),
        "record": record,
        "skipped_blocks": skipped,
        "registry_json": str(registry_json_path()),
        "registry_doc": str(registry_markdown_path()),
        "project_doc": str(Path(project.root) / "docs" / "vibe-ports.md"),
    }


def command_render(args: argparse.Namespace) -> Dict[str, Any]:
    project = detect_project(args.project_root)
    registry = load_registry()
    write_markdown_docs(registry, project)
    return {
        "action": "rendered",
        "project": project.to_dict(),
        "matched": find_active_project(registry, project) is not None,
        "registry_doc": str(registry_markdown_path()),
        "project_doc": str(Path(project.root) / "docs" / "vibe-ports.md"),
    }


def print_json(payload: Dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage unique development port blocks for vibe coding projects."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    status = subparsers.add_parser(
        "status", help="Check whether a project already has an active port block."
    )
    status.add_argument("--project-root", required=True, help="Project root or subdirectory.")
    status.set_defaults(func=command_status)

    assign = subparsers.add_parser(
        "assign", help="Assign a new block or reuse an existing project block."
    )
    assign.add_argument("--project-root", required=True, help="Project root or subdirectory.")
    assign.add_argument(
        "--decision",
        required=True,
        choices=["reuse", "new"],
        help="Use reuse for an existing project only after user confirmation; use new otherwise.",
    )
    assign.set_defaults(func=command_assign)

    render = subparsers.add_parser(
        "render", help="Regenerate Markdown documents from the JSON registry."
    )
    render.add_argument("--project-root", required=True, help="Project root or subdirectory.")
    render.set_defaults(func=command_render)

    return parser


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = args.func(args)
    except Exception as exc:  # pragma: no cover - keeps CLI errors readable.
        print(f"vibe_ports.py: error: {exc}", file=sys.stderr)
        return 1
    print_json(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
