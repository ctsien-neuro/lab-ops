**English** | [简体中文](QUICKSTART.zh-CN.md)

# Quick Start

A one-page guide for PIs. Walk through this once after installing — it takes about 20 minutes.

## 1. Get started

**New lab**:

```bash
python scripts/lab_init.py --root ~/lab --collab open --lang en
```

- `--lang`: `en` or `zh` (if omitted, detects your system locale and writes `"language"` to `lab.config.json`).
- `--collab`: write-permission mode — `open` (anyone edits) / `file` (proposals and group Protocols PI-only) / `field` (per-section notes) / `pi-only` (PI writes only). You can change it later in `lab.config.json`.

**Existing folder**: do not move or rename your files. Write a `lab.config.json` pointing `paths` to your existing files (see [INSTALL.md](INSTALL.md)).

Run a read-only check to confirm everything lines up:

```bash
python scripts/lab_check.py
```

In plugin mode across **Google Antigravity**, **OpenAI Codex**, **Tencent WorkBuddy**, and **DeepSeek Harness**, you can also open the **Lab Ops** offline read-only graphical dashboard (or run `python mcp/lab_ops_mcp.py --serve --open` in any terminal).

## 2. Six daily tasks

### 1. New member joins

Open `people/TEAM.md` and add a row under `## Roster`: Name, Romanized, Initials, Surname, Role, Enrolled, Expected Grad.

Set `Role` to `Master's` / `PhD` / `Postdoc` / `Other`. Never compute program years by hand — scripts recompute them from `Enrolled`.

### 2. Someone graduates

Around graduation month, run:

```bash
python scripts/lab_check.py        # flags due and overdue graduations
```

Transfer confirmed graduates from `TEAM.md` to `ALUMNI.md` — never delete history (write `TBD` if destination is unconfirmed).

### 3. Start a new project

Create a project folder only when all four criteria hold: one-sentence question, falsifiable hypothesis, evidence or defined gap, and PI approval.

```bash
python scripts/lab_init.py --new-project alice/sleep-spindles
```

Then add one row under `## Active Projects` in `projects/INDEX.md` (including the `Folder` column).

### 4. Capture an idea

Log it in `ideas/IDEAS.md` first — do **not** create an empty project folder prematurely.

### 5. Add or maintain equipment

Add a row to `equipment/EQUIPMENT.md`. Unsure about the interval? Ask the helper:

```bash
python scripts/lab_equip.py --name "Confocal Microscope" --lang en
```

It suggests a starting point with basis; your entered values always take precedence.

### 6. File a group Protocol

Once a lab discussion settles on a shared workflow, tell your agent:

> Turn our discussion into a versioned group Protocol and file it

The agent drafts it from the fixed template (`references/en/group-protocol.md`) inside `paths.group_standards` (default `protocols/`). Related Protocols can be grouped into a series with `series new`. Revisions archive prior versions to `archive/`, bump the version, and append a row to `## Change Log`.

## 3. Talking to your agent

No need to memorize commands — speak plainly:

- "What is Maya currently working on?" → checks collisions, then reads her record
- "List all active projects and statuses" → reads `projects/INDEX.md`
- "Add a new PhD student starting 2026-09" → appends a row from the template
- "When is the centrifuge next due?" → checks ledger dates
- "Turn our discussion into a versioned group Protocol" → drafts, names, and files it
- "Open the Lab Ops dashboard" → opens the offline read-only Dashboard in supported plugin hosts (persistent sidebar/panel on Google Antigravity and DSH; MCP Apps in Codex; in-chat only on WorkBuddy due to host limits; or `python mcp/lab_ops_mcp.py --serve --open` anywhere). Follows `lab.config.json["language"]` (override inside **Scope / Settings**).

## 4. Monthly / annual audit

```bash
python scripts/lab_check.py          # once a month is plenty
python scripts/lab_check.py --json   # for scheduled jobs
```

It checks all five record books in one read-only pass: roster years and graduations, project index vs. folders, stale pending ideas, due equipment dates, and Group Protocol / series consistency. Exit code `1` means items need attention.

## 5. Three common pitfalls

1. **Never compute years by hand.** Crossing the entry month shifts every cohort; always recompute from `Enrolled`.
2. **Never delete rows.** Graduation, project closure, and retirement are archival transfers.
3. **Never create empty project folders.** Raw ideas stay in `ideas/IDEAS.md` until all four promotion criteria hold.

## 6. Troubleshooting

| Symptom | Check first |
| --- | --- |
| Config not found | Are you inside the lab root? Check the `Source` line or set `LAB_CONFIG` |
| Missing `## Roster` warning | Restore the H2 heading so table lookup stays scoped |
| Archived the wrong project | Restore `INDEX.md.bak-<timestamp>` and move the folder back from `_archive/` |
| Numbers look wrong | Check `Source` to verify it points to the right lab |
| Change rules or language | Edit `lab.config.json`: `academic`, `collaboration.mode`, `paths`, `language` (`en` / `zh`) |

Run `python tests/smoke.py` (69 cases) after editing any script.
