[English](INSTALL.md) | **简体中文**

# 安装与分发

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

这套记录不含任何个人数据，模板是空的：通过白名单打包或复制技能/插件目录即可分发给别的实验室。同一套分发包同时内置中英文模板、脚本双语输出、双语文档与双语离线看板，无需维护两份压缩包。

**分发前确认包里没有你自己的 `lab.config.json` 和数据文件。**它含本机绝对路径；数据文件含学生姓名与课题。使用 `python tests/pack_dist.py --format all --out dist` 会按最小运行集白名单分别生成五份干净的分发包（均不含 `tests/`、`docs/`、`.git/` 与本地开发文件）：

- `lab-ops-v<版本>-google-plugin.zip`：Google Antigravity 插件包（含 `plugin.json`、`mcp_config.json`、`mcp/` 离线只读双语看板、`assets/logo.svg`、`rules/AGENTS.md`、`skills/lab-ops/` 与双语基础文档）
- `lab-ops-v<版本>-codex-plugin.zip`：OpenAI Codex 插件包（含 `.codex-plugin/plugin.json`、`.mcp.json`、`mcp/` 离线只读双语看板、`assets/logo.svg`、`skills/lab-ops/` 与双语基础文档）
- `lab-ops-v<版本>-workbuddy-plugin.zip`：腾讯 WorkBuddy / CodeBuddy 插件包（含 `.codebuddy-plugin/plugin.json`、`.mcp.json`、`mcp/` 离线只读双语看板、`assets/logo.svg`、`skills/lab-ops/` 与双语基础文档）
- `lab-ops-v<版本>-dsh-plugin.zip`：DeepSeek Harness Cordis 插件包（含 `package.json`、`cordis.patch.yml`、`lib/index.js`、`lib/client.js`、`mcp/` 离线只读双语看板、`assets/logo.svg`、`skills/lab-ops/` 与双语基础文档）
- `lab-ops-v<版本>-skill.zip`：DeepSeek Harness、Codex、WorkBuddy 及通用 Agent Skills 独立技能包（扁平根：`SKILL.md`、`references/`、`scripts/`、`assets/` 与双语基础文档）

**纯终端离线浏览器看板兜底（`--serve`）**：在没有内嵌 UI 面板的命令行宿主里，可在本地仅绑定 `127.0.0.1` 打开同一份离线只读看板（零外网请求，写方法一律 `405`）：

```bash
python mcp/lab_ops_mcp.py --serve --open
```

## 默认语言与切换原则

- **新建实验室（`lab_init.py`）**：① 显式 `--lang en|zh` 优先；② 通过对话初始化时跟随用户对话语言；③ 纯命令行未传 `--lang` 时按系统 Locale 自动识别（中文系统默认 `zh`，其他环境默认 `en`）；④ 写入 `lab.config.json` 的 `"language"` 字段锁定。未写该字段的 v1.x 老库默认按 `zh` 兼容。
- **脚本与看板运行**：看板语言默认跟随 `lab.config.json["language"]`；主界面顶栏不常驻语言切换按钮（避免单语用户被无关语言干扰），如需临时换语言，点右上角「**目录 / 口径**」折叠抽屉里的 `语言` 下拉框即可。未找到配置的首次引导页右上角提供 `EN / 中文` 切换按钮。

## 装到 Google Antigravity（插件或独立 Skill）

**插件模式（推荐）**：把本仓库根目录（或解压 `lab-ops-v<版本>-google-plugin.zip`）放到全局或工作区插件目录：

```
~/.gemini/config/plugins/lab-ops/     # 全局插件（Windows：%USERPROFILE%\.gemini\config\plugins\lab-ops\）
.agents/plugins/lab-ops/              # 工作区插件
```

