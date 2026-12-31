# 安装与分发

这套记录不含任何个人数据，模板是空的：通过白名单打包或复制技能/插件目录即可分发给别的实验室。

**分发前确认包里没有你自己的 `lab.config.json` 和数据文件。**它含本机绝对路径；数据文件含学生姓名与课题。使用 `python tests/pack_dist.py --format all --out dist` 会按最小运行集白名单分别生成两份干净的分发包（均不含 `tests/`、`docs/`、`.git/` 与本地开发文件）：

- `lab-ops-v<版本>-google-plugin.zip`：Google Antigravity 插件包（含 `plugin.json`、`mcp_config.json`、`mcp/` 离线只读看板、`assets/logo.svg`、`rules/AGENTS.md`、`skills/lab-ops/` 与基础文档）
- `lab-ops-v<版本>-skill.zip`：DeepSeek Harness 及通用 Agent Skills 独立技能包（扁平根：`SKILL.md`、`references/`、`scripts/`、`assets/` 与基础文档）

读者假定会跑命令行、能看懂 JSON 配置——这是给同行 PI 用的工具，不是给学生用的界面。学生能不能直接改文件，由 `collaboration.mode` 决定（见下）。

## 装到 Google Antigravity（插件或独立 Skill）

**插件模式（推荐）**：把本仓库根目录（或解压 `lab-ops-v<版本>-google-plugin.zip`）放到全局或工作区插件目录：

```
~/.gemini/config/plugins/lab-ops/     # 全局插件（Windows：%USERPROFILE%\.gemini\config\plugins\lab-ops\）
.agents/plugins/lab-ops/              # 工作区插件
```

插件自带 `plugin.json`、图标 `assets/logo.svg`、插件级守则 `rules/AGENTS.md`、零依赖本地只读看板（`mcp_config.json` + `mcp/`）以及内嵌的 `skills/lab-ops/`，可在插件面板一键启停，并从右侧边栏（`+`）或左侧导航栏直接打开 **Lab Ops** 看板浏览五套记录（只读，不直接写盘；macOS/Linux 若系统仅有 `python3` 命令，可将 `mcp_config.json` 中的 `"command": "python"` 改为 `"python3"`）。

**看板入口与两级开关**（安装后不会默认自动弹窗）：

- **两级开关**：插件总开关在 **Customizations / Plugins** 中的 `lab-ops`；看板单独开关与重启在右上角 **Additional Options（`...`）→ MCP Servers** 中的 `lab-ops_dashboard`（关闭看板不影响技能与 Python 脚本使用）。
- **三个固定入口**（`lab-ops_dashboard` 连接后显示）：① 右侧边栏顶部的 **`+`** → **Lab Ops**（可一键发消息回当前对话）；② 左侧导航栏 **Lab Ops**（全页视图；全局安装到 `~/.gemini/config/plugins/lab-ops/` 后才会跨工作区常驻）；③ 直接在对话里说「打开 Lab Ops 看板」。若重启后入口消失，先到 `... → MCP Servers` 确认 `lab-ops_dashboard` 已开启并点一次 Refresh / Restart。

**单技能模式**：如果只想按单技能使用，把 `skills/lab-ops/`（或解压 `lab-ops-v<版本>-skill.zip`）放到 `~/.gemini/config/skills/lab-ops/` 或工作区 `.agents/skills/lab-ops/`。

## 装到 DeepSeek Harness（DSH）

当前 DSH 侧以**零依赖标准 Skill** 为主。解压 `lab-ops-v<版本>-skill.zip`（或复制本仓库里的 `skills/lab-ops/`）到 DSH 技能目录：

```
<DSH_HOME>/skills/lab-ops/
```

`DSH_HOME` 通常是 `~/.dsh`；桌面版可能改到别处，以进程环境变量里的实际值为准。放好后新开会话，技能列表里会出现 `lab-ops`。

> **关于未来 DSH 原生插件（`dsh.bundle`）的预留边界**：核心 `skills/lab-ops/scripts/` 永远保持纯 Python 3.8+ 零第三方依赖、零平台 API 耦合（`preflight.py` 会强制禁止 `import dsh` / `cordis` 等调用）。未来若需上架 DSH 插件市场（`dsh plugin add` / `dsh.bundle`），将在独立适配器目录（如 `adapters/dsh/`）用薄封装复用同一套 Skill 与脚本，不污染核心代码或 Google 插件包。

## 装到 Codex（Skill 或插件）

Codex 用户可直接从 GitHub Release（或本仓库）下载使用：

- **独立 Skill 模式（推荐）**：解压 `lab-ops-v<版本>-skill.zip`（或复制 `skills/lab-ops/`）到用户级 `~/.codex/skills/lab-ops/` 或项目级 `.codex/skills/lab-ops/`。
- **插件模式**：直接使用包含 `plugin.json` 与 `skills/lab-ops/` 的仓库根目录（或解压 `lab-ops-v<版本>-google-plugin.zip`）。

## 装到其他支持 Agent Skills 的平台

`skills/lab-ops/SKILL.md` 的 frontmatter（`name` + `description` + `license`）遵循通用 Agent Skills 约定：把 `skills/lab-ops/`（或解压 `lab-ops-v<版本>-skill.zip`）放到目标平台的 `skills/lab-ops/` 目录即可。社区分发聚焦 GitHub、DeepSeek Harness 与 Google 社区，不附带其他平台的专有社区插件配置。

