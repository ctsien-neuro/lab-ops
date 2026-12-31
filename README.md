<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/lab-ops-logo-horizontal-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/brand/lab-ops-logo-horizontal-light.svg">
    <img src="docs/brand/lab-ops-logo-horizontal-light.svg" alt="lab-ops — Five record books, one lab" width="420">
  </picture>
</p>

# lab-ops

**English** | [简体中文](README.zh-CN.md)

**GitHub:** <https://github.com/ctsien-neuro/lab-ops> · **Author:** Cheng Qian · ORCID: 0000-0001-7573-3717

Lab records in plain Markdown: **people · projects · ideas · equipment · group protocols**, fully bilingual (**English & Simplified Chinese**) with zero-dependency read-only scripts and an offline read-only plugin dashboard.

Built for PIs. Data stays on your own computer — no network, no database, no LLM calls. If something looks wrong, open the file in Notepad and fix it.

## What it does

| Module | What it records | What it checks |
| --- | --- | --- |
| People | Current members, alumni register | Recomputes years in program from the entry date; flags students who are due to graduate but not yet moved to the alumni register |
| Projects | One index + one folder per project (proposal / project file / protocols / records / archive) | Index ↔ folder consistency; stale project files |
| Ideas | Idea inbox; a thought is promoted to a project only when all four conditions are met | Pending ideas older than 90 days |
| Equipment | Master ledger + optional per-instrument files | Due dates in every "next…" column; reversed dates |
| Group Protocols | Lab-wide standard Protocols in `protocols/` (or `paths.group_standards`) — fixed template, naming, archive, and versioning via `scripts/lab_protocol.py` | Folder/file name match; seven metadata fields; version/date/change-log consistency (checked automatically by `lab_check.py`) |

`lab_check.py` audits all five record books in a single read-only pass. After a lab discussion settles on a shared workflow, just tell your agent *"Turn the discussion above into a Protocol and file it"* — it creates or revises the Protocol under `paths.group_standards` and archives prior versions automatically.

## In action — Codex desktop-style demo

> Codex-style mock screens, not official OpenAI screenshots. Names, projects and equipment are fictional.

| Lab health check | People & graduation |
| --- | --- |
| ![Lab health check](docs/showcase/codex/en/01-health-check.png) | ![People & graduation](docs/showcase/codex/en/02-people-and-graduation.png) |

| Project board | Idea inbox |
| --- | --- |
| ![Project board](docs/showcase/codex/en/03-project-board.png) | ![Idea inbox](docs/showcase/codex/en/04-idea-inbox.png) |

| Equipment due | Group Protocol |
| --- | --- |
| ![Equipment due](docs/showcase/codex/en/05-equipment-due.png) | ![Group Protocol](docs/showcase/codex/en/06-group-protocol.png) |

### Offline read-only Plugin Dashboard (Google Antigravity)

> Rendered directly from `mcp/dashboard.html` with 100% fictional data (`~/demo-lab`). Follows `lab.config.json["language"]` automatically (override inside **Scope / Settings**). Zero external network calls or CDNs.

| Overview & actionable hints | Group Protocol Series view |
| --- | --- |
| ![Dashboard overview and actionable hints](docs/showcase/dashboard/en/01-overview.png) | ![Group Protocol Series view](docs/showcase/dashboard/en/02-protocol-series.png) |

## What it does not do

- It does not make decisions for you. It keeps records; it doesn't manage people.
- No network, no LLM API calls, no data uploads.
- It never edits files on its own. Every write is explicitly requested by you (or your agent); archiving is preview-only by default.

## Install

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

Repository: <https://github.com/ctsien-neuro/lab-ops> (Releases ship 5 minimal-runtime allowlist zips — one standalone Skill zip plus four native plugin zips with the shared offline read-only graphical dashboard; `git clone` works too).

