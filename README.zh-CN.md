<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/lab-ops-logo-horizontal-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/brand/lab-ops-logo-horizontal-light.svg">
    <img src="docs/brand/lab-ops-logo-horizontal-light.svg" alt="lab-ops — 五本记录本，一间实验室" width="420">
  </picture>
</p>

# lab-ops

**语言：** [English](README.md) | 简体中文

**GitHub：** <https://github.com/ctsien-neuro/lab-ops> · **作者：** Cheng Qian · ORCID: 0000-0001-7573-3717

实验室记录骨架：**人 · 事 · 思 · 器 · 规**——五套纯 Markdown 记录，**全方位中英双语**（模板 / 脚本 / 文档 / 离线只读插件看板默认自动跟随实验室语言）。

给 PI 用。数据存在你自己的电脑上，不联网，不进数据库；出问题用记事本就能改。

## 它做什么

| 模块 | 记录什么 | 自动检查什么 |
| --- | --- | --- |
| 人员（人） | 在校名单、毕业生名录 | 年级按入学年月重算，毕业到期未转档会点名 |
| 课题（事） | 索引 + 每课题一个目录（立项书 / 档案 / 协议 / 记录 / 归档） | 索引与目录是否对得上、档案是否停更 |
| 灵感（思） | 收件箱，四条件齐了才升格成课题 | 积压超过 90 天的待判想法 |
| 设备（器） | 主台账 + 可选单机档案 | 所有「下次*」列的到期项、日期倒挂 |
| 组内标准 Protocol（规） | `protocols/`（或 `paths.group_standards`）下的全组通用 Protocol（固定模板成文、命名、归档、改版，`scripts/lab_protocol.py`） | 文件夹与文件同名、七字段、版本/日期/变更记录一致（由 `lab_check.py` 一并体检） |

`lab_check.py` 一次只读过完五套记录。组内讨论定下一套通用做法后，直接对 agent 说一句「把刚才讨论写成 protocol 并归档」，就会按固定模板成文存入组内标准目录；改版时旧版自动归档、版本号递增并追加变更记录。

## 使用效果（Codex 桌面 App 风格演示）

> 以下为 Codex 桌面 App 风格的模拟演示图，不是 OpenAI 官方截图；姓名、课题与设备均为虚构示例。

| 全库体检 | 人员与毕业 |
| --- | --- |
| ![全库体检](docs/showcase/codex/zh/01-health-check.png) | ![人员与毕业](docs/showcase/codex/zh/02-people-and-graduation.png) |

| 课题总览 | 灵感收件箱 |
| --- | --- |
| ![课题总览](docs/showcase/codex/zh/03-project-board.png) | ![灵感收件箱](docs/showcase/codex/zh/04-idea-inbox.png) |

| 设备到期 | 组内标准 Protocol |
| --- | --- |
| ![设备到期](docs/showcase/codex/zh/05-equipment-due.png) | ![组内标准 Protocol](docs/showcase/codex/zh/06-group-protocol.png) |

### 插件离线只读看板（Google Antigravity）

> 由真实 `mcp/dashboard.html` 离线渲染，演示数据全部虚构（`~/demo-lab`），默认跟随 `lab.config.json["language"]`（如需切换，打开右上角「目录 / 口径」抽屉），零外链、零联网。

| 总览与可执行引导 | 组内标准 Protocol 系列视图 |
| --- | --- |
| ![看板总览与可执行引导](docs/showcase/dashboard/zh/01-overview.png) | ![组内标准 Protocol 系列视图](docs/showcase/dashboard/zh/02-protocol-series.png) |

## 它不做什么

- 不替你做判断。它管记录，不管人。
- 不联网、不调模型、不上传任何数据。
- 不自动改文件。所有写操作都要你（或你的 agent）明确执行，归档这类操作默认只预览。

## 安装

