# 安装与分发

这套记录不含任何个人数据，模板是空的：复制技能目录即可分发给别的实验室。

**分发前确认包里没有你自己的 `lab.config.json` 和数据文件。**它含本机绝对路径；数据文件含学生姓名与课题。只给技能目录（SKILL.md、references、scripts、assets、tests 和两份说明），对方在自己机器上初始化。

读者假定会跑命令行、能看懂 JSON 配置——这是给同行 PI 用的工具，不是给学生用的界面。学生能不能直接改文件，由 `collaboration.mode` 决定（见下）。

## 装到 DeepSeek Harness

把整个 `lab-ops/` 目录放进技能目录：

```
<DSH_HOME>/skills/lab-ops/
```

`DSH_HOME` 通常是 `~/.dsh`；桌面版可能改到别处，以进程环境变量里的实际值为准。放好后新开会话，技能列表里会出现 `lab-ops`。

## 装到别的 agent 平台

`SKILL.md` 的 frontmatter（`name` + `description`）是通用 Agent Skills 约定：

- Claude Code / Claude.ai：`~/.claude/skills/lab-ops/`
- 其他平台：放到它的 skills 目录，保持目录名与 `name` 一致

`scripts/` 只需要 Python 3.8+，无第三方依赖，可以脱离 agent 直接跑。脚本不用任何平台 API（没有 DSH、Cordis、Windows 专有调用），路径全走 `pathlib`，文件读写都显式 `utf-8`；实测换安装位置、把技能目录改名、从无关目录用相对路径调用都能跑。

## 首次初始化

```bash
python scripts/lab_init.py --root <实验室根目录>          # 建骨架
python scripts/lab_init.py --root <实验室根目录> --dry-run # 先看要建什么
```

生成的布局：

```
<根目录>/
├── lab.config.json
├── people/      TEAM.md（在校）  ALUMNI.md（毕业生）
├── ideas/       IDEAS.md（灵感收件箱）
├── equipment/   EQUIPMENT.md（仪器台账）
└── projects/    INDEX.md（课题索引）
                 _template/（新课题模板）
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
    "projects_root": "D:\\lab\\projects"
  }
}
```

协作模式初始化时选，之后改这一行即可：

| 值 | 规矩 |
| --- | --- |
| `open` | 谁都能改，改完留痕（默认） |
| `file` | 立项书 PI 独占，档案学生维护，协议学生写 PI 审 |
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
3. 跑 `lab_check.py`，确认没有新的不一致

**不要**用新模板覆盖自己的数据文件——模板是起点，你的文件才是记录。

## 别处实验室要改什么

| 位置 | 改什么 |
| --- | --- |
| `lab.config.json` 的 `academic` | 学制年数、入学月、毕业月（硕士 3 年 / 9 月 / 6 月是默认值） |
| `lab.config.json` 的 `paths` | 目录名、是否用中文目录；`paths.group_standards` 可指定组内标准目录（默认 `实验资源/组内标准`） |
| 各数据文件 | 自行维护，模板只是起点 |
| `references/*.md` | 规则通用，一般不用动；措辞可按领域调整（如把「仪器」扩成「动物房」） |

同一个组里身份不统一时，`TEAM.md` 的「身份」列负责区分：`硕士`（默认）按 `duration_years`、`博士` 按 `phd_years` 推算毕业，年级写作研一 / 博一；`博士后` 和 `其他` 不排年级、不推毕业，进出走人工。

个别人（硕博连读、延期）在「学制」列写自己的年数覆盖默认值，填了就要同时改预计毕业，脚本会核对两者。