| Platform | Plugin package (with offline Dashboard) | Dashboard entrypoint & host compatibility | Standalone Skill / CLI fallback |
| --- | --- | --- | --- |
| **Google Antigravity** | `lab-ops-v2.1-google-plugin.zip` (`plugin.json` + SEP-1865 `ui://`) | Full native support: persistent left sidebar, side pane (`+`), and in-chat | `lab-ops-v2.1-skill.zip` → `~/.gemini/config/skills/lab-ops/` |
| **DeepSeek Harness (DSH)** | `lab-ops-v2.1-dsh-plugin.zip` or `dsh plugin --profile web add "github:ctsien-neuro/lab-ops#dsh-plugin"` | Full native support: persistent Cordis Web UI left sidebar | `lab-ops-v2.1-skill.zip` or `git clone -b skill` → `<DSH_HOME>/skills/lab-ops/` |
| **OpenAI Codex** | `lab-ops-v2.1-codex-plugin.zip` (`.codex-plugin/plugin.json` + `.mcp.json` using `"cwd": "."`) | Native plugin: MCP Apps (`ui://`) dashboard (CLI fallback: `--serve --open`) | `lab-ops-v2.1-skill.zip` → `~/.codex/skills/lab-ops/` |
| **Tencent WorkBuddy** | `lab-ops-v2.1-workbuddy-plugin.zip` (`.codebuddy-plugin/plugin.json` + `.mcp.json` using `${CODEBUDDY_PLUGIN_ROOT}`) | Basic plugin support (host-side limits): core features & dashboard work, but **no persistent/pinned sidebar panel** (in-chat only, or `--serve --open`); Windows enabling hits `settings.json` lock — see [INSTALL.md](INSTALL.md) | `lab-ops-v2.1-skill.zip` → extract locally to `~/.workbuddy/skills/lab-ops/` (avoid 2-level zip uploader) |

> **CLI-only hosts & `--serve` fallback**: on any terminal without an embedded UI panel, run `python mcp/lab_ops_mcp.py --serve --open` to launch the exact same offline read-only dashboard strictly on `127.0.0.1` (zero external network calls).
>
> **Install one copy per host app**: every plugin bundle already includes `skills/lab-ops/`, so install either the plugin OR the standalone Skill in the same host — not both. Existing v1.x `git clone` users can stay on flat `git pull` updates via `git fetch origin skill && git checkout -B skill origin/skill`.

Requires Python 3.8+ only; no third-party dependencies. You can also run the scripts without an agent.

## Get started

```bash
python skills/lab-ops/scripts/lab_init.py --root ~/lab --collab open --lang en
python skills/lab-ops/scripts/lab_check.py
```

(If you installed the standalone skill zip, run `python scripts/lab_init.py` and `python scripts/lab_check.py` from inside the skill folder.)

Read [QUICKSTART.md](QUICKSTART.md) first (one page for PIs). For installation, plugin packaging, bilingual defaults, and adopting an existing folder, see [INSTALL.md](INSTALL.md).

## Repository layout

```
plugin.json                 Google Antigravity plugin manifest (repo root stays Google-native)
mcp_config.json             local stdio MCP server entry for the read-only dashboard
mcp/                        zero-dependency Python MCP server (--snapshot-json / --serve) + dual-transport offline HTML dashboard
platforms/                  thin plugin adapters for OpenAI Codex, Tencent WorkBuddy, and DeepSeek Harness (Cordis)
assets/logo.svg             plugin icon
rules/AGENTS.md             plugin-level guardrails (active when plugin is enabled)
skills/lab-ops/             single-source standalone Agent Skill:
  SKILL.md                  agent-facing routing and general rules
  references/               detailed rules for all five modules (Chinese + en/)
  scripts/                  init / check / roster / equip / archive / guard / lab_protocol
  assets/templates/         empty templates, project skeleton, group-protocol & series (Chinese + en/)
QUICKSTART.md / .zh-CN.md   one-page hands-on guide for PIs (English & Chinese)
INSTALL.md / .zh-CN.md      install (4 plugins & skill) / adopt / upgrade / pre-release checks
CHANGELOG.md / .zh-CN.md    release history (English & Chinese)
tests/                      smoke.py (69 cases, covers all five modules, full EN/ZH bilingual parity, Protocol Series, dual-transport MCP dashboard, --serve loopback viewer, 3 platform adapters, and 5-zip packaging),
                            preflight.py (allowlist & privacy check across 6 targets), desensitize.py (privacy scan),
                            pack_dist.py (minimal allowlist packager for skill + 4 plugins & branch sync)
docs/brand/                 horizontal dark/light SVG logo & 512px PNG mark
docs/showcase/              Codex demo screens (zh/ and en/) and v2.0 offline dashboard screenshots (dashboard/zh/ and dashboard/en/, fictional data)
docs/                       social-preview-1280x640.png
```

## Customization

`lab.config.json` is the single entry point: program length and roles (Master's / PhD / direct PhD / postdoc), status vocabularies, file paths, write-permission mode. See "what may and may not be changed" in `references/conventions.md`.

## Feedback

Questions, suggestions, feature requests: chengtsien@gmail.com, or open a GitHub Issue on this repository.

## Citation

See `CITATION.cff` in this repository (GitHub's **Cite this repository** button reads it automatically).

## License

MIT. Use, modify, and redistribute freely; keep the copyright and license notice.

**Other languages:** [简体中文](README.zh-CN.md)
