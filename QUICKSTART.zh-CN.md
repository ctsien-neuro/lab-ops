[English](QUICKSTART.md) | **简体中文**

# 快速上手

给 PI 的一页说明。装完之后按这个顺序走一遍，大概二十分钟。

## 一、先把它跑起来

**新实验室**：

```bash
python scripts/lab_init.py --root D:\lab --collab open --lang zh
```

- `--lang`：支持 `zh` / `en`（不传时按系统语言自动选择：中文系统默认 `zh`，其他环境默认 `en`，并写入 `lab.config.json` 的 `language` 字段）。
- `--collab`：写权限模式：`open`（谁都能改）/ `file`（立项书与组内标准 PI 独占）/ `field`（每节标注）/ `pi-only`（只有 PI 写）。选错不要紧，改 `lab.config.json` 一行就行。

**已经有目录**：不要搬家，手写一份 `lab.config.json` 把 `paths` 指过去（格式见 [INSTALL.zh-CN.md](INSTALL.zh-CN.md)）。

跑一下体检，确认结构正常：

```bash
python scripts/lab_check.py
```

在 **Google Antigravity**、**OpenAI Codex**、**腾讯 WorkBuddy** 或 **DeepSeek Harness** 插件模式下，还可以直接打开 **Lab Ops** 离线只读图形看板；纯命令行环境可执行 `python mcp/lab_ops_mcp.py --serve --open` 在本机浏览器查看。

## 二、六件日常事

### 1. 有人进组

打开 `people/TEAM.md`，在「名单」表加一行：姓名、拼音、缩写、姓氏、身份、入学、预计毕业。

「身份」写 `硕士` / `博士` / `博士后` / `其他`，留空按硕士。年级不用自己算——脚本会按入学年月重算。

### 2. 有人毕业

六月前后跑：

```bash
python scripts/lab_check.py        # 会列出该毕业和已过期的人
```

确认毕业后转档，不是删除：从 `TEAM.md` 移出，在 `ALUMNI.md` 加一行（去向不确定写「待补」）。

### 3. 开一个课题

必须四条同时满足才建目录：一句话问题、一条可证伪的假设、至少一条证据或明确空白、你同意。

```bash
python scripts/lab_init.py --new-project 张三/痛觉敏化
```

然后在 `projects/INDEX.md` 的「课题一览」加一行（别忘了「目录」列）。

### 4. 有个想法

先记进 `ideas/IDEAS.md`，**不要**急着建课题目录。空目录会让「做到哪了」变成幻觉。

### 5. 买设备 / 该维护了

`equipment/EQUIPMENT.md` 加一行。周期拿不准先问：

```bash
python scripts/lab_equip.py --name 正置荧光显微镜
```

它按类别给建议值和依据，你填的值优先。

### 6. 写组内标准 Protocol

讨论出一个全组通用的方法或规范后，对 agent 说：

> 把刚才讨论写成 protocol 并归档

agent 会按 `references/group-protocol.md` 的固定模板成文、命名，放进组内标准目录（默认 `protocols/`，或在 `lab.config.json` 的 `paths.group_standards` 指定如 `实验资源/组内标准/`）；多份相关 Protocol 可用 `series new` 建系列说明文档统一排序与边界。改版时旧版进 `归档/`、版本号 +1、变更记录追加一行。详细规则：`references/group-protocol-conventions.md`。

## 三、日常怎么跟 agent 说

不需要记命令，正常说话就行：

- 「小李现在做的是什么」→ 会先核对撞名，再读档案
- 「张三这个月进展」→ 读她课题的 `01-档案.md`
- 「组里现在有哪几个课题」→ 列出索引里的课题与状态
- 「加个新生，叫……」→ 按模板补一行
- 「这台离心机什么时候该维护」→ 查台账并算到期
- 「把刚才讨论写成 protocol 并归档」→ 按固定模板成文、命名并存入组内标准目录
- 「打开 Lab Ops 看板」→ 在支持的插件宿主中打开离线只读看板（Google Antigravity 与 DSH 支持常驻侧边栏/面板；Codex 支持 MCP Apps 看板；WorkBuddy 受宿主机制限制仅支持对话内唤起；任意环境均可用 `python mcp/lab_ops_mcp.py --serve --open`）。语言默认跟随 `lab.config.json`，可在「目录 / 口径」抽屉中切换。

agent 会自己加载 `lab-ops` 技能、跑体检、按协作模式判断能不能写。

## 四、每月 / 每年

```bash
python scripts/lab_check.py          # 每月一次就够
python scripts/lab_check.py --json   # 给定时任务用
```

它会一次查完五套记录：名单年级是否自洽、该毕业的人有没有转档、课题索引与目录是否对得上、灵感是否积压、设备有没有到期、现行组内标准 Protocol 与系列说明是否一致。

**有退出码 1 就说明有事要做**，输出里逐条点名。

## 五、三个常见误区

1. **别手算年级**。跨 9 月会跳一级，手算必错；漏跑定时任务时按入学年月重算。
2. **别删行**。毕业、结题、设备报废都是「移到另一份记录」，删了就永久丢失。
3. **别建空档**。没有假设的想法放收件箱，等问题、假设、证据齐了再建目录。

## 六、出问题了先看这几处

| 现象 | 先查 |
| --- | --- |
| 脚本说找不到配置 | 人在不在实验室根目录？看输出里的「来源」那行 |
| 体检报「缺 ## 名单 小节」 | 文件被改过结构，把标题补回去 |
| 归档做错了 | 索引有 `INDEX.md.bak-<时间戳>`，拷回去；再把 `_archive/` 下的目录移回原位 |
| 数字对不上 | 先看「来源」是不是另一个实验室的配置 |
| 想改规矩或语言 | `lab.config.json`：学制、协作模式、路径、`language`（`zh` / `en`） |

改完脚本要验证的话，跑 `python tests/smoke.py`（69 条，全绿才发布）。
