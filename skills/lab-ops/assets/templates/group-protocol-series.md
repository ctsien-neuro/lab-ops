# {{TITLE}}

**{{ENGLISH_TITLE}}**

| 字段 | 内容 |
| --- | --- |
| 版本 | {{VERSION}} |
| 日期 | {{DATE}} |
| 文件状态 | {{STATUS}} |
| 维护位置 | `{{LOCATION}}` |
| 适用范围 | {{SCOPE}} |
| 一句话定位 | **{{ONE_LINE}}** |

> 使用方式：{{USAGE}}

---

## 1. 系列定位与边界

{{PURPOSE}}

---

## 2. 推荐阅读与执行顺序

{{FLOW}}

---

## 3. 系列 Protocol 目录

| 序号 | 阶段 / 主题 | Protocol | 版本 | 适用时机 |
| --- | --- | --- | --- | --- |
{{PROTOCOL_ROWS}}

---

## 4. 维护与归档约定

- 本系列下每份 Protocol 独立成同名文件夹，使用 `scripts/lab_protocol.py new --category "{{SERIES_NAME}}"` 新建、`revise` 改版（旧版自动进入对应 Protocol 的 `归档/`）。
- 新增、删除或调整成员顺序时，同步更新第 3 节目录表及本文件末尾「变更记录」；`scripts/lab_protocol.py check` 与 `scripts/lab_check.py` 会自动核对目录一致性。
- 若本系列调整整体结构或边界，在「变更记录」中留痕并按 `v1` → `v1.1` / `v2.0` 递增版本。

---

## 变更记录

| 版本 | 日期 | 改了什么 | 为什么 |
| --- | --- | --- | --- |
| {{VERSION}} | {{DATE}} | {{CHANGE}} | {{WHY}} |
