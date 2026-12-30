# 定时任务

两件事值得挂成周期任务：**毕业转档**（每年一次）和**设备校准**（每月一次）。两者的共同点是：漏掉时文件看起来完全正常，只有跨过时点才会发现问题。

## 共同约定

- prompt 里不写死年份，用「本月」「今年」表述，漏跑后按数据重算仍然正确。
- 第一步永远是跑 `lab_check.py`，不要靠记忆判断现状。
- 任何写入前先问确认，确认后才改文件。定时任务最容易犯的错是自作主张地「顺手整理」。
- 触发时间避开周末；毕业转档留出整月余量（默认月中）。

## 1. 毕业转档（每年 `graduation_month`，默认 6 月 15 日）

用所在平台的调度工具建（DeepSeek Harness 是 `schedule_create`，Claude Code 之类可以用 cron 加提醒）。投递目标选「首次触发时新开一个会话」，不要绑在某个已有聊天上——多年任务不能依赖某个会话还活着。

```text
title: 毕业生转档核对
rrule: DTSTART;TZID=Asia/Shanghai:<今年>{{GRAD_MONTH}}15T090000
       RRULE:FREQ=YEARLY;BYMONTH={{GRAD_MONTH}};BYMONTHDAY=15
```

prompt：

```text
实验室名单年度轮转（毕业转档）。

1. 先加载技能 lab-ops，跑 scripts/lab_check.py。
2. 找出预计毕业在本月、或已过期仍在在校名单里的人。
3. 逐个问用户：是否已毕业、毕业去向。未得到明确确认前，不改任何一行。
4. 确认后转档，不是删除：从 TEAM.md 移出该行 → 在 ALUMNI.md 追加一行，补齐毕业年月、去向、课题 / 论文（不确定写「待补」）→ 两份文件都更新日期与变更记录。
5. 本月没有该毕业的人，只回一句，不改文件。
6. 汇报：谁已转档、谁待确认、在校与毕业人数。

数据文件可能在 agent 默认工作目录之外，写入前确认路径。指代学生遵守 TEAM.md 的指代规则，撞名先问。
```

## 2. 设备校准（每月 1 日）

```text
title: 设备校准提醒
rrule: DTSTART;TZID=Asia/Shanghai:<下个月>01T090000
       RRULE:FREQ=MONTHLY;BYMONTHDAY=1
```

prompt：

```text
设备校准与维护提醒。

1. 先加载技能 lab-ops，读 EQUIPMENT.md。
2. 列出「下次校准」在本月或已过期的设备；已报废的跳过，维修中的单独提一句。
3. 逐台问用户是否已完成；完成的把「下次校准」改成新日期，并在台账「变更记录」追加一行。
4. 没有到期的只回一句「本月无到期校准」，不改文件。
5. 汇报：到期台数、已更新台数、仍在维修中的设备。
```

## 3. 可选：灵感盘点（每季度）

不强制。如果 `ideas/IDEAS.md` 待判超过 90 天，`lab_check.py` 会自己提示；想要主动提醒的话：

```text
rrule: DTSTART;TZID=Asia/Shanghai:<下个季度首月>01T090000
       RRULE:FREQ=MONTHLY;INTERVAL=3;BYMONTHDAY=1
```

prompt 只需一句：把 `待判` 的灵感按日期列出来，标出超过 3 个月的，问用户逐条判（升格 / 合并 / 弃）。

## 没有 agent 调度的环境

cron 只能跑脚本，而这两个任务的实质是「提醒人做决定」，不是「自动改文件」——脚本本身不改任何内容。所以：

- cron 适合跑 `lab_check.py` 并把输出发给自己（纯巡检）；
- 真正的提醒请用日历、或支持 agent 的平台调度。

cron 巡检示例：

```cron
0 9 1 * * cd /path/to/lab && python /path/to/lab-ops/scripts/lab_check.py --json | mail -s "lab check" you@example.com
```

## 挂任务后要改的地方

学制参数或目录变更时，这两条任务的 prompt 不用改（它们靠 `lab.config.json` 找路径），但要确认新配置下 `lab_check.py` 能跑通——任务失败往往是因为配置挪了位置而没同步。
