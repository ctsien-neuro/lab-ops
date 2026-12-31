# {{TITLE}}

**{{SUBTITLE}}**

| Field | Value |
| --- | --- |
| Series | {{SERIES_NAME}} |
| Version | {{VERSION}} |
| Date | {{DATE}} |
| Status | {{STATUS}} |
| Location | `{{LOCATION}}` |
| Scope | {{SCOPE}} |
| One-Line Summary | **{{ONE_LINE}}** |

> How to use: {{USAGE}}

---

## 1. Series Scope & Boundaries

{{PURPOSE}}

---

## 2. Workflow & Handoffs

{{FLOW}}

---

## 3. Included Protocols

| Order | Stage | Protocol | Version | Notes |
| --- | --- | --- | --- | --- |
{{PROTOCOL_ROWS}}

---

## 4. Maintenance & Archival Rules

- Keep each Protocol in its own identically named subfolder. Create with `scripts/lab_protocol.py new --category "{{SERIES_NAME}}" --lang en` and revise with `revise` (superseded versions move automatically to `archive/`).
- Whenever you add, remove, or reorder Protocols, update Section 3 and append an entry to `## Change Log`. `scripts/lab_protocol.py check` and `scripts/lab_check.py` verify index consistency automatically.
- Bump the series version (`v1` → `v1.1` / `v2.0`) when changing overall scope or handoffs.

---

## Change Log

| Version | Date | Changes | Rationale |
| --- | --- | --- | --- |
| {{VERSION}} | {{DATE}} | {{CHANGE}} | {{WHY}} |