插件自带 `plugin.json`、图标 `assets/logo.svg`、插件级守则 `rules/AGENTS.md`、零依赖本地只读看板（`mcp_config.json` + `mcp/`）以及内嵌的 `skills/lab-ops/`，可在插件面板一键启停，并从右侧边栏（`+`）或左侧导航栏直接打开 **Lab Ops** 看板浏览五套记录（只读，不直接写盘；macOS/Linux 若系统仅有 `python3` 命令，可将 `mcp_config.json` 中的 `"command": "python"` 改为 `"python3"`）。

**看板入口与两级开关**（安装后不会默认自动弹窗）：

- **两级开关**：插件总开关在 **Plugins（旧版 Customizations）→ Installed → Plugins** 中的 `lab-ops`。单独开关或重启看板服务：在 **Antigravity 桌面 App** 中打开 **左侧边栏 → Plugins（或 Customizations）→ Installed → MCP Servers** 中的 `lab-ops_dashboard`（也可在插件页把 `lab-ops` 关掉再打开）；在 **Antigravity IDE** 中打开聊天窗口右上角 **Additional Options（`...`）→ MCP Servers** 中的 `lab-ops_dashboard`（关闭看板不影响技能与 Python 脚本使用）。
- **三个固定入口**（`lab-ops_dashboard` 连接后显示）：① 右侧边栏顶部的 **`+`** → **Lab Ops**（可一键发消息回当前对话）；② 左侧导航栏 **Lab Ops**（全页视图；全局安装到 `~/.gemini/config/plugins/lab-ops/` 后重启才会稳定常驻）；③ 直接在对话里说「打开 Lab Ops 看板」。

**单技能模式**：如果只想按单技能使用，把 `skills/lab-ops/`（或解压 `lab-ops-v<版本>-skill.zip`）放到 `~/.gemini/config/skills/lab-ops/` 或工作区 `.agents/skills/lab-ops/`。

> **同一宿主内二选一**：插件包已完整包含 `skills/lab-ops/`，不要在同一宿主里同时装插件和独立 Skill，也不要同时保留工作区 `.agents/plugins/lab-ops/` 与全局插件副本。

## 装到 DeepSeek Harness（DSH）

**原生 Cordis 插件模式（含侧边栏离线只读看板，推荐）**：

```bash
dsh plugin --profile web add "github:ctsien-neuro/lab-ops#dsh-plugin"
```

也可以下载解压 `lab-ops-v<版本>-dsh-plugin.zip`，再执行 `dsh plugin --profile web add <解压路径>`。启用后左侧导航栏会出现 **Lab Ops** 入口，通过同源只读路由（`/api/lab-ops/dashboard.html` 与 `/api/lab-ops/snapshot`）加载同一份离线 `mcp/dashboard.html`，后端调用 `python mcp/lab_ops_mcp.py --snapshot-json`（零 npm 运行时依赖，非 Web profile 不会因缺少 `webServer` 而阻塞）。若 Python 路径不在默认 PATH 中，可通过 `LAB_OPS_PYTHON` 指定。

**独立 Skill 模式**：解压 `lab-ops-v<版本>-skill.zip`（或克隆扁平 `skill` 分支，或复制本仓库里的 `skills/lab-ops/`）到 DSH 技能目录：

```
<DSH_HOME>/skills/lab-ops/
```

`DSH_HOME` 通常是 `~/.dsh`；桌面版可能改到别处，以进程环境变量里的实际值为准。放好后新开会话，技能列表里会出现 `lab-ops`。核心 `skills/lab-ops/scripts/` 始终保持纯 Python 3.8+ 零第三方依赖、零平台 API 耦合（由 `preflight.py` 强制校验）。

## 装到 OpenAI Codex（插件或独立 Skill）

