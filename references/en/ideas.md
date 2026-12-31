# Idea Inbox & Promotion Criteria (`ideas/IDEAS.md`)

Raw ideas stay in `IDEAS.md` until **all four** promotion criteria hold:

1. A clear one-sentence question.
2. A falsifiable hypothesis (explicitly stating what outcome would refute it).
3. At least one piece of evidence (literature or pilot data) or a clearly defined gap.
4. PI approval.

Workflow:

- Capture quickly with date, source, idea, and status (`Pending`).
- When `Pending` items exceed 90 days, `lab_check.py` flags them for batch triage: promote, merge, or drop.
- Promoting: set status to `Promoted`, link the folder in `Notes`, run `lab_init.py --new-project`, and add a row to `projects/INDEX.md`.
- Dropping: set status to `Dropped` and keep one concise reason in `Notes` (never delete history).
