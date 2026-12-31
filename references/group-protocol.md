# 组内标准 Protocol

数据：`protocols/`（默认），或在 `lab.config.json` 的 `paths.group_standards` 指定（未配置该字段的旧库会自动兼容已有的 `实验资源/组内标准/`）。

把一次讨论沉淀成**组内标准 Protocol**：一份学生能照做、能转发、能长期维护的 Markdown。
注意区分两类协议：课题目录下的 `projects/<负责人>/<课题>/02-协议-*.md` 管单个课题的具体实验步骤；这里管的是全组通用的方法与工作标准（第五套记录「规」）。

## 触发

- 「把刚才讨论写成 protocol 并归档」
- 「把刚才的结论整理成组内标准 / Protocol」
- 「更新一下 xxx 写作 Protocol」「Protocol 改版」
- 「新建一个 xxx Protocol」

用户说这些词时，**不要反问要写什么**——直接看本会话前面的讨论。只有标题或归类确实无法判断时才问一句。

## 动手前先读

1. `references/group-protocol-conventions.md` —— 目录、命名、模板、版本与归档规则（硬约束）
2. `references/group-protocol-authoring.md` —— 怎么把讨论写成一份合格 Protocol（内容要求）
3. `assets/templates/group-protocol.md` —— 固定模板

脚本为 `scripts/lab_protocol.py`（自动按统一顺序读取 `lab.config.json`，支持 `--config` 或 `--standards-dir`）；全库体检 `scripts/lab_check.py` 也会一并检查所有现行组内标准。写盘或改版前同样先跑 `scripts/lab_guard.py --path <目标文件>` 检查协作权限。

## 流程

### 第 0 步：判断新建还是改版

```powershell
python scripts/lab_protocol.py list
```

- 同一主题已有 Protocol → **改版**（走第 2 步）
- 没有 → **新建**（走第 1 步）

是不是要新建，也可以看用户的话：`刚才讨论…写成 protocol` 默认新建；
`把刚才讨论补进 xxx Protocol` 默认改版。

### 第 1 步：新建

1. **定名**：文件名/文件夹名 = `02-协议-<主题>`（简短、无空格、不带版本号）。
   如果已有系列分类目录（用 `lab_protocol.py list` 看到的路径前缀），按主题放进对应分类；否则放组内标准根目录。
2. **建骨架**（脚本会按固定模板建，版本 v1，日期今天）：

```powershell
python scripts/lab_protocol.py new --name "02-协议-示例主题" --category "<系列分类（可选）>" `
  --title "示例主题 Protocol" --english "Example protocol" `
  --scope "组内通用" --example "无" `
  --one-line "一句话标准" --usage "第一次用的同学，先读第 2 节…"
```

   `--title` / `--name` / `--category` 是关键；其余字段拿不准可以省略，脚本会留下「待补」。
   这些元数据最终要填成真话，不要照抄示例。
3. **写正文**：按模板的章节把「待补」换成讨论内容（见 `references/group-protocol-authoring.md`）。
   模板里的 `{{...}}` 一个都不能留。
4. **体检**：`python scripts/lab_protocol.py check <文件>`

   `OK` 且 0 错误才算完成；warning 尽量消掉。
5. **归档**：文件已经在最终位置（`protocols/…` 或 `paths.group_standards` 指定目录），不用再搬家。

### 第 2 步：改版

**先运行 revise，再改正文**——顺序反了会把改过的内容当成旧版归档：

```powershell
python scripts/lab_protocol.py revise "<分类>/02-协议-<主题>/02-协议-<主题>.md" `
  --level minor --change "补充 <主题> 的写法" --why "组会讨论决定统一"
```

它会做三件事：

1. 把旧版复制到同目录 `归档/02-协议-…-<旧日期>-<旧版本>.md`，并把旧副本的「文件状态」改成「已归档」
2. 把现行版头部改成新版本 + 今天日期
3. 在文末「变更记录」追加一行（版本、日期、改了什么、为什么）

同时会把旧的 `.docx` / `.pdf` 导出移进 `归档/`（若存在）——之后要重新导出新版。

- `--level minor`：澄清、补例子、补细节，做法不变 → v1 → v1.1 → v1.2
- `--level major`：改范围、改核心判断、改流程 → v1.2 → v2.0

改完正文后跑 `check`，0 错误才完成。

### 第 3 步：导出与汇报

- 需要转发学生时导出同名 `.docx` / `.pdf` 放在同一文件夹（与之前所有 Protocol 一致）。
  **Markdown 是唯一事实源**；改版后旧导出必须重新生成或移走，不能留过期 PDF。
- 回复用户时给三样：**路径、版本号、改了什么/归档在哪**。
  例如：「已归档到 …/02-协议-<主题>/，v1（现行版）」。

## 硬规则

- **不猜**：讨论里没有的事实、数值、阈值、文献不写；无法确定的写「待确认」并列出来。
- **不是会议纪要**：写成可以照做的标准（步骤、判据、检查清单、常见错误），不是逐字转录。
- **不覆盖旧版**：旧版一律进 `归档/`；文件名永远不带版本号，版本只在头部表格与变更记录。
- **固定模板**：头部表格七个字段一个不能少；末尾必须有「## 变更记录」四列表（早期列表式旧稿可用 `python scripts/lab_protocol.py migrate <文件>` 预览转换，确认后加 `--apply` 写入）。
- **命名**：`02-协议-<主题>`；文件夹与文件名同名；`.md` 是唯一源。
- **分类与系列**：有系列分类目录就放对应系列（用 `lab_protocol.py series new --name <系列名>` 建 `00-说明-<系列名>.md` 总纲，自动收录已有 Protocol），否则放组内标准根目录；在已有 `00-说明-…` 的系列里新增或删除 Protocol 时，`check` 与 `lab_check.py` 会自动核对同步状态。
- **脚本**：只用 Python 3.8+ 标准库。不要手改脚本建好的归档文件；要再改版就再走一次 revise。
