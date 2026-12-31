[English](CHANGELOG.md) | **简体中文**

# 变更记录

## v2.1（2026-12-31）

四平台插件全家桶与统一离线只读图形看板：**Google Antigravity**、**OpenAI Codex**、**腾讯 WorkBuddy / CodeBuddy** 与 **DeepSeek Harness（DSH）** 共享同一套纯 Python 引擎与单文件离线看板 `mcp/dashboard.html`。

**双通道离线看板底座**

- `mcp/lab_ops_mcp.py` 升级至 `2.1.0`，新增 `--snapshot-json`（供 Node 宿主直读 JSON 快照）与 `--serve`（严格仅绑定 `127.0.0.1` 的零外网只读 HTTP 看板，非 GET 一律 `405`），并补充兼容旧版 MCP Apps 的 `ui/resourceUri` 元数据
- `mcp/dashboard.html` 支持双通道（`IS_HTTP_MODE`）：既可在 MCP Apps（`ui://`）宿主中运行，也可经本地 HTTP（`/api/lab-ops/snapshot`）直接加载与刷新，保持 100% 离线零外链
- 仓库根目录继续保持纯净的 Google Antigravity 原生插件结构，避免影响市场审核

**新增三平台薄适配层（`platforms/`）**

- **OpenAI Codex**（`platforms/codex/`）：`.codex-plugin/plugin.json` + 使用 `"cwd": "."` 的 `.mcp.json`
- **腾讯 WorkBuddy / CodeBuddy**（`platforms/workbuddy/`）：`.codebuddy-plugin/plugin.json` + 使用 `${CODEBUDDY_PLUGIN_ROOT}` 的 `.mcp.json`
- **DeepSeek Harness**（`platforms/dsh/`）：零运行时依赖 ESM Cordis 插件（`package.json` 声明 `dsh.bundle.patch` 与 `dsh.client`、`cordis.patch.yml`、`lib/index.js`、`lib/client.js`），在 DSH Web UI 侧边栏直接挂载 **Lab Ops** 离线只读看板入口（`webServer` 按需注入，不阻塞非 Web profile）

**白名单打包与自动化校验**

- `tests/preflight.py` 扩展支持 6 种目标（`repo` / `plugin-dist` / `codex-plugin-dist` / `workbuddy-plugin-dist` / `dsh-plugin-dist` / `skill-dist`），新增三平台清单与 `.js`/`.yml` UTF-8/LF 检查
- `tests/pack_dist.py` 一次生成 5 份最小运行集白名单分发包（`google-plugin` / `codex-plugin` / `workbuddy-plugin` / `dsh-plugin` / `skill`），新增 `--sync-dsh-branch` 同步 `dsh-plugin` 分支
- `tests/smoke.py` 扩展至 69 条用例（新增 `--snapshot-json`、`--serve` 环回测试、双通道离线契约、三平台清单、Node mock-Cordis 路由实测与 5 包打包校验）

## v2.0（2026-12-31）

Plugin-First 双模架构升级、「人 · 事 · 思 · 器 · 规」五套记录底层彻底统一、**全方位中英双语化**、自定义品牌视觉与离线只读插件看板（Lab Ops Dashboard），并建立严格白名单防泄露分发体系。

**全方位中英双语（模板 · 脚本 · 文档 · 看板）**

- `lab_init.py` 新增 `--lang en|zh`（未传时按系统 Locale 自动识别，写入 `lab.config.json["language"]`；未写该字段的 v1.x 老库默认按 `zh` 兼容）
- 新增 11 份地道英文模板（`skills/lab-ops/assets/templates/en/`）与 9 份英文参考手册（`skills/lab-ops/references/en/`），`equipment-defaults.json` 补齐英文关键词与建议列/依据
- 全部 8 个核心脚本（`lab_common` / `lab_init` / `lab_check` / `roster` / `lab_equip` / `lab_archive` / `lab_guard` / `lab_protocol`）支持中英文骨架解析、校验、新建、改版与双语 CLI 输出（英文版支持 `02-protocol-*`、`00-series-*`、`archive/`、`Active`/`Archived`、`## Change Log`）
- 离线只读看板（`mcp/dashboard.html` + `mcp/lab_ops_mcp.py`）完整双语化：默认跟随 `lab.config.json["language"]`（主界面顶栏不常驻语言切换，避免单语用户受干扰；切换入口收进右上角「目录 / 口径」抽屉，首次未配置引导页提供 `EN / 中文` 切换）
- 顶层文档对称统一：`README.md` / `QUICKSTART.md` / `INSTALL.md` / `CHANGELOG.md`（英文）+ `*.zh-CN.md`（中文），`SKILL.md` frontmatter 增加双语触发词
- 补充中英双语虚构数据看板截图（`docs/showcase/dashboard/zh/` 与 `docs/showcase/dashboard/en/`）与常青无版本号社交预览图（`docs/social-preview-1280x640.png`），全面接入全新五本书脊品牌 Logo（`assets/logo.svg`、`docs/brand/`）

