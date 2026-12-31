# People & Graduation Rules (`TEAM.md` / `ALUMNI.md`)

- `TEAM.md` tracks active members; `ALUMNI.md` permanently archives graduates.
- Always recompute student years via `scripts/roster.py` or `scripts/lab_check.py` using `Enrolled` and `academic.entry_month` — never by hand.
- `Master's` defaults to `duration_years` (`M1`, `M2`, ...); `PhD` defaults to `phd_years` (`PhD 1`, `PhD 2`, ...); `Postdoc` and `Other` do not track years or expected graduation dates.
- Use the `Program` column to override individual durations (e.g., `5` for combined MSc-PhD, `4` for an extension) and update `Expected Grad` to match.
- Disambiguation: always check both `TEAM.md` and `ALUMNI.md` when resolving initials or surnames. If two people collide, ask the user before acting.
- Graduation is a transfer, never a deletion: confirm graduation date and destination (`TBD` if unknown), remove from `TEAM.md`, add to `ALUMNI.md`, update `Last Updated`, and append to both `## Change Log` sections.
