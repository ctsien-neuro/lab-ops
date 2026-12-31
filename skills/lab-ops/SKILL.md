---
name: lab-ops
description: >-
  Unified plain-Markdown lab record kit across five pillars (people, projects, ideas, equipment, and group Protocols) — fully bilingual (English & Simplified Chinese).
  Use for lab roster & graduation transfers, project tracking & archival, idea inbox & promotion, equipment calibration/maintenance ledgers, versioned group Protocols/series, full lab health checks, and the offline read-only Dashboard.
  实验室日常运转的五套记录（人 · 事 · 思 · 器 · 规）统一入口：名单、学生、研一研二研三、毕业、转档、新生、课题、立项、档案、脑洞、灵感、想法、仪器、设备、协议、protocol、组内标准、看板。
license: MIT
---

# 实验室运转（lab-ops）

人 · 事 · 思 · 器 · 规五套记录共用一套约定：所有数据都在一个**实验室根目录**下，每个模块几份人可读的 Markdown，体检脚本只读校验、绝不自动改内容。

数据文件是唯一事实源，脚本是体检工具。不要为了「看起来整洁」把内容搬进脚本或数据库——这些文件要能被人直接打开、直接改、进 Git、发给合作者。

第一次把技能交给别人时，让他先读 `QUICKSTART.md`（英文）或 `QUICKSTART.zh-CN.md`（中文）；`INSTALL.md` / `INSTALL.zh-CN.md` 讲安装与接管。

**双语语言匹配规则（Bilingual Matching）**：
- 初始化新实验室（`lab_init.py`）时：用户用英文沟通传 `--lang en`（生成纯英文骨架与 `references/en/` 约定），用中文沟通传 `--lang zh`；纯命令行未传 `--lang` 时脚本按系统 Locale 自动选择。
- 操作已有实验室时：默认跟随 `lab.config.json["language"]`（缺省为 `zh`），无需在英文会话或英文库里混用中文模板。英文参考细则见 `references/en/*.md`。

## 先定位配置

配置文件按顺序找，第一个存在的生效：

1. 命令行 `--config <路径>`
2. `$LAB_CONFIG` 环境变量
3. 从当前目录向上逐级查找 `lab.config.json`
4. 平台级 home：`$DSH_HOME/lab.config.json`（DeepSeek Harness）或 `~/.dsh/lab.config.json`

「近的优先」是有意的：同一台机器上跑两个实验室时，「人现在站在哪个目录」比「机器级默认配置」更能说明意图。脚本输出会打印配置来源，读结果前先看一眼那行。

配置里 `root` 是实验室根目录，`paths` 下的相对路径都相对于它；绝对路径原样使用。`academic` 三个参数（学制年数、入学月、毕业月）决定年级算法——不同实验室学制不同，先看这里再算。

```json
{
  "version": 1,
  "root": ".",
  "academic": { "duration_years": 3, "phd_years": 4, "entry_month": 9, "graduation_month": 6 },
  "paths": {
    "team": "people/TEAM.md",
    "alumni": "people/ALUMNI.md",
    "projects_index": "projects/INDEX.md",
    "projects_root": "projects",
    "ideas": "ideas/IDEAS.md",
    "equipment": "equipment/EQUIPMENT.md",
    "group_standards": "protocols"
  }
}
```

这个文件就是定制入口：学制年数、身份词表（`roles`）、状态词（`vocabularies`）、协作模式、文件路径都在里面。能改什么、什么别改，见 `references/conventions.md` 的「什么可以改，什么别改」——**词语可以换，骨架不要动**（文件名、小节名、日期格式、已有列名）。

没有配置时不要凭空假设路径——先跑初始化，或者问用户根目录在哪。

## 初始化两个场景

**新实验室**（空目录起）：

```bash
python scripts/lab_init.py --root <实验室根目录>
python scripts/lab_init.py --root <实验室根目录> --dry-run   # 先看要建什么
```

它会建目录、复制模板、写 `lab.config.json`，**已存在的文件一律跳过**，可以反复跑。

**已有目录**（文件散在别处、或目录名不同）：不要搬家。手写一份 `lab.config.json`，把 `paths` 指到现有文件即可。接管别人的实验室时先 `--dry-run`，再逐个确认。

## 模块路由（人 · 事 · 思 · 器 · 规）

