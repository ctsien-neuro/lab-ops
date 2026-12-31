**English** | [简体中文](INSTALL.zh-CN.md)

# Installation & Distribution

> [!IMPORTANT]
> **For AI Agents Installing This Repo**
> If a user gave you this repository URL without specifying a mode, follow these rules before installing:
> 1. **Ask the user first**: (a) **Full Plugin mode** (recommended, includes the offline read-only graphical Dashboard) vs. **Standalone Skill mode**, and (b) **Global** vs. **Current workspace** scope.
> 2. **Pick the exact host-matched artifact** — never copy the wrong root manifest or clone `main` blindly into a `skills/` folder:
>    - **Google Antigravity**: Plugin → Release `lab-ops-v*-google-plugin.zip` (or repo root) to `~/.gemini/config/plugins/lab-ops/`; Skill → `lab-ops-v*-skill.zip` (or `skills/lab-ops/`) to `~/.gemini/config/skills/lab-ops/`.
>    - **OpenAI Codex**: Plugin → Release `lab-ops-v*-codex-plugin.zip` (uses `platforms/codex/.codex-plugin/plugin.json` + `.mcp.json`, **not** the repo-root Google `plugin.json`); Skill → `lab-ops-v*-skill.zip` to `~/.codex/skills/lab-ops/`.
>    - **Tencent WorkBuddy / CodeBuddy**: Plugin → Release `lab-ops-v*-workbuddy-plugin.zip` (uses `platforms/workbuddy/.codebuddy-plugin/plugin.json` + `.mcp.json`, **not** the repo-root Google `plugin.json`; on Windows, warn the user that running WorkBuddy locks `~/.workbuddy/settings.json`, so enabling the plugin requires quitting WorkBuddy first or toggling it on in the Plugins UI after restart); Skill → `lab-ops-v*-skill.zip` extracted directly to `~/.workbuddy/skills/lab-ops/` (do not use the web/UI zip uploader, which rejects >2 nested folder levels).
>    - **DeepSeek Harness (DSH)**: Plugin → `dsh plugin --profile web add "github:ctsien-neuro/lab-ops#dsh-plugin"` (or `lab-ops-v*-dsh-plugin.zip`); Skill → `git clone -b skill` or `lab-ops-v*-skill.zip` to `<DSH_HOME>/skills/lab-ops/` (**do not** clone `main` directly into `skills/`).
> 3. **Never install both Plugin and Standalone Skill in the same host**, and prefer minimal Release zips (excluding `tests/` and `docs/`).

`lab-ops` ships empty templates with zero private data. One bilingual bundle includes both English and Chinese templates, bilingual CLI scripts, bilingual docs, and a bilingual offline dashboard — no separate language zips needed.

**Never include your own `lab.config.json` or lab data when redistributing.** Use `python tests/pack_dist.py --format all --out dist` to build minimal-runtime, allowlist-checked archives (excluding `tests/`, `docs/`, `.git/`, and local files):

- `lab-ops-v<ver>-google-plugin.zip`: Google Antigravity plugin bundle (`plugin.json`, `mcp_config.json`, `mcp/` offline read-only dashboard, `assets/logo.svg`, `rules/AGENTS.md`, `skills/lab-ops/`, and bilingual docs)
- `lab-ops-v<ver>-codex-plugin.zip`: OpenAI Codex plugin bundle (`.codex-plugin/plugin.json`, `.mcp.json`, `mcp/` offline read-only dashboard, `assets/logo.svg`, `skills/lab-ops/`, and bilingual docs)
- `lab-ops-v<ver>-workbuddy-plugin.zip`: Tencent WorkBuddy / CodeBuddy plugin bundle (`.codebuddy-plugin/plugin.json`, `.mcp.json`, `mcp/` offline read-only dashboard, `assets/logo.svg`, `skills/lab-ops/`, and bilingual docs)
- `lab-ops-v<ver>-dsh-plugin.zip`: DeepSeek Harness Cordis plugin bundle (`package.json`, `cordis.patch.yml`, `lib/index.js`, `lib/client.js`, `mcp/` offline read-only dashboard, `assets/logo.svg`, `skills/lab-ops/`, and bilingual docs)
- `lab-ops-v<ver>-skill.zip`: standalone Agent Skill bundle (flat root: `SKILL.md`, `references/`, `scripts/`, `assets/`, and bilingual docs) for DeepSeek Harness, Codex, WorkBuddy, and compatible hosts

