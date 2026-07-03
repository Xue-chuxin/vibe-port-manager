# Vibe Port Manager

[English](./README_EN.md) | 中文

一个给 vibe coding / agent coding 工作流使用的本地开发端口管理 Skill。它会为每个项目分配互不冲突、按顺序递增的端口段，并在全局与项目内生成端口台账文档，避免多个项目同时开发时反复撞端口。

## 适用场景

- 新建 vibe coding 项目时，需要自动分配一组开发端口。
- 已有项目开启新对话时，需要询问是否沿用旧端口。
- 同一台机器上同时跑多个前端、后端、文档站、WebSocket 服务。
- 希望把每个项目使用的端口记录到文档里，方便后续对话、团队成员或其他工具查看。

## 功能特性

- **全局唯一端口段**：默认从 `3100` 开始，每个项目预留 10 个端口。
- **固定端口角色**：前端、API、WebSocket、Storybook/Docs、DB/Admin 与预留端口都有固定位置。
- **已有项目复用提醒**：再次进入同一项目时，先检测旧端口，再决定复用或分配新端口。
- **历史端口保留**：如果已有项目选择不用旧端口，旧端口会标记为 `historical`，不会立刻被其他项目复用。
- **Git 优先识别项目**：优先使用 Git 根目录和 `remote.origin.url` 识别项目；无 Git 时使用绝对路径。
- **端口冲突跳过**：分配新端口段时，会跳过已登记或本机正在监听的端口段。
- **双文档输出**：同时维护全局台账和项目内快照。

## 目录结构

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

## 安装方式

### 方式一：作为通用 Skill 使用

把整个 `vibe-port-manager` 文件夹复制到你的 agent / vibe coding 工具支持的 skills 目录中。

例如 Codex 个人 skill 目录通常可以使用：

```bash
mkdir -p ~/.codex/skills
cp -R vibe-port-manager ~/.codex/skills/vibe-port-manager
```

如果你的工具不支持自动发现 Skill，也可以直接阅读 `SKILL.md`，并手动运行脚本。

### 方式二：只使用 CLI 脚本

无需安装额外依赖，系统有 Python 3 即可。

```bash
cd vibe-port-manager
python3 scripts/vibe_ports.py --help
```

## 快速开始

假设你的项目目录是 `/path/to/my-app`。

### 1. 先检查项目是否已有端口

```bash
python3 scripts/vibe_ports.py status --project-root /path/to/my-app
```

如果输出里的 `matched` 是 `true`，说明这个项目已有端口。此时新对话应该先询问用户：是否沿用旧端口。

### 2. 新项目分配端口

```bash
python3 scripts/vibe_ports.py assign --project-root /path/to/my-app --decision new
```

第一次分配通常会拿到：

```text
3100-3109
```

### 3. 已有项目沿用旧端口

```bash
python3 scripts/vibe_ports.py assign --project-root /path/to/my-app --decision reuse
```

### 4. 已有项目改用新端口

```bash
python3 scripts/vibe_ports.py assign --project-root /path/to/my-app --decision new
```

旧端口段会被标记为 `historical`，新端口段按顺序继续分配。

### 5. 只重新生成文档

```bash
python3 scripts/vibe_ports.py render --project-root /path/to/my-app
```

## 端口分配规则

默认从 `3100` 开始，每个项目占用 10 个连续端口：

| 偏移 | 用途 | 示例：base = 3100 |
|---:|---|---:|
| +0 | 前端开发服务 | 3100 |
| +1 | API / 后端服务 | 3101 |
| +2 | WebSocket / 实时服务 | 3102 |
| +3 | Storybook / 文档服务 | 3103 |
| +4 | 数据库 / Admin UI | 3104 |
| +5 | 预留 | 3105 |
| +6 | 预留 | 3106 |
| +7 | 预留 | 3107 |
| +8 | 预留 | 3108 |
| +9 | 预留 | 3109 |

第二个项目会获得 `3110-3119`，第三个项目会获得 `3120-3129`，以此类推。

## 生成的文件

运行 `assign` 或 `render` 后会生成：

```text
~/.vibe-coding/ports.json      # 脚本内部状态，机器可读
~/.vibe-coding/ports.md        # 全局端口台账，人类可读
<project>/docs/vibe-ports.md   # 当前项目端口快照
```

建议把 `~/.vibe-coding/ports.json` 当作状态源，不要只手动修改 Markdown。如果需要修复或迁移状态，修改 JSON 后运行 `render` 重新生成文档。

## Agent 使用规范

当 agent 在项目中准备启动或修改开发服务端口时，应遵守以下流程：

1. 先运行 `status --project-root <项目路径>`。
2. 如果 `matched=true`，必须询问用户是否沿用旧端口。
3. 如果用户选择沿用，运行 `assign --decision reuse`。
4. 如果用户选择不沿用，运行 `assign --decision new`。
5. 如果是新项目，直接运行 `assign --decision new`。
6. 使用 JSON 输出里的 `record.ports` 作为后续配置项目端口的唯一来源。
7. 不要凭经验使用框架默认端口，比如 `3000`、`5173`、`8080`。

## JSON 输出示例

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

常见 `action`：

- `assigned`：已分配新端口段。
- `reused`：已沿用旧端口段。
- `rendered`：已重新生成文档。
- `status`：只检查状态，没有写入文件。

## 环境变量

| 变量 | 说明 |
|---|---|
| `VIBE_PORT_HOME` | 覆盖默认全局台账目录，默认是 `~/.vibe-coding`。 |
| `VIBE_PORT_NOW` | 注入固定时间，主要用于测试或可复现输出。 |
| `VIBE_PORT_OCCUPIED_PORTS` | 用逗号模拟占用端口，主要用于测试，例如 `3100,3101`。 |

## 本地验证

```bash
python3 scripts/vibe_ports.py --help
PYTHONPYCACHEPREFIX=/tmp/vibe-port-manager-pycache python3 -m py_compile scripts/vibe_ports.py
```

也可以用临时目录测试一次完整分配：

```bash
mkdir -p /tmp/vibe-demo-project
VIBE_PORT_HOME=/tmp/vibe-port-registry \
  python3 scripts/vibe_ports.py assign --project-root /tmp/vibe-demo-project --decision new
```

## GitHub 开源建议

推荐仓库名：`vibe-port-manager`。

初始化并推送到 GitHub 的常用流程：

```bash
git init
git add README.md README_EN.md LICENSE SKILL.md agents scripts .gitignore
git commit -m "feat: open source vibe port manager"
git branch -M main
git remote add origin git@github.com:<your-name>/vibe-port-manager.git
git push -u origin main
```

如果你要发布给其他人使用，建议在 GitHub 仓库描述中写：

```text
A Chinese-friendly port registry skill and CLI for vibe coding projects.
```

## 许可证

本项目默认使用 [MIT License](./LICENSE)。你可以自由使用、修改、分发和二次开发。
