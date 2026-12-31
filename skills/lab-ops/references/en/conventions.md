# Shared Conventions & Customization Boundaries

All five record books (`people · projects · ideas · equipment · group protocols`) share one local lab root directory configured by `lab.config.json`. Markdown files are the single source of truth; scripts are read-only validators.

## What You Can Customize (`lab.config.json`)

- `language`: `"en"` or `"zh"` (legacy configs omitting it default to `"zh"`).
- `academic`: `duration_years`, `phd_years`, `entry_month`, `graduation_month`.
- `roles` and `default_role`: add custom tracks (e.g., direct PhD with `years: 5`), or non-student roles (`student: false`).
- `vocabularies`: rename `project_status`, `idea`, and `equipment` status labels.
- `paths`: point to existing files (relative to `root` or absolute). `paths.group_standards` defaults to `protocols/`.
- `collaboration.mode`: `open` (default), `file`, `field`, or `pi-only`.

## What Not to Break

- Keep the core H2 section headings (`## Roster`, `## Alumni`, `## Ideas`, `## Ledger`, `## Active Projects`, `## Completed Projects`, `## Change Log`) so table parsers stay scoped.
- Keep existing column names intact; add extra columns to the right if needed.
- Use `YYYY-MM` for roster/equipment monthly tracking and `YYYY-MM-DD` for Change Log entries and Protocols.
- Never delete history — graduation, project closure, retirement, and protocol revisions are archival moves with Change Log entries.