- **插件模式（含离线看板，推荐）**：解压 `lab-ops-v<版本>-codex-plugin.zip`（含 `.codex-plugin/plugin.json`、使用 `"cwd": "."` 的 `.mcp.json`、`mcp/`、`assets/logo.svg` 与 `skills/lab-ops/`）。支持 MCP Apps（`ui://`）的 Codex 界面可直接渲染离线看板；纯终端 CLI 自动降级为结构化 Markdown 摘要，也可用 `python mcp/lab_ops_mcp.py --serve --open` 在本机浏览器打开。
- **独立 Skill 模式**：解压 `lab-ops-v<版本>-skill.zip`（或复制 `skills/lab-ops/`）到用户级 `~/.codex/skills/lab-ops/` 或项目级 `.codex/skills/lab-ops/`。

## 装到腾讯 WorkBuddy / CodeBuddy（插件或独立 Skill）

**插件模式（含离线图形看板，推荐，已在 Windows 实测通过）**：

- **安装方式**：从 GitHub Releases 下载 `lab-ops-v<版本>-workbuddy-plugin.zip`（含 `.codebuddy-plugin/plugin.json`、使用 `${CODEBUDDY_PLUGIN_ROOT}` 的 `.mcp.json`、`mcp/`、`assets/logo.svg` 与 `skills/lab-ops/`），或直接把本仓库 GitHub 链接发给 WorkBuddy 协助安装。
- **Windows 下启用时的 `settings.json` 占用提示**：`WorkBuddy-app.exe` 运行期间会对 `~/.workbuddy/settings.json` 持独占文件锁——这是宿主软件的正常保护机制，并非插件报错。若助手安装完成后提示需要收尾启用，只需从系统托盘完全退出 WorkBuddy 再执行启用脚本，**或**直接重启 WorkBuddy 后在插件页手动打开 `lab-ops` 开关（首次连接 `lab-ops-dashboard` MCP 服务时点「信任 / 允许」即可）。
- **宿主兼容性说明（暂不支持常驻固定栏看板）**：核心五模块与离线图形看板功能本身均完整可用，但受 WorkBuddy 自身宿主机制限制，其插件展示兼容性略弱于其他几家——**暂不支持在左侧/固定栏常驻展示看板**，只能在**对话会话内唤起**（在任意对话中发送「打开 Lab Ops 看板」即可内嵌渲染）。如需常驻独立全屏看板窗口与 WorkBuddy 并排使用，可在终端执行：
  ```bash
  python mcp/lab_ops_mcp.py --serve --open
  ```
  （仅绑定 `127.0.0.1`、纯只读、零外网请求）。不支持 MCP Apps / Webview 沙箱的界面会自动降级为结构化只读 Markdown 摘要。

**独立 Skill 模式**：

- 直接将 `lab-ops-v<版本>-skill.zip` 解压到 `~/.workbuddy/skills/lab-ops/`（项目级 `.workbuddy/skills/lab-ops/`）。
- **请勿**使用 WorkBuddy 网页或客户端的 zip 上传器——其限制压缩包内最多 2 层文件夹，会拦截嵌套的课题骨架模板。

## 装到其他支持 Agent Skills 的平台

`skills/lab-ops/SKILL.md` 的 frontmatter（`name` + `description` + `license`）遵循通用 Agent Skills 约定：把 `skills/lab-ops/`（或解压 `lab-ops-v<版本>-skill.zip`）放到目标平台的 `skills/lab-ops/` 目录即可。社区分发聚焦 GitHub、DeepSeek Harness 与 Google 社区，不附带其他平台的专有社区插件配置。

`scripts/` 只需要 Python 3.8+，无第三方依赖，可以脱离 agent 直接跑。

## 首次初始化

```bash
python scripts/lab_init.py --root <实验室根目录> --lang zh          # 中文骨架
python scripts/lab_init.py --root <实验室根目录> --lang en          # 英文骨架
python scripts/lab_init.py --root <实验室根目录> --dry-run          # 先看要建什么
```

生成的布局（五套记录齐全）：

```
<根目录>/
├── lab.config.json
├── people/      TEAM.md（在校）  ALUMNI.md（毕业生）
├── projects/    INDEX.md（课题索引）  _template/（新课题模板）
├── ideas/       IDEAS.md（灵感收件箱）
├── equipment/   EQUIPMENT.md（仪器台账）
└── protocols/   组内标准 Protocol 目录（通过 lab_protocol.py new 按固定模板生成）
```

