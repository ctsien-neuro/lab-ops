# 变更记录

## v2.0（2026-12-31）

Plugin-First 双模架构升级、「人 · 事 · 思 · 器 · 规」五套记录底层彻底统一、新增离线只读插件看板（Lab Ops Dashboard）与严格白名单防泄露分发体系。

**五套记录彻底平权（第五模块「规」全链路打通）**

- `lab_common.py` 的 `DEFAULT_PATHS` 正式加入 `"group_standards": "protocols"`；接管未写该字段的 v1.x 旧配置时自动兼容已有的 `实验资源/组内标准/`
- `lab_init.py` 初始化新实验室时同步建出 `protocols/` 目录并写入 `lab.config.json`
- `lab_protocol.py` 复用 `lab_common` 统一配置查找优先级，新增 `--config` 参数，支持空目录 0 错误体检，修正 `维护位置` 相对根目录推导；新增 `migrate` 子命令（默认只预览，`--apply` 写入）将旧式列表变更记录转为四列表格；新增 `series new/list`、`assets/templates/group-protocol-series.md` 与多模式排序（说明表 > 元数据 `序号` > 编号前缀），自动检查系列未登记（`warn`）与幽灵引用（`ERROR`）
- `lab_check.py` 全库体检一次过完五套记录（汇总行与 `--json` 的 `counts.protocols` 同步纳入组内标准份数，元数据/变更记录错误计入阻塞项）
- `lab_guard.py` 在 `file` 协作模式下按路径区分「组内标准 Protocol」（PI 定稿确认，退出码 `1`）与课题内「`02-协议-*`」（学生起草、提醒 PI 审，退出码 `0`）

**Plugin-First 双模架构与离线只读看板（Lab Ops Dashboard）**

- 仓库根升级为标准插件结构（`plugin.json`、`assets/logo.svg`、`rules/AGENTS.md`、`mcp_config.json`、`mcp/`），单源 Skill 本体位于 `skills/lab-ops/`（兼容 Google Antigravity、DeepSeek Harness、Codex 及通用 Agent Skills 平台）
- 新增纯 Python 3.8+ 标准库实现的本地只读 MCP Server（`mcp/lab_ops_mcp.py`，零 `pip install`、零联网）与 100% 离线单文件自包含看板（`mcp/dashboard.html`，SEP-1865 `ui://`）：
  - 支持 Google Antigravity 右侧边栏（`aux_pane`）与左侧导航全页（`global`）打开 `Lab Ops` 看板，一览体检待办、成员与毕业、在研与结题课题、灵感收件箱、仪器到期及组内标准 Protocol（含「系列分组视图」：序号/阶段标签、同步提示与分组/平铺切换）
  - 严守只读边界（Read-Only Lens）：不直接改写磁盘文件，点击待办与可完善提示项（含精确 `指向`、`操作` 说明与打开源文件、升级变更记录等按钮）仅回填对话区，经 `lab_guard.py` 与 PI 确认后才落盘；支持侧边栏窄屏响应式排版；在 DSH / Codex CLI 等非 UI 宿主上自动降级返回五模块结构化只读 Markdown 摘要
  - 明确看板两级开关与重启后找回入口（`Additional Options (...) → MCP Servers → lab-ops_dashboard`），并在 `rules/AGENTS.md` / `SKILL.md` / `INSTALL.md` 中固化路由规则

**防泄露与三模式最小白名单分发**

- `tests/desensitize.py` 支持无参数独立通用隐私扫描（绝对路径、用户目录、未放行邮箱、手机号、内网 IP、常见 Token/密钥）与 `--against-dir` 外部目录基线反查
- `tests/preflight.py` 升级为 `repo` / `plugin-dist` / `skill-dist` 三模式严格白名单校验，新增 `plugin.json`、`mcp_config.json` 与看板零外链 CDN 硬校验
- 新增 `tests/pack_dist.py` 双目标白名单打包器，一次生成 `lab-ops-v2.0-skill.zip`（扁平独立 Skill 包，与 v1.x 目录结构完全一致）与 `lab-ops-v2.0-google-plugin.zip`（最小插件包），并支持 `--sync-skill-branch` 将最小扁平 `skill-dist` 快照同步到本地 `skill` 分支
- 新增 `.gitattributes`（`* text=auto eol=lf`）统一跨平台换行符，并补充两张脱敏虚构数据的 v2.0 离线只读看板演示图（`docs/showcase/dashboard/`）
- `tests/smoke.py` 扩展至 57 条用例

**v1.x → v2.0 升级说明**

