---
name: vibe-port-manager
description: Use when starting, resuming, switching, or creating a vibe coding project that may run local dev servers and needs unique, remembered development ports across projects or conversations.
---

# Vibe Port Manager

## Overview

Use this skill before choosing or changing local development ports. It keeps one global port registry and one per-project snapshot so every vibe coding project receives a unique, predictable 10-port block.

Default files:
- Global Markdown registry: `~/.vibe-coding/ports.md`
- Global machine state: `~/.vibe-coding/ports.json`
- Project snapshot: `docs/vibe-ports.md`

## Required Workflow

1. Identify the current project root. Prefer the repository root; otherwise use the working directory the user means by "this project".
2. Run a read-only status check:
   ```bash
   python3 scripts/vibe_ports.py status --project-root /absolute/path/to/project
   ```
3. If `matched` is `true`, ask the user whether to reuse the existing project port block.
   - If yes, run `assign --decision reuse`.
   - If no, run `assign --decision new`; the old block becomes `historical` and is not reused automatically.
4. If `matched` is `false`, run `assign --decision new` without asking unless the user explicitly wants a different project identity.
5. Read the JSON result and use the returned active `record` as the source of truth for all dev-server ports.
6. Do not invent ports manually and do not modify project config files unless the user's current task also asks for that.

## Commands

Run commands from this skill folder, or replace `scripts/vibe_ports.py` with its absolute path.

### Check current project

```bash
python3 scripts/vibe_ports.py status --project-root /absolute/path/to/project
```

This does not create or modify `~/.vibe-coding` or project files.

### Assign or reuse ports

```bash
python3 scripts/vibe_ports.py assign --project-root /absolute/path/to/project --decision new
python3 scripts/vibe_ports.py assign --project-root /absolute/path/to/project --decision reuse
```

`assign` updates `~/.vibe-coding/ports.json`, regenerates `~/.vibe-coding/ports.md`, and writes `docs/vibe-ports.md` in the project.

### Regenerate documents only

```bash
python3 scripts/vibe_ports.py render --project-root /absolute/path/to/project
```

Use this after manually inspecting or restoring `ports.json`.

## Port Rules

Ports are allocated in 10-port blocks starting at `3100`.

| Offset | Role | Example for base 3100 |
|---:|---|---:|
| +0 | Frontend dev server | 3100 |
| +1 | API / backend server | 3101 |
| +2 | WebSocket / realtime server | 3102 |
| +3 | Storybook / docs server | 3103 |
| +4 | Database / admin UI | 3104 |
| +5 | Reserved | 3105 |
| +6 | Reserved | 3106 |
| +7 | Reserved | 3107 |
| +8 | Reserved | 3108 |
| +9 | Reserved | 3109 |

The next project receives `3110-3119`, then `3120-3129`, and so on. Historical blocks stay reserved.

## Project Identity

The script detects identity in this order:

1. Git repository root plus `remote.origin.url` when available.
2. Git repository root plus `no-remote` when the repo has no origin remote.
3. Absolute project path when the directory is not inside a Git repo.

When a command is run from a subdirectory, the Git repository root is still used as the project root.

## Conflict Handling

When assigning a new block, the script skips any block that is already in the registry or has a port currently accepting local connections. Skipped blocks are listed in `skipped_blocks` in the JSON output and documented through the regenerated registry.

## Interpreting Output

Use these fields first:

```json
{
  "action": "assigned",
  "record": {
    "base_port": 3100,
    "port_range": "3100-3109",
    "ports": [
      {"offset": 0, "port": 3100, "role": "frontend"},
      {"offset": 1, "port": 3101, "role": "api"}
    ]
  },
  "registry_doc": "~/.vibe-coding/ports.md",
  "project_doc": "docs/vibe-ports.md"
}
```

If `action` is `reused`, keep the returned existing block. If `action` is `assigned`, configure any new dev servers from the returned block.

## Common Mistakes

| Mistake | Correct behavior |
|---|---|
| Starting a new vibe coding conversation in an existing project and picking a fresh port immediately | Run `status` first and ask whether to reuse the old block. |
| Using framework defaults like `3000` without checking | Use the registry result; defaults are not authoritative. |
| Reusing a historical block for a new project | Do not reuse historical blocks automatically. |
| Editing only the project snapshot | Treat `~/.vibe-coding/ports.json` as machine state and regenerate docs with `render`. |
| Changing app config before assigning ports | Assign/reuse ports first, then update config only if the user requested config changes. |
