# Recurring Audit Schedules

Set up two lightweight recurring checks after initializing a lab. Both start by running read-only scripts and end by asking the PI to confirm — never auto-edit records.

## 1. Graduation Review (Annual — June)

- Schedule: `0 9 1 6 *` (June 1, 09:00) or rrule `FREQ=YEARLY;BYMONTH=6;BYMONTHDAY=1`
- Prompt:

> Run `python scripts/roster.py --config <lab.config.json> --lang en` and list every student due to graduate within 6 months or past due. Do not modify any file — ask me to confirm each graduation date and destination before transferring rows from `TEAM.md` to `ALUMNI.md`.

## 2. Equipment & Lab Health Check (Monthly — 1st)

- Schedule: `0 9 1 * *` (1st of each month, 09:00) or rrule `FREQ=MONTHLY;BYMONTHDAY=1`
- Prompt:

> Run `python scripts/lab_check.py --config <lab.config.json> --lang en` and summarize blocking issues and non-blocking notes across all five record books (people, projects, ideas, equipment, and group Protocols). Wait for my confirmation before applying any edit.
