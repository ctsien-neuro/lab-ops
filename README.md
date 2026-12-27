# lab-ops

**English** | [简体中文](README.zh-CN.md)

**GitHub:** <https://github.com/ctsien-neuro/lab-ops> · **Author:** Cheng Qian · ORCID: 0000-0001-7573-3717

Lab records in plain Markdown: **people · projects · ideas · equipment**, plus a set of read-only validation scripts.

Built for PIs. Data stays on your own computer — no network, no database, no LLM calls. If something looks wrong, open the file in Notepad and fix it.

Built-in **group-protocol submodule**: manage lab-wide standard Protocols under `实验资源/组内标准/` — turn a just-finished discussion into a Protocol, name it, file it, and revise it with version history. No separate install; see `references/group-protocol.md`.

## What it does

| Module | What it records | What it checks |
| --- | --- | --- |
| People | Current members, alumni register | Recomputes years in program from the entry date; flags students who are due to graduate but not yet moved to the alumni register |
| Projects | One index + one folder per project (proposal / project file / protocols / records / archive) | Index ↔ folder consistency; stale project files |
| Ideas | Idea inbox; a thought is promoted to a project only when all four conditions are met | Pending ideas older than 90 days |
| Equipment | Master ledger + optional per-instrument files | Due dates in every "next…" column; reversed dates |
| Group Protocols | Lab-wide Protocols under `实验资源/组内标准/` (fixed template, naming, archive, versioning) | Folder/file name match; seven metadata fields; version/date/change-log consistency |

## Group Protocols (group-protocol submodule)

After a discussion settles, just say:

> Turn the discussion above into a Protocol and file it.

The agent writes it in the fixed template, names it, and stores it under `实验资源/组内标准/`. On revision, the old version moves to `归档/`, the version number is bumped, and a change-log row is appended. Rules: `references/group-protocol.md`. Commands: `scripts/lab_protocol.py` (`new` / `revise` / `check` / `list`).

## What it does not do

- It does not make decisions for you. It keeps records; it doesn't manage people.
- No network, no LLM API calls, no data uploads.
- It never edits files on its own. Every write is explicitly requested by you (or your agent); archiving is preview-only by default.

## Install

Repository: <https://github.com/ctsien-neuro/lab-ops> (the Releases page has `lab-ops-v1.0-public.zip`; `git clone` works too).

Put the `lab-ops/` folder in your agent's skills directory:

- DeepSeek Harness: `~/.dsh/skills/lab-ops/`
- Claude Code: `~/.claude/skills/lab-ops/`

Requires Python 3.8+ only; no third-party dependencies. You can also run the scripts without an agent.

## Get started

```bash
python scripts/lab_init.py --root ~/lab --collab open
python scripts/lab_check.py
```

Read `QUICKSTART.md` first (one page for PIs; the detailed in-repo docs are currently in Chinese). For installation and adopting an existing folder, see `INSTALL.md`.

## Repository layout

```
SKILL.md            agent-facing routing and general rules
QUICKSTART.md       one-page hands-on guide for PIs
INSTALL.md          install / adopt / upgrade / pre-release checks
references/         detailed rules for the seven modules (incl. group-protocol), and what may or may not be changed
scripts/            init / check / roster / equip / archive / guard / lab_protocol
tests/              smoke.py (38 cases, covers all features incl. the group-protocol submodule),
                    preflight.py (pre-release check), desensitize.py (privacy scan)
assets/templates/   empty templates, project folder skeleton, group-protocol template
```

## Customization

`lab.config.json` is the single entry point: program length and roles (Master's / PhD / direct PhD / postdoc), status vocabularies, file paths, write-permission mode. See "what may and may not be changed" in `references/conventions.md`.

## Feedback

Questions, suggestions, feature requests: chengtsien@gmail.com, or open a GitHub Issue on this repository.

## Citation

See `CITATION.cff` in this repository (GitHub's **Cite this repository** button reads it automatically).

## License

MIT. Use, modify, and redistribute freely; keep the copyright and license notice.

**Other languages:** [简体中文](README.zh-CN.md)