- 实验室数据目录与 `lab.config.json` **零改动**；Zip 安装用户下载 `lab-ops-v2.0-skill.zip` 覆盖原技能目录即可；此前直接 `git clone` 到技能目录的用户可切到扁平 `skill` 分支继续 `git pull`，详见 `INSTALL.md` 迁移说明

## v1.3（2026-12-28）

展示素材与文档更新，无功能变更。

- 新增 Codex 桌面 App 风格的中英双语使用效果图：`docs/showcase/codex/zh/`（中文 6 张）与 `docs/showcase/codex/en/`（英文 6 张）
- 英文 README 增加 `In action — Codex desktop-style demo`，中文 README 增加 `使用效果（Codex 桌面 App 风格演示）`；各语言只引用本语言图片
- 新增 `docs/social-preview-1280x640.png`；GitHub 仓库 Social preview 设为该全英文图
- 更新版本号、README 下载文件名与 CITATION 到 v1.3；功能、脚本、数据格式与测试均无变化

## v1.2（2026-12-27）

仅英文 README 措辞修正，无功能变更。

- 英文 README 不再夹中文目录名：`实验资源/组内标准/` 改为 "the configured group-standards directory"，`归档/` 改为 "the archive subfolder"
- 英文 README 除语言切换链接外不含中文
- 版本号、Release 文件名、CITATION 同步到 v1.2

## v1.1（2026-12-27）

文档措辞修订，无功能变更。

- 统一把 group-protocol 表述为 lab-ops 的**第五个记录模块**，与人员、课题、灵感、设备并列；简称「人、事、思、器、规」
- 去掉 README / SKILL.md / QUICKSTART.md / references / CITATION.cff 中「子模块 / submodule / 独立安装」等旧说法
- 中文 README 增加「人 · 事 · 思 · 器 · 规」简称；英文 README 同步为 five record books
- 功能、脚本、数据格式、命令、测试均无变化（tests/smoke.py 38/38）

## v1.0（2026-12-08）

首个公开发布版。

**五套记录**

- 人员：在校名单与毕业生名录，年级按入学年月重算，毕业是转档不是删除
- 课题：索引 + 每课题一个目录（立项书 / 档案 / 协议 / 记录 / 归档），结题归档
- 灵感：收件箱，四条件齐了才升格成课题
- 设备：主台账 + 单机档案，所有「下次*」列自动识别到期
- 组内标准 Protocol（group-protocol）：固定模板成文（七字段元数据表 + 编号章节 + 变更记录四列表）；用 `scripts/lab_protocol.py` 新建、改版、体检，旧版自动进 `归档/` 并更新版本号与变更记录；细则见 `references/group-protocol.md`、`references/group-protocol-conventions.md`、`references/group-protocol-authoring.md`

**可配置**

- 学制（硕士 / 博士年数）、身份词表（可自定义「直博」这类）
- 状态词表（课题、设备、灵感三套）
- 文件路径、协作模式（open / file / field / pi-only）
- 设备周期默认值（`assets/equipment-defaults.json`，是数据文件）

**脚本**

- `lab_init.py` 建骨架 / 新建课题，幂等，永不覆盖
- `lab_check.py` 全库体检，退出码 1 表示有活要干；`--upgrade` 对比模板列出数据文件缺的新列
- `roster.py` 只查人员
- `lab_equip.py` 设备周期建议与审计
- `lab_archive.py` 结题归档，默认预览，改索引前自动备份
- `lab_guard.py` 写前按协作模式判断
- `lab_protocol.py`：group-protocol 模块——new / revise / check / list（模板成文、命名、归档、改版）

**文档**

- `SKILL.md` 给 agent 的路由与通则
- `QUICKSTART.md` 给 PI 的一页上手
- `INSTALL.md` 安装、接管、升级
- `references/` 各模块的细则与「什么可以改，什么别改」
- group-protocol 模块：`实验资源/组内标准/` 的 Protocol 生成与改版

**测试**

- `tests/smoke.py` 38 条，覆盖初始化、配置优先级、节内定位、设备校验、归档、守卫、自定义词表，以及 group-protocol 模块（模板 / 新建 / 改版归档 / 体检）
- `tests/desensitize.py` 用本实验室数据当基线反查泄露，分发前必跑
- `tests/preflight.py` 分发前全身体检：结构 / 许可 / 变体隔离 / 引用 / 编码 / 平台耦合 / 版本

**许可**

- MIT 许可，署名为唯一要求
- `README.md`：给 GitHub 首页的一页说明

**已知边界**

- 多人同时编辑同一文件会互相覆盖，只靠变更记录事后发现
- 博士后与其他身份不排年级、不推毕业，进出走人工
- `field` 协作模式靠节内标注执行，脚本只能提醒
