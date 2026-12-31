# Projects & Archival Rules (`projects/`)

- `projects/INDEX.md` is the master overview with `## Active Projects` and `## Completed Projects`.
- Each project lives in `projects/<lead>/<slug>/` containing:
  - `00-proposal.md` (PI-owned direction in `file` mode)
  - `01-record.md` (progress log maintained by lead student)
  - `02-protocol-*.md` (project-specific protocols drafted by students, reviewed by PI)
  - `03-records/` and `archive/`
- Always locate folders via the `Folder` column in `INDEX.md` (it may be a shorter slug than the full title).
- Create new projects via `python scripts/lab_init.py --new-project <lead>/<slug> --lang en`.
- Close completed projects via `python scripts/lab_archive.py --project <lead>/<slug> --date YYYY-MM --output "..."` (preview by default; pass `--apply` after review). It backs up `INDEX.md`, moves the folder into `projects/_archive/`, and updates both tables.