**Offline browser fallback (`--serve`, CLI-only hosts)**: on any platform or terminal without an embedded UI panel, launch the exact same offline read-only dashboard strictly on `127.0.0.1` (zero external network calls, rejects writes with `405`):

```bash
python mcp/lab_ops_mcp.py --serve --open
```

## Default Language & Switching

- **New labs (`lab_init.py`)**: (1) explicit `--lang en|zh` wins; (2) agent sessions follow the user's conversation language; (3) plain CLI without `--lang` detects system locale (`zh*` → `zh`, otherwise `en`); (4) saved as `"language"` in `lab.config.json`. Legacy v1.x configs without `"language"` default to `zh`.
- **Dashboard & scripts**: the Dashboard automatically follows `lab.config.json["language"]`. No permanent language button sits in the main top bar so monolingual PIs see a clean single-language UI. To switch temporarily, open **Scope / Settings** in the top-right corner and change `Language` (`Follow lab` / `English` / `中文`). The unconfigured onboarding screen provides a top-right `EN / 中文` toggle.

## Google Antigravity (Plugin or Standalone Skill)

**Plugin mode (recommended)**: extract `lab-ops-v<ver>-google-plugin.zip` (or copy the repository root) to:

```
~/.gemini/config/plugins/lab-ops/     # global plugin (Windows: %USERPROFILE%\.gemini\config\plugins\lab-ops\)
.agents/plugins/lab-ops/              # workspace plugin
```

This enables `plugin.json`, the brand icon `assets/logo.svg`, `rules/AGENTS.md`, the zero-dependency offline read-only Dashboard (`mcp_config.json` + `mcp/`), and `skills/lab-ops/`. On macOS/Linux where only `python3` exists, change `"command": "python"` to `"python3"` in `mcp_config.json`.

**Dashboard switches & entrypoints** (does not auto-pop open on install):

- **Two-level switches**: toggle the whole plugin under **Plugins (or Customizations) → Installed → Plugins** (`lab-ops`). To toggle or restart the Dashboard server alone: in **Antigravity Desktop App**, go to **Left Sidebar → Plugins (or Customizations) → Installed → MCP Servers** (`lab-ops_dashboard`); in **Antigravity IDE**, go to **Additional Options (`...`) → MCP Servers** (`lab-ops_dashboard`).
- **Three entrypoints** once connected: (1) side pane **`+`** → **Lab Ops** (can send prompts straight to chat); (2) left sidebar **Lab Ops** (global full-page view; persists reliably across restarts when installed globally under `~/.gemini/config/plugins/lab-ops/`); (3) ask in chat: *"Open the Lab Ops dashboard"*.

**Standalone Skill mode**: copy `skills/lab-ops/` (or extract `lab-ops-v<ver>-skill.zip`) into `~/.gemini/config/skills/lab-ops/` or `.agents/skills/lab-ops/`.

> **Install one copy per host app**: the plugin already includes `skills/lab-ops/`. Never install both the plugin and the standalone Skill in the same host, or leave a workspace `.agents/plugins/lab-ops/` copy alongside a global install.

## DeepSeek Harness (DSH)

**Native plugin mode with offline Web UI sidebar Dashboard (recommended)**:

```bash
dsh plugin --profile web add "github:ctsien-neuro/lab-ops#dsh-plugin"
```

