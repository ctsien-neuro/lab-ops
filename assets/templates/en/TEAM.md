# Lab Member Roster

Last Updated: {{DATE}}

## Roster

| Name | Romanized | Initials | Surname | Role | Enrolled | Program | Year ({{YYYY_MM}}) | Expected Grad |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | — | — | — | — |

Set `Role` to `Master's`, `PhD`, `Postdoc`, or `Other` (blank defaults to `Master's`). `Master's` tracks `duration_years` (e.g., `M1`, `M2`, ...); `PhD` tracks `phd_years` (e.g., `PhD 1`, `PhD 2`, ...). `Postdoc` and `Other` do not track program years or automatic graduation dates.

Leave `Program` blank (or `—`) to use the default duration for the role. Write an integer override for combined or extended programs (e.g., `5` for a combined MSc-PhD or `4` for a 1-year extension) and update `Expected Grad` to match — scripts validate both.

`Year` is a snapshot only. Formula: academic year starts in month {{ENTRY_MONTH}}; `year = current academic year - entry academic year + 1`. Always recompute from `Enrolled` rather than trusting a stale table value.

## Naming & Disambiguation

- Members may be referenced by full name, initials, or surname.
- When two people share a surname or initials, ask the user to clarify instead of guessing or writing assumptions into the roster.
- Known collisions: (None)

## Annual Cycle

- Month {{GRAD_MONTH}}: review graduating students and, once confirmed, move them to `ALUMNI.md` (archival move, never deletion).
- Month {{ENTRY_MONTH}}: increment program years for continuing students and add incoming cohorts.
- Keep `ALUMNI.md` permanent; write `TBD` when a destination is not yet confirmed. Search both files when resolving a name.
- After any edit, update `Last Updated` and append one row to `## Change Log`.

## Change Log

- {{DATE}} Initialized roster.
