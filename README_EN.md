# Vibe Port Manager

[中文文档](./README.md) | English

A local development port management Skill and CLI for vibe coding / agent coding workflows. It assigns each project a unique, predictable port block, keeps a global registry, and writes a per-project snapshot so multiple projects can run side by side without repeatedly colliding on ports.

## Use Cases

- Start a new vibe coding project and assign a stable group of development ports.
- Resume an existing project in a new agent conversation and decide whether to reuse its previous ports.
- Run several frontends, backends, docs sites, WebSocket services, or admin tools on the same machine.
- Keep project port usage documented for future conversations, teammates, and other tools.

## Features

- **Globally unique port blocks**: starts at `3100`; each project reserves 10 ports.
- **Fixed port roles**: frontend, API, WebSocket, Storybook/Docs, DB/Admin, and reserved ports have stable offsets.
- **Existing-project reuse flow**: detects previous project allocations before choosing whether to reuse or assign new ports.
- **Historical port retention**: when a project moves to a new block, the old block is marked `historical` and is not automatically reused.
- **Git-first project identity**: uses Git root plus `remote.origin.url` when available; falls back to absolute path outside Git repos.
- **Conflict skipping**: skips blocks already in the registry or currently accepting local connections.
- **Dual documentation output**: maintains both a global registry and a project-local snapshot.

## Repository Layout

```text
vibe-port-manager/
├── README.md
├── README_EN.md
├── LICENSE
├── SKILL.md
├── agents/
│   └── openai.yaml
└── scripts/
    └── vibe_ports.py
```

## Installation

### Option 1: Use as a generic Skill

Copy the entire `vibe-port-manager` folder into the skills directory supported by your agent / vibe coding tool.

For example, a Codex personal skills directory can be set up like this:

```bash
mkdir -p ~/.codex/skills
cp -R vibe-port-manager ~/.codex/skills/vibe-port-manager
```

If your tool does not support automatic Skill discovery, read `SKILL.md` directly and run the CLI manually.

### Option 2: Use only the CLI script

No third-party dependency is required. Python 3 is enough.

```bash
cd vibe-port-manager
python3 scripts/vibe_ports.py --help
```

## Quick Start

Assume your project directory is `/path/to/my-app`.

### 1. Check whether the project already has ports

```bash
python3 scripts/vibe_ports.py status --project-root /path/to/my-app
```

If `matched` is `true`, the project already has an active allocation. In a new agent conversation, ask the user whether to reuse the old block before assigning anything new.

### 2. Assign ports to a new project

```bash
python3 scripts/vibe_ports.py assign --project-root /path/to/my-app --decision new
```

The first allocation usually returns:

```text
3100-3109
```

### 3. Reuse ports for an existing project

```bash
python3 scripts/vibe_ports.py assign --project-root /path/to/my-app --decision reuse
```

### 4. Move an existing project to a new block

```bash
python3 scripts/vibe_ports.py assign --project-root /path/to/my-app --decision new
```

The old block is marked `historical`, and the project receives the next available block.

### 5. Regenerate documents only

```bash
python3 scripts/vibe_ports.py render --project-root /path/to/my-app
```

## Port Allocation Rules

By default, allocation starts at `3100`. Each project owns 10 consecutive ports:

| Offset | Purpose | Example when base = 3100 |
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

The second project gets `3110-3119`, the third project gets `3120-3129`, and so on.

## Generated Files

Running `assign` or `render` generates:

```text
~/.vibe-coding/ports.json      # machine-readable script state
~/.vibe-coding/ports.md        # human-readable global registry
<project>/docs/vibe-ports.md   # current project snapshot
```

Treat `~/.vibe-coding/ports.json` as the state source. Do not edit only the Markdown files. If you need to repair or migrate state, update the JSON and then run `render` to regenerate the documentation.

## Agent Workflow Rules

When an agent is about to start or change local development server ports, it should follow this workflow:

1. Run `status --project-root <project-path>` first.
2. If `matched=true`, ask whether to reuse the existing ports.
3. If the user chooses reuse, run `assign --decision reuse`.
4. If the user chooses not to reuse, run `assign --decision new`.
5. If this is a new project, run `assign --decision new` directly.
6. Use `record.ports` from the JSON output as the only source of truth for project configuration.
7. Do not rely on framework defaults such as `3000`, `5173`, or `8080`.

## JSON Output Example

```json
{
  "action": "assigned",
  "record": {
    "base_port": 3100,
    "port_range": "3100-3109",
    "ports": [
      {"offset": 0, "port": 3100, "role": "frontend", "label": "Frontend dev server"},
      {"offset": 1, "port": 3101, "role": "api", "label": "API / backend server"}
    ],
    "status": "active"
  },
  "registry_doc": "/Users/you/.vibe-coding/ports.md",
  "project_doc": "/path/to/my-app/docs/vibe-ports.md"
}
```

Common `action` values:

- `assigned`: a new port block was assigned.
- `reused`: an existing port block was reused.
- `rendered`: documentation was regenerated.
- `status`: status was checked without writing files.

## Environment Variables

| Variable | Description |
|---|---|
| `VIBE_PORT_HOME` | Override the global registry directory. Defaults to `~/.vibe-coding`. |
| `VIBE_PORT_NOW` | Inject a fixed timestamp, mainly for tests and reproducible output. |
| `VIBE_PORT_OCCUPIED_PORTS` | Simulate occupied ports for tests, for example `3100,3101`. |

## Local Verification

```bash
python3 scripts/vibe_ports.py --help
PYTHONPYCACHEPREFIX=/tmp/vibe-port-manager-pycache python3 -m py_compile scripts/vibe_ports.py
```

You can also test a complete allocation in temporary directories:

```bash
mkdir -p /tmp/vibe-demo-project
VIBE_PORT_HOME=/tmp/vibe-port-registry \
  python3 scripts/vibe_ports.py assign --project-root /tmp/vibe-demo-project --decision new
```

## Publishing to GitHub

Suggested repository name: `vibe-port-manager`.

Common GitHub publishing flow:

```bash
git init
git add README.md README_EN.md LICENSE SKILL.md agents scripts .gitignore
git commit -m "feat: open source vibe port manager"
git branch -M main
git remote add origin git@github.com:<your-name>/vibe-port-manager.git
git push -u origin main
```

Suggested GitHub repository description:

```text
A port registry Skill and CLI for vibe coding projects.
```

## License

This project is released under the [MIT License](./LICENSE). You may use, modify, distribute, and build upon it freely.