Or extract `lab-ops-v<ver>-dsh-plugin.zip` and install that folder with `dsh plugin --profile web add <path>`. This mounts a **Lab Ops** sidebar entry serving the shared offline `mcp/dashboard.html` via same-origin routes (`/api/lab-ops/dashboard.html` and `/api/lab-ops/snapshot`), backed by `python mcp/lab_ops_mcp.py --snapshot-json` (zero npm runtime dependencies; non-web profiles never block waiting for `webServer`). Set `LAB_OPS_PYTHON` if your Python binary is in a non-standard path.

**Standalone Skill mode**: extract `lab-ops-v<ver>-skill.zip` (or clone the flat `skill` branch, or copy `skills/lab-ops/`) into:

```
<DSH_HOME>/skills/lab-ops/
```

Start a new session and `lab-ops` appears in the skills list. Core `scripts/` stay pure Python 3.8+ stdlib with zero platform coupling (enforced by `preflight.py`).

## OpenAI Codex (Plugin or Standalone Skill)

- **Plugin mode with offline Dashboard (recommended)**: extract `lab-ops-v<ver>-codex-plugin.zip` (contains `.codex-plugin/plugin.json`, `.mcp.json` using `"cwd": "."`, `mcp/`, `assets/logo.svg`, and `skills/lab-ops/`). MCP Apps-capable Codex surfaces render `ui://lab-ops/dashboard.html` natively; terminal-only Codex CLI falls back to structured Markdown summaries (or run `python mcp/lab_ops_mcp.py --serve --open` locally).
- **Standalone Skill mode**: extract `lab-ops-v<ver>-skill.zip` (or copy `skills/lab-ops/`) to `~/.codex/skills/lab-ops/` or `.codex/skills/lab-ops/`.

## Tencent WorkBuddy / CodeBuddy (Plugin or Standalone Skill)

**Plugin mode with offline Dashboard (recommended, live-tested on Windows)**:

- **Install**: download `lab-ops-v<ver>-workbuddy-plugin.zip` from GitHub Releases (contains `.codebuddy-plugin/plugin.json`, `.mcp.json` using `${CODEBUDDY_PLUGIN_ROOT}`, `mcp/`, `assets/logo.svg`, and `skills/lab-ops/`), or hand this GitHub URL directly to WorkBuddy.
- **Windows `settings.json` lock when enabling**: while `WorkBuddy-app.exe` is running, WorkBuddy holds an exclusive Windows lock on `~/.workbuddy/settings.json` — this is normal host behavior, not a plugin error. If an agent-assisted install asks for a final enable step, fully quit WorkBuddy from the system tray and run its enable script, **or** simply restart WorkBuddy and toggle `lab-ops` **ON** in the Plugins UI (click **Trust** the first time the `lab-ops-dashboard` MCP server connects).
- **Host compatibility note (no persistent sidebar panel)**: Core five-module workflows and the offline graphical dashboard work in full, but due to WorkBuddy's own host mechanism, plugin integration is slightly more limited than on the other supported hosts — WorkBuddy does **not** currently support a persistent/pinned sidebar dashboard panel. The dashboard is invoked **inside chat sessions** (ask *"Open the Lab Ops dashboard"* in any chat). For a persistent full-window dashboard tab alongside WorkBuddy, run:
  ```bash
  python mcp/lab_ops_mcp.py --serve --open
  ```
  (loopback `127.0.0.1` only, strictly read-only, zero network calls). Surfaces without MCP Apps / Webview support fall back automatically to structured read-only Markdown.

**Standalone Skill mode**:

- Extract `lab-ops-v<ver>-skill.zip` directly to `~/.workbuddy/skills/lab-ops/` (workspace: `.workbuddy/skills/lab-ops/`).
- Do **not** use the WorkBuddy web/UI zip uploader, which enforces a 2-level folder depth limit and rejects the nested project skeleton templates.

## Other Agent Skills Platforms

