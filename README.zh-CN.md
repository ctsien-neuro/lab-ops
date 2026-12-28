# lab-ops

**语言：** [English](README.md) | 简体中文

**GitHub：** <https://github.com/ctsien-neuro/lab-ops> · **作者：** Cheng Qian · ORCID: 0000-0001-7573-3717

实验室记录骨架：**人 · 事 · 思 · 器 · 规**——人员名单、课题、灵感收件箱、仪器台账、组内标准 Protocol；五套纯 Markdown 记录，配一组只读校验脚本。

给 PI 用。数据存在你自己的电脑上，不联网，不进数据库；出问题用记事本就能改。

## 它做什么

| 模块 | 记录什么 | 自动检查什么 |
| --- | --- | --- |
| 人员 | 在校名单、毕业生名录 | 年级按入学年月重算，毕业到期未转档会点名 |
| 课题 | 索引 + 每课题一个目录（立项书 / 档案 / 协议 / 记录 / 归档） | 索引与目录是否对得上、档案是否停更 |
| 灵感 | 收件箱，四条件齐了才升格成课题 | 积压超过 90 天的待判想法 |
| 设备 | 主台账 + 可选单机档案 | 所有「下次*」列的到期项、日期倒挂 |
| 组内标准 Protocol | `实验资源/组内标准/` 下的通用 Protocol（模板成文、命名、归档、改版） | 文件夹与文件同名、七字段、版本/日期/变更记录一致 |

## 组内标准 Protocol

**group-protocol** 是第五套记录，和人员、课题、灵感、设备并列。讨论完，说一句「把刚才讨论写成 protocol 并归档」，agent 就按固定模板成文、命名、存进 `实验资源/组内标准/`；
改版时旧版进 `归档/`、版本号 +1、变更记录追加一行。规则见 `references/group-protocol.md`，
命令是 `scripts/lab_protocol.py`（new / revise / check / list）。

## 使用效果（Codex 桌面 App 风格演示）

> 以下为 Codex 桌面 App 风格的模拟演示图，不是 OpenAI 官方截图；姓名、课题与设备均为虚构示例。

| 全库体检 | 人员与毕业 |
| --- | --- |
| ![全库体检](docs/showcase/codex/zh/01-health-check.png) | ![人员与毕业](docs/showcase/codex/zh/02-people-and-graduation.png) |

| 打开我的脑洞（课题） | 灵感收件箱 |
| --- | --- |
| ![打开我的脑洞](docs/showcase/codex/zh/03-project-board.png) | ![灵感收件箱](docs/showcase/codex/zh/04-idea-inbox.png) |

| 设备到期 | 组内标准 Protocol |
| --- | --- |
| ![设备到期](docs/showcase/codex/zh/05-equipment-due.png) | ![组内标准 Protocol](docs/showcase/codex/zh/06-group-protocol.png) |

## 它不做什么

- 不替你做判断。它管记录，不管人。
- 不联网、不调模型、不上传任何数据。
- 不自动改文件。所有写操作都要你（或你的 agent）明确执行，归档这类操作默认只预览。

## 安装

仓库：<https://github.com/ctsien-neuro/lab-ops>（Release 页有 `lab-ops-v1.2-public.zip`；也可以 `git clone`）。

把 `lab-ops/` 放进 agent 的技能目录：

- DeepSeek Harness：`~/.dsh/skills/lab-ops/`
- Claude Code：`~/.claude/skills/lab-ops/`

只要求 Python 3.8+，无第三方依赖。也可以完全不用 agent，直接跑脚本。

## 开始用

```bash
python scripts/lab_init.py --root ~/lab --collab open
python scripts/lab_check.py
```

先读 `QUICKSTART.md`（一页，给 PI 的日常操作），安装与接管已有目录见 `INSTALL.md`。

## 目录结构

```
SKILL.md            agent 读的：路由与通则
QUICKSTART.md       人读的：一页上手
INSTALL.md          安装 / 接管 / 升级 / 分发前检查
references/         各模块的细则、可改与不可改的边界（含 group-protocol）
scripts/            init / check / roster / equip / archive / guard / lab_protocol
tests/              smoke.py（38 条，覆盖全部功能，含 group-protocol 模块）、
                    preflight.py（发布前体检）、desensitize.py（脱敏）
assets/templates/   空模板、课题目录骨架与 group-protocol 模板
docs/showcase/      Codex 桌面 App 风格演示图（虚构数据，分 zh/ 与 en/）
docs/               social-preview-1280x640.png（英文社交预览图）
```

## 定制

`lab.config.json` 是唯一入口：学制年数与身份（硕士 / 博士 / 直博 / 博士后）、状态词表、文件路径、写权限模式，都在这里。**能改什么、什么别改**见 `references/conventions.md`。

## 反馈

问题、建议、想加的功能：chengtsien@gmail.com，或在本仓库开 GitHub Issue。

## 引用

见仓库里的 `CITATION.cff`（GitHub 仓库页右侧的 **Cite this repository** 会自动读取）。

## 许可

MIT。用、改、再分发都行，保留版权与许可声明即可。