已存在的文件一律跳过，可以反复跑。

## 挂周期任务

初始化之后，建议立刻挂两条：**毕业转档**（每年 6 月）与**设备校准**（每月 1 日）。prompt 全文、rrule 和 cron 兜底都在 `references/schedules.md`（英文版 `references/en/schedules.md`）。

## 接管已有目录

不要搬家、不要改名。手写一份 `lab.config.json`，把 `paths` 指到现有文件即可：

```json
{
  "version": 1,
  "language": "zh",
  "root": "D:\\lab",
  "academic": { "duration_years": 3, "phd_years": 4, "entry_month": 9, "graduation_month": 6 },
  "collaboration": { "mode": "open" },
  "paths": {
    "team": "D:\\lab\\人员\\名单.md",
    "alumni": "D:\\lab\\人员\\毕业生.md",
    "ideas": "D:\\lab\\灵感.md",
    "equipment": "D:\\lab\\仪器.md",
    "projects_index": "D:\\lab\\projects\\INDEX.md",
    "projects_root": "D:\\lab\\projects",
    "group_standards": "D:\\lab\\实验资源\\组内标准"
  }
}
```

协作模式初始化时选，之后改这一行即可：

| 值 | 规矩 |
| --- | --- |
| `open` | 谁都能改，改完留痕（默认） |
| `file` | 立项书与组内标准 PI 独占，档案学生维护，课题协议学生写 PI 审 |
| `field` | 每节标注谁可改，靠标注执行 |
| `pi-only` | 只有 PI 写，其他人只读 |

配置查找顺序：`--config` → `$LAB_CONFIG` → **从当前目录向上查找** → `$DSH_HOME/lab.config.json` → `~/.dsh/lab.config.json`。

## 改过脚本之后

```bash
cd <任意可写目录> && python <skill>/tests/smoke.py
```

## 升级到新版本时

技能升级不会动你的数据文件，但模板可能加了列。做法：

1. 看 [CHANGELOG.zh-CN.md](CHANGELOG.zh-CN.md) 里这一版「加了什么列 / 改了什么词」
2. 新列在你自己的文件里手工加上（旧数据留 `—`）
3. 跑 `lab_check.py --upgrade` 核对缺列，再跑 `lab_check.py` 确认没有新的不一致

### 从 v1.x 升级到 v2.0（Plugin-First 目录迁移说明）

- **实验室数据目录与 `lab.config.json`**：**零改动**，直接沿用（未写 `"language"` 字段的旧库默认按 `zh` 兼容）。
- **使用 Release Zip 安装的 Skill 用户（DSH / Codex / 其他平台）**：下载新版 `lab-ops-v<版本>-skill.zip`（与 v1.x 完全相同的扁平结构）覆盖原技能目录即可；已有脚本路径与定时任务全部无需修改。
- **以前直接 `git clone` 到 `~/.dsh/skills/lab-ops/` 并习惯 `git pull` 的老用户**：
  - `main` 分支的 `SKILL.md` 与 `scripts/` 已移至 `skills/lab-ops/` 下；
  - 可直接切换到仓库同步维护的扁平 `skill` 分支继续 `git pull`（由 `v1.3` 平滑快进）：
    ```bash
    cd ~/.dsh/skills/lab-ops
    git fetch origin skill
    git checkout -B skill origin/skill
    ```
  - 新克隆扁平 Skill 版时直接指定分支即可：
    ```bash
    git clone -b skill https://github.com/ctsien-neuro/lab-ops.git ~/.dsh/skills/lab-ops
    ```
- **同一个宿主软件内只装一份（二选一）**：在 Google Antigravity 中安装插件后请删掉原先手动放进 `~/.gemini/config/skills/lab-ops/` 的旧副本，避免同名 Skill 遮蔽新版。