> [!IMPORTANT]
> **给 AI 助手的安装指令（For AI Agents Installing This Repo）**
> 若用户只给了本仓库链接而未说明安装模式，动手前必须遵守以下 3 条规则：
> 1. **先问再装**：向用户确认 ① 装 **完整插件模式**（推荐，含离线只读图形看板）还是 **纯 Skill 模式**；② 装到 **全局** 还是 **当前工作区**。
> 2. **按宿主精准取包**，严禁盲目复制根目录清单或把 `main` 整仓克隆进 `skills/`：
>    - **Google Antigravity**：插件 → Release `lab-ops-v*-google-plugin.zip`（或仓库根目录）放到 `~/.gemini/config/plugins/lab-ops/`；Skill → `lab-ops-v*-skill.zip`（或 `skills/lab-ops/`）放到 `~/.gemini/config/skills/lab-ops/`。
>    - **OpenAI Codex**：插件 → Release `lab-ops-v*-codex-plugin.zip`（使用 `platforms/codex/.codex-plugin/plugin.json` + `.mcp.json`，**不要**误用仓库根的 Google `plugin.json`）；Skill → `lab-ops-v*-skill.zip` 放到 `~/.codex/skills/lab-ops/`。
>    - **腾讯 WorkBuddy / CodeBuddy**：插件 → Release `lab-ops-v*-workbuddy-plugin.zip`（使用 `platforms/workbuddy/.codebuddy-plugin/plugin.json` + `.mcp.json`，**不要**误用仓库根的 Google `plugin.json`；Windows 下请提前告知用户：运行中的 WorkBuddy 会锁定 `~/.workbuddy/settings.json`，启用插件需先完全退出 WorkBuddy，或在重启后到插件页手动打开开关）；Skill → `lab-ops-v*-skill.zip` 直接解压到 `~/.workbuddy/skills/lab-ops/`（勿用网页/客户端 zip 上传器，其限制最多 2 层子目录）。
>    - **DeepSeek Harness（DSH）**：插件 → `dsh plugin --profile web add "github:ctsien-neuro/lab-ops#dsh-plugin"`（或 `lab-ops-v*-dsh-plugin.zip`）；Skill → `git clone -b skill` 或 `lab-ops-v*-skill.zip` 放到 `<DSH_HOME>/skills/lab-ops/`（**不要**把 `main` 直接克隆进 `skills/`）。
> 3. **同一宿主软件内严禁同时安装插件与独立 Skill**，并优先使用 Release 最小运行包（不含 `tests/`、`docs/`）。

仓库：<https://github.com/ctsien-neuro/lab-ops>（Release 页提供 5 份最小运行集白名单包——1 份通用 Skill 包 + 4 份原生插件包，均内置同一份离线只读图形看板；也可以 `git clone`）。

| 平台 | 原生插件包（含离线只读图形看板） | 看板形态与宿主兼容性 | 独立 Skill 包 / 兜底方案 |
| --- | --- | --- | --- |
| **Google Antigravity** | `lab-ops-v2.1-google-plugin.zip`（`plugin.json` + SEP-1865 `ui://`） | 完整原生支持：常驻左侧导航栏、右侧边栏（`+`）与对话唤起 | `lab-ops-v2.1-skill.zip` → `~/.gemini/config/skills/lab-ops/` |
| **DeepSeek Harness（DSH）** | `lab-ops-v2.1-dsh-plugin.zip` 或 `dsh plugin --profile web add "github:ctsien-neuro/lab-ops#dsh-plugin"` | 完整原生支持：Cordis Web UI 常驻左侧导航栏 | `lab-ops-v2.1-skill.zip` 或 `git clone -b skill` → `<DSH_HOME>/skills/lab-ops/` |
| **OpenAI Codex** | `lab-ops-v2.1-codex-plugin.zip`（`.codex-plugin/plugin.json` + 使用 `"cwd": "."` 的 `.mcp.json`） | 原生插件支持：MCP Apps（`ui://`）看板（纯终端可用 `--serve --open`） | `lab-ops-v2.1-skill.zip` → `~/.codex/skills/lab-ops/` |
| **腾讯 WorkBuddy** | `lab-ops-v2.1-workbuddy-plugin.zip`（`.codebuddy-plugin/plugin.json` + 使用 `${CODEBUDDY_PLUGIN_ROOT}` 的 `.mcp.json`） | 基础插件支持（略受宿主限制）：核心五模块与看板功能完整，但**暂不支持常驻/固定侧边栏看板**（仅对话内唤起或 `--serve --open`）；Windows 启用遇 `settings.json` 锁，详见 [INSTALL.zh-CN.md](INSTALL.zh-CN.md) | `lab-ops-v2.1-skill.zip` → 本地解压到 `~/.workbuddy/skills/lab-ops/`（勿用 2 层 zip 上传器） |

