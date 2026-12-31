**English** | [简体中文](CHANGELOG.zh-CN.md)

# Changelog

## v2.1 (2026-12-31)

Cross-platform plugin adapters and unified offline graphical dashboard across **Google Antigravity**, **OpenAI Codex**, **Tencent WorkBuddy / CodeBuddy**, and **DeepSeek Harness (DSH)** — reusing the exact same pure-Python engine and single-file `mcp/dashboard.html`.

**Shared Dual-Transport Offline Dashboard**

- Added `--snapshot-json` and `--serve` (strictly bound to `127.0.0.1`, read-only `GET` only, `405` on writes, zero external calls) to `mcp/lab_ops_mcp.py` (`SERVER_VERSION = 2.1.0`)
- Added dual-transport mode (`IS_HTTP_MODE`) to `mcp/dashboard.html` so it renders seamlessly over both SEP-1865 MCP Apps (`ui://`) and local HTTP loopback (`/api/lab-ops/snapshot`), plus cross-host `ui/resourceUri` metadata
- Kept the repository root cleanly Google Antigravity-native with zero extra root manifests

**Three New Thin Plugin Adapters (`platforms/`)**

- **OpenAI Codex** (`platforms/codex/`): `.codex-plugin/plugin.json` + `.mcp.json` (using `"cwd": "."`)
- **Tencent WorkBuddy / CodeBuddy** (`platforms/workbuddy/`): `.codebuddy-plugin/plugin.json` + `.mcp.json` (using `${CODEBUDDY_PLUGIN_ROOT}`)
- **DeepSeek Harness** (`platforms/dsh/`): zero-dependency ESM Cordis plugin (`package.json` with `dsh.bundle.patch` + `dsh.client`, `cordis.patch.yml`, `lib/index.js`, `lib/client.js`) mounting a **Lab Ops** sidebar panel with same-origin read-only dashboard routes

**Packaging & Verification**

- Extended `tests/preflight.py` to validate all 6 targets (`repo`, `plugin-dist`, `codex-plugin-dist`, `workbuddy-plugin-dist`, `dsh-plugin-dist`, `skill-dist`), plugin manifests, offline HTML, and `.js`/`.yml` UTF-8/LF rules
- Extended `tests/pack_dist.py` to build all 5 minimal allowlist zips (`google-plugin`, `codex-plugin`, `workbuddy-plugin`, `dsh-plugin`, `skill`) plus `--sync-dsh-branch`
- Expanded `tests/smoke.py` to 69 cases (including live `--serve`, `--snapshot-json`, dual-transport contract, adapter manifests, Node mock-Cordis route test, and 5-zip `pack_dist` check)

## v2.0 (2026-12-31)

Plugin-First dual-mode architecture, unified five-pillar core (`people · projects · ideas · equipment · group protocols`), **full English/Chinese bilingual support**, custom brand identity, offline read-only Plugin Dashboard, and strict allowlist/privacy release gates.

**Full Bilingual Support (Templates · Scripts · Docs · Dashboard)**

- Added `--lang en|zh` to `lab_init.py` (auto-detects system locale when omitted, persists `"language"` in `lab.config.json`; legacy v1.x configs omitting it default cleanly to `zh`)
- Added 11 idiomatic English templates (`skills/lab-ops/assets/templates/en/`) and 9 English reference guides (`skills/lab-ops/references/en/`), plus English keywords and column/basis metadata in `equipment-defaults.json`
- Upgraded all 8 core scripts (`lab_common`, `lab_init`, `lab_check`, `roster`, `lab_equip`, `lab_archive`, `lab_guard`, `lab_protocol`) to parse, validate, scaffold, revise, and report in both English and Chinese (`02-protocol-*`, `00-series-*`, `archive/`, `Active`/`Archived`, `## Change Log`)
- Localized the offline read-only Dashboard (`mcp/dashboard.html` + `mcp/lab_ops_mcp.py`): follows `lab.config.json["language"]` with no permanent top-bar toggle cluttering monolingual views; language override lives inside **Scope / Settings** (with an `EN / 中文` switcher on the unconfigured onboarding screen)
- Aligned symmetric top-level docs (`README.md`, `QUICKSTART.md`, `INSTALL.md`, `CHANGELOG.md` + `*.zh-CN.md`) and bilingual triggers in `SKILL.md`
- Added dual-language Dashboard screenshots (`docs/showcase/dashboard/en/` and `zh/`), evergreen `docs/social-preview-1280x640.png`, and custom five-book-spine brand logo (`assets/logo.svg`, `docs/brand/`)

**Five-Pillar Parity (Group Protocols Integrated End to End)**

- Added `"group_standards": "protocols"` to `DEFAULT_PATHS` (auto-detects legacy `实验资源/组内标准/` for v1.x configs)
- `lab_init.py` creates `protocols/` during initialization
- `lab_protocol.py` reuses unified config discovery, adds `--config`, `migrate` (preview-by-default table converter), `series new/list`, multi-mode ordering (series table > metadata Order > prefix), unlisted warnings, and ghost-reference errors
- `lab_check.py` audits all five record books in one pass (`counts.protocols` included in `--json`)
- `lab_guard.py` requires PI confirmation (exit `1`) for group Protocols in `file` mode while allowing student drafts of project-level `02-protocol-*` (exit `0`)

**Plugin-First Architecture & Offline Read-Only Dashboard**

- Repository root upgraded to standard plugin layout (`plugin.json`, `assets/logo.svg`, `rules/AGENTS.md`, `mcp_config.json`, `mcp/`) with single-source skill under `skills/lab-ops/`
- Zero-dependency Python 3.8+ stdio MCP server and 100% offline single-file HTML dashboard (SEP-1865 `ui://`) supporting `aux_pane`, `global`, and non-UI Markdown fallback
- Documented two-level switches and restart recovery for both **Antigravity Desktop App** (`Left Sidebar → Plugins → Installed → MCP Servers → lab-ops_dashboard`) and **Antigravity IDE** (`Additional Options (...) → MCP Servers → lab-ops_dashboard`)

**Privacy & Minimal-Allowlist Packaging**

- `tests/desensitize.py` runs standalone generic privacy scans plus `--against-dir` baseline checks
- `tests/preflight.py` enforces strict allowlists across `repo`, `plugin-dist`, and `skill-dist`, plus `plugin.json`, `mcp_config.json`, and zero-URL HTML checks
- `tests/pack_dist.py` builds `lab-ops-v2.0-skill.zip` and `lab-ops-v2.0-google-plugin.zip`, plus `--sync-skill-branch` for flat `skill` branch updates
- Added `.gitattributes` (`* text=auto eol=lf`) for cross-platform LF line endings
- Expanded `tests/smoke.py` to 63 cases

**v1.x → v2.0 Upgrade Notes**

- Lab data and `lab.config.json` require **zero changes**; Zip users extract `lab-ops-v2.0-skill.zip` over their existing skill folder; `git clone` users can switch to the flat `skill` branch — see [INSTALL.md](INSTALL.md).

## v1.3 (2026-12-28)

Showcase and documentation update; no functional changes. Added Codex-style demo screens (`docs/showcase/codex/zh/` and `en/`) and social preview.

## v1.2 (2026-12-27)

English README wording cleanup; no functional changes.

## v1.1 (2026-12-27)

Unified group Protocols as the fifth record book (`people · projects · ideas · equipment · group protocols`); no functional changes (`tests/smoke.py` 38/38).

## v1.0 (2026-12-08)

Initial public release: five plain-Markdown record books, configurable roles/vocab/collaboration modes, zero-dependency Python scripts, and release preflight tools.