`scripts/` 只需要 Python 3.8+，无第三方依赖，可以脱离 agent 直接跑。脚本不用任何平台 API（没有 DSH、Cordis、Windows 专有调用），路径全走 `pathlib`，文件读写都显式 `utf-8`；实测换安装位置、把技能目录改名、从无关目录用相对路径调用都能跑。

## 首次初始化

```bash
python scripts/lab_init.py --root <实验室根目录>          # 建骨架
python scripts/lab_init.py --root <实验室根目录> --dry-run # 先看要建什么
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

## 第 4 步：挂周期任务

初始化之后，建议立刻挂两条：**毕业转档**（每年 6 月）与**设备校准**（每月 1 日）。prompt 全文、rrule 和 cron 兜底都在 `references/schedules.md`，直接复制。

两条任务的共同点：漏掉时文件看起来完全正常，只有跨过时点才会发现。所以它们的第一步都是跑校验脚本，最后一步都是问人确认——不要改成「自动整理」。

## 接管已有目录

不要搬家、不要改名。手写一份 `lab.config.json`，把 `paths` 指到现有文件即可：

```json
{
  "version": 1,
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

`lab_init.py --collab <模式>` 可以直接在建库时定下来。

`paths` 支持相对（相对于 `root`）与绝对路径混用，缺省项会补上默认相对路径。

配置查找顺序：`--config` → `$LAB_CONFIG` → **从当前目录向上查找** → `$DSH_HOME/lab.config.json` → `~/.dsh/lab.config.json`。

向上查找排在机器级默认之前：同一台机器上跑两个实验室时，「人在哪个实验室目录里」更能说明意图。

## 改过脚本之后

跑一遍冒烟测试，别靠印象：

```bash
cd <任意可写目录> && python <skill>/tests/smoke.py
```

它会在当前目录建 `.lab-ops-smoke/`（不用系统 temp，沙箱常不可写），跑完自动清理；`--keep` 保留产物方便排查。覆盖初始化、配置优先级、节内表格定位、设备倒挂与可疑周期、缺小节报警。

数据是纯文本，建议建个 git 仓库或定期备份——脚本会移动目录（结题归档）和改写索引，误操作时能回滚。技能自带 `.gitignore`，已经排掉测试产物、`__pycache__` 和索引备份；如果你把数据也放进同一个仓库，注意 `lab.config.json` 里是本机绝对路径，换机器要改。

## 升级到新版本时

技能升级不会动你的数据文件，但模板可能加了列。做法：

1. 看 `CHANGELOG.md` 里这一版「加了什么列 / 改了什么词」
2. 新列在你自己的文件里手工加上（模板里长什么样，照抄表头即可），旧数据留 `—`
3. 跑 `lab_check.py --upgrade` 核对缺列，再跑 `lab_check.py` 确认没有新的不一致

**不要**用新模板覆盖自己的数据文件——模板是起点，你的文件才是记录。

### 从 v1.x 升级到 v2.0（Plugin-First 目录迁移说明）

v2.0 将主仓库根升级为插件标准布局（`plugin.json` + `skills/lab-ops/`），不同安装方式的老用户按以下方式平滑升级：

- **实验室数据目录与 `lab.config.json`**：**零改动**，直接沿用。
- **使用 Release Zip 安装的 Skill 用户（DSH / Codex / 其他平台）**：下载新版 `lab-ops-v<版本>-skill.zip`（与 v1.x 完全相同的扁平结构）覆盖原技能目录即可；已有脚本路径与定时任务全部无需修改。
- **以前直接 `git clone` 到 `~/.dsh/skills/lab-ops/` 并习惯 `git pull` 的老用户**：
  - `main` 分支的 `SKILL.md` 与 `scripts/` 已移至 `skills/lab-ops/` 下，直接 `git pull` 会导致技能根找不到 `SKILL.md`、定时任务里的 `scripts/` 路径失效；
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
  - 也可改用 Release 里的 `lab-ops-v<版本>-skill.zip`，或把主仓库迁到独立目录后将 `skills/lab-ops/` 软链/复制到技能目录。
- **同一个宿主软件内只装一份（二选一）**：在 Google Antigravity 中，插件包已完整包含 `skills/lab-ops/`，安装到 `~/.gemini/config/plugins/lab-ops/` 后请删掉原先手动放进 `~/.gemini/config/skills/lab-ops/` 的旧副本，也不要把工作区测试副本 `.agents/plugins/lab-ops/` 与全局插件同时保留，避免同名 Skill 遮蔽新版。

## 别处实验室要改什么

| 位置 | 改什么 |
| --- | --- |
| `lab.config.json` 的 `academic` | 学制年数、入学月、毕业月（硕士 3 年 / 9 月 / 6 月是默认值） |
| `lab.config.json` 的 `paths` | 目录名、是否用中文目录；`paths.group_standards` 指定组内标准目录（默认 `protocols`，未填该字段的旧库自动兼容已有的 `实验资源/组内标准`） |
| 各数据文件 | 自行维护，模板只是起点 |
| `references/*.md` | 规则通用，一般不用动；措辞可按领域调整（如把「仪器」扩成「动物房」） |

同一个组里身份不统一时，`TEAM.md` 的「身份」列负责区分：`硕士`（默认）按 `duration_years`、`博士` 按 `phd_years` 推算毕业，年级写作研一 / 博一；`博士后` 和 `其他` 不排年级、不推毕业，进出走人工。

个别人（硕博连读、延期）在「学制」列写自己的年数覆盖默认值，填了就要同时改预计毕业，脚本会核对两者。