> **纯命令行宿主与 `--serve` 兜底**：在无内嵌 UI 面板的终端中，可执行 `python mcp/lab_ops_mcp.py --serve --open`，仅绑定 `127.0.0.1` 打开同一份零外网离线只读看板。
>
> **同一宿主软件内二选一**：所有插件包均已内含完整 `skills/lab-ops/`，装了插件就不要再单独装一份 Skill 版 `lab-ops`，避免同名冲突与版本遮蔽。惯用 `git pull` 的 v1.x 老用户可直接切到扁平 `skill` 分支（`git fetch origin skill && git checkout -B skill origin/skill`）。

只要求 Python 3.8+，无第三方依赖。也可以完全不用 agent，直接跑脚本。

## 开始用

```bash
python skills/lab-ops/scripts/lab_init.py --root ~/lab --collab open --lang zh
python skills/lab-ops/scripts/lab_check.py
```

（若安装的是独立 Skill 压缩包，在技能目录内直接运行 `python scripts/lab_init.py` 与 `python scripts/lab_check.py`。）

先读 [QUICKSTART.zh-CN.md](QUICKSTART.zh-CN.md)（一页，给 PI 的日常操作），插件与技能安装、双语默认原则、接管已有目录见 [INSTALL.zh-CN.md](INSTALL.zh-CN.md)。

## 目录结构

```
plugin.json                 Google Antigravity 插件清单（根目录保持纯净 Google 原生结构）
mcp_config.json             本地只读看板的 stdio MCP 配置
mcp/                        零依赖 Python 只读 MCP Server（--snapshot-json / --serve）与双通道离线 HTML 看板
platforms/                  OpenAI Codex、腾讯 WorkBuddy、DeepSeek Harness（Cordis）三平台薄适配层
assets/logo.svg             插件图标
rules/AGENTS.md             插件级行为守则（仅启用插件时生效）
skills/lab-ops/             单一事实源（完整独立的标准 Agent Skill）：
  SKILL.md                  agent 读的：路由与通则
  references/               五个模块的细则（中文 + en/ 英文版）
  scripts/                  init / check / roster / equip / archive / guard / lab_protocol
  assets/templates/         空模板、课题目录骨架、组内标准与系列模板（中文 + en/ 英文版）
QUICKSTART.md / .zh-CN.md   人读的：一页上手（中英双语）
INSTALL.md / .zh-CN.md      安装（4 平台插件与 Skill） / 接管 / 升级 / 分发前检查
CHANGELOG.md / .zh-CN.md    变更记录（中英双语）
tests/                      smoke.py（69 条，覆盖五模块、中英双语全链路、协议系列、双通道看板、--serve 环回服务、三平台适配器与 5 包打包校验）、
                            preflight.py（6 目标白名单与防泄露体检）、desensitize.py（脱敏）、
                            pack_dist.py（最小运行集 5 包白名单打包与分支同步）
docs/brand/                 横版深/浅色 SVG 标识与 512px PNG 图标
docs/showcase/              Codex 演示图（zh/ 与 en/）及 v2.0 离线只读看板截图（dashboard/zh/ 与 dashboard/en/，虚构数据）
docs/                       social-preview-1280x640.png（英文社交预览图）
```

## 定制

`lab.config.json` 是唯一入口：学制年数与身份（硕士 / 博士 / 直博 / 博士后）、状态词表、文件路径、写权限模式，都在这里。**能改什么、什么别改**见 `references/conventions.md`。

## 反馈

问题、建议、想加的功能：chengtsien@gmail.com，或在本仓库开 GitHub Issue。

## 引用

见仓库里的 `CITATION.cff`（GitHub 仓库页右侧的 **Cite this repository** 会自动读取）。

## 许可

MIT。用、改、再分发都行，保留版权与许可声明即可。