| 模块 | 用户在做的事 | 读哪个 | 数据文件 / 脚本 |
| --- | --- | --- | --- |
| **人** | 加人、查人、年级、毕业转档、新生 | `references/people.md` | `people/TEAM.md`、`people/ALUMNI.md`、`scripts/roster.py` |
| **事** | 课题、立项、课题实验协议、实验记录、组会、结题归档 | `references/projects.md` | `projects/INDEX.md` + 每课题目录、`scripts/lab_archive.py` |
| **思** | 零散想法、灵感、要不要升格成课题 | `references/ideas.md` | `ideas/IDEAS.md` |
| **器** | 仪器、设备、维护、校准、故障（周期拿不准先跑 `scripts/lab_equip.py --name`） | `references/equipment.md` | `equipment/EQUIPMENT.md`、`scripts/lab_equip.py` |
| **规** | 组内标准 Protocol（把刚才讨论写成 protocol 并归档、命名、改版、版本一览） | `references/group-protocol.md` | `protocols/`（或 `paths.group_standards`）、`scripts/lab_protocol.py` |
| 权限 | 谁能改哪份文件 | `references/conventions.md`（协作模式一节） | `scripts/lab_guard.py` |
| 看板 | 打开或浏览只读可视化看板（插件模式） | — | 调用 `lab-ops_dashboard` 的 `open_dashboard`；未连接时引导在 Antigravity 桌面 App（`左侧边栏 Plugins / Customizations → Installed → MCP Servers`）、Antigravity IDE（`右上角 ... → MCP Servers`）、DSH 侧边栏（`Lab Ops`）或 Codex / WorkBuddy 插件面板启用；纯命令行可运行 `python mcp/lab_ops_mcp.py --serve --open` 或退回 `scripts/lab_check.py` |
| 调度 | 挂年度 / 月度任务（毕业转档、设备校准） | `references/schedules.md` | 任务调度本身 |
| 通约 | 通用写回约定（日期、变更记录、命名） | `references/conventions.md` | 全部 |

跨模块的动作（比如「这个课题立项要挂到某学生名下」）先读两个 reference，落盘时两个文件都要更新。

## 周期任务

毕业转档（每年）与设备校准（每月）建议挂成定时任务，prompt 与 rrule 见 `references/schedules.md`。这类任务的价值在**提醒人做决定**，不在自动改文件——prompt 里要写死「先问用户，确认后才改」，否则它会自作主张地整理一遍，而你无从察觉。

## 写之前先问守卫

实验室的写权限是配置出来的（`collaboration.mode`：`open` / `file` / `field` / `pi-only`），不是默认假设。改任何数据文件前跑一次：

```bash
python scripts/lab_guard.py --path <目标文件>
```

退出码 1 表示这个文件归 PI 定稿，把内容交给 PI，不要直接写。规则见 `references/conventions.md`。

## 动手前先体检

```bash
python scripts/lab_check.py
python scripts/lab_check.py --as-of 2027-07     # 复盘历史漏跑
python scripts/lab_check.py --json              # 给别的脚本用
```

它一次过完五套记录：配置文件与目录是否齐全、名单年级与毕业推算是否自洽、索引里的课题是否真有档案、灵感是否超期积压、设备定期动作是否到期、组内标准 Protocol 的七字段/同名目录/变更记录是否自洽。退出码 1 表示有活要干。**改动前跑一次**，能避免拿着过期快照推演——这类错误最难发现，因为文件看起来完全正常。

## 四条通例

这四条是整套系统的承重墙，换实验室也不要改：

1. **不猜**。撞名、缺字段、去向不明，先问。写进文件的猜测比空白危害大得多——空白会被追问，猜测会被当成事实引用。
2. **转档不是删除**。人毕业、课题结题、设备报废，都是移到另一份记录，不是从系统里抹掉。
3. **每次改动留痕**。文件里的「最后更新」+ 一行变更记录。半年后回头看，只有这几行能解释为什么当时这么定。
4. **先体检再动手**。年级、毕业年月、索引与档案一致性，一律脚本算，不靠心算。

## 分发给别的实验室

这个技能不含任何实验室的个人数据，模板是空的。分发时整目录拷走即可（见 `INSTALL.md`）。接收方要改的只有三样：`academic` 参数、`paths` 目录名、语言措辞。`references/` 里的规则是通用的，不需要改。

如果对方用的是别的 agent 平台，SKILL.md 的 YAML frontmatter 格式（`name` + `description`）是通用 Agent Skills 约定，目录放到该平台的技能目录即可。

## 改这个技能时

改完脚本先跑冒烟测试，别靠印象：

```bash
cd <任意可写目录> && python <skill>/tests/smoke.py
```

`smoke.py` 63 条用例覆盖五套记录（人 · 事 · 思 · 器 · 规）的初始化、配置优先级、节内表格定位、年级推算、结题归档、设备倒挂、组内标准新建/改版归档/旧式变更记录迁移/协议系列管理、写前守卫、只读 MCP 看板协议、全方位中英双语全链路，以及脱敏扫描与最小运行集双目标（Skill / Google 插件）白名单分发校验。发布前必须全绿。