**五套记录彻底平权（第五模块「规」全链路打通）**

- `lab_common.py` 的 `DEFAULT_PATHS` 正式加入 `"group_standards": "protocols"`；接管未写该字段的 v1.x 旧配置时自动兼容已有的 `实验资源/组内标准/`
- `lab_init.py` 初始化新实验室时同步建出 `protocols/` 目录并写入 `lab.config.json`
- `lab_protocol.py` 复用 `lab_common` 统一配置查找优先级，新增 `--config` 参数，支持空目录 0 错误体检，修正 `维护位置` 相对根目录推导；新增 `migrate` 子命令（默认只预览，`--apply` 写入）将旧式列表变更记录转为四列表格；新增 `series new/list`、`group-protocol-series.md` 与多模式排序（说明表 > 元数据序号 > 编号前缀），自动检查系列未登记（`warn`）与幽灵引用（`ERROR`）
- `lab_check.py` 全库体检一次过完五套记录（汇总行与 `--json` 的 `counts.protocols` 同步纳入组内标准份数，元数据/变更记录错误计入阻塞项）
- `lab_guard.py` 在 `file` 协作模式下按路径区分「组内标准 Protocol」（PI 定稿确认，退出码 `1`）与课题内「`02-协议-*` / `02-protocol-*`」（学生起草、提醒 PI 审，退出码 `0`）

**Plugin-First 双模架构与离线只读看板（Lab Ops Dashboard）**

- 仓库根升级为标准插件结构（`plugin.json`、`assets/logo.svg`、`rules/AGENTS.md`、`mcp_config.json`、`mcp/`），单源 Skill 本体位于 `skills/lab-ops/`（兼容 Google Antigravity、DeepSeek Harness、Codex 及通用 Agent Skills 平台）
- 纯 Python 3.8+ 标准库实现的本地只读 MCP Server（零 `pip install`、零联网）与 100% 离线单文件自包含看板（SEP-1865 `ui://`）：支持右侧边栏（`aux_pane`）、全页（`global`）与非 UI 宿主结构化 Markdown 降级
- 明确看板两级开关与重启后找回入口：**Antigravity 桌面 App**（`左侧边栏 → Plugins → Installed → MCP Servers → lab-ops_dashboard`，或在插件页关/开 `lab-ops`）与 **Antigravity IDE**（`Additional Options (...) → MCP Servers → lab-ops_dashboard`）

**防泄露与三模式最小白名单分发**

- `tests/desensitize.py` 支持无参数独立通用隐私扫描与 `--against-dir` 外部目录基线反查
- `tests/preflight.py` 升级为 `repo` / `plugin-dist` / `skill-dist` 三模式严格白名单校验，新增 `plugin.json`、`mcp_config.json` 与看板零外链 CDN 硬校验
- 新增 `tests/pack_dist.py` 双目标白名单打包器，一次生成 `lab-ops-v2.0-skill.zip` 与 `lab-ops-v2.0-google-plugin.zip`，并支持 `--sync-skill-branch` 同步本地扁平 `skill` 分支
- 新增 `.gitattributes`（`* text=auto eol=lf`）统一跨平台换行符
- `tests/smoke.py` 扩展至 63 条用例

**v1.x → v2.0 升级说明**

- 实验室数据目录与 `lab.config.json` **零改动**；Zip 安装用户下载 `lab-ops-v2.0-skill.zip` 覆盖原技能目录即可；此前直接 `git clone` 到技能目录的用户可切到扁平 `skill` 分支继续 `git pull`，详见 [INSTALL.zh-CN.md](INSTALL.zh-CN.md)

## v1.3（2026-12-28）

展示素材与文档更新，无功能变更。

- 新增 Codex 桌面 App 风格的中英双语使用效果图：`docs/showcase/codex/zh/` 与 `docs/showcase/codex/en/`
- 新增 `docs/social-preview-1280x640.png`；更新版本号到 v1.3

## v1.2（2026-12-27）

仅英文 README 措辞修正，无功能变更。

## v1.1（2026-12-27）

统一把 group-protocol 表述为 lab-ops 的第五个记录模块（「人 · 事 · 思 · 器 · 规」），无功能变更（`tests/smoke.py` 38/38）。

## v1.0（2026-12-08）

首个公开发布版：五套纯 Markdown 记录、可配置学制/词表/协作模式、零依赖 Python 脚本与分发前体检工具。