`skills/lab-ops/SKILL.md` follows the open Agent Skills format (`name` + `description` + `license`). Copy `skills/lab-ops/` into your platform's skills directory. Distribution focuses on GitHub, DeepSeek Harness, and Google communities without proprietary configs for unrelated platforms.

Requires Python 3.8+ only; zero third-party dependencies.

## Initialize a New Lab

```bash
python scripts/lab_init.py --root ~/lab --lang en          # English skeleton
python scripts/lab_init.py --root ~/lab --lang zh          # Chinese skeleton
python scripts/lab_init.py --root ~/lab --dry-run          # preview only
```

Generated layout:

```
<root>/
├── lab.config.json
├── people/      TEAM.md (active)   ALUMNI.md (alumni)
├── projects/    INDEX.md (index)   _template/ (new project skeleton)
├── ideas/       IDEAS.md (idea inbox)
├── equipment/   EQUIPMENT.md (ledger)
└── protocols/   Group Protocols (managed via lab_protocol.py)
```

Existing files are never overwritten.

## Schedule Recurring Audits

Set up two recurring checks after initialization: **graduation review** (June) and **equipment calibration** (monthly on the 1st). Copy-ready prompts and cron patterns live in `references/en/schedules.md` (Chinese: `references/schedules.md`).

## Adopt an Existing Folder

Do not move or rename existing files. Create a `lab.config.json` pointing `paths` to them:

```json
{
  "version": 1,
  "language": "en",
  "root": "/path/to/lab",
  "academic": { "duration_years": 3, "phd_years": 4, "entry_month": 9, "graduation_month": 6 },
  "collaboration": { "mode": "open" },
  "paths": {
    "team": "people/TEAM.md",
    "alumni": "people/ALUMNI.md",
    "ideas": "ideas/IDEAS.md",
    "equipment": "equipment/EQUIPMENT.md",
    "projects_index": "projects/INDEX.md",
    "projects_root": "projects",
    "group_standards": "protocols"
  }
}
```

Collaboration modes:

| Mode | Rule |
| --- | --- |
| `open` | Anyone can edit; log changes (default) |
| `file` | Proposals & group Protocols are PI-only; project records student-editable; project protocols drafted by students, reviewed by PI |
| `field` | Per-section ownership notes (advisory) |
| `pi-only` | PI writes only; others read-only |

Config lookup order: `--config` → `$LAB_CONFIG` → **walk up from cwd** → `$DSH_HOME/lab.config.json` → `~/.dsh/lab.config.json`.

## Testing Changes

```bash
cd <writable-dir> && python <skill>/tests/smoke.py
```

## Upgrading

Upgrading never touches your data files.

1. Check [CHANGELOG.md](CHANGELOG.md) for any new columns or vocab changes.
2. Add missing columns to your Markdown headers (`—` for existing rows).
3. Run `lab_check.py --upgrade` and then `lab_check.py`.

### Upgrading from v1.x to v2.0 (Plugin-First Layout)

- **Lab data & `lab.config.json`**: **zero changes required** (legacy configs omitting `"language"` default to `zh`).
- **Release Zip Skill users (DSH / Codex / others)**: extract `lab-ops-v2.0-skill.zip` over your existing skill folder — same flat layout as v1.x.
- **v1.x `git clone` users who rely on `git pull`**:
  - Switch to the flat `skill` branch (fast-forwards cleanly from `v1.3`):
    ```bash
    cd ~/.dsh/skills/lab-ops
    git fetch origin skill
    git checkout -B skill origin/skill
    ```
  - Fresh flat-Skill clone:
    ```bash
    git clone -b skill https://github.com/ctsien-neuro/lab-ops.git ~/.dsh/skills/lab-ops
    ```
- **Google Antigravity plugin users**: after installing the plugin under `~/.gemini/config/plugins/lab-ops/`, delete any legacy standalone copy under `~/.gemini/config/skills/lab-ops/`.
