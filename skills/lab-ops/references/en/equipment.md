# Equipment Ledger & Interval Rules (`equipment/EQUIPMENT.md`)

- Track every instrument in `## Ledger` with ID, Name, Category, Model / Config, Location, Owner, Status (`In Use` / `In Repair` / `Idle` / `Retired`), Purchased, Warranty Until, Asset ID, `Next <Type>` columns, and Notes.
- Any column starting with `Next ` (e.g., `Next Calibration`, `Next Maintenance`, `Next Inspection`) is checked automatically for due dates.
- Pair it with a matching `Last <Type>` column so `lab_equip.py --audit` catches reversed dates and unusual intervals.
- Run `python scripts/lab_equip.py --name "Confocal Microscope" --lang en` for an advisory starting interval from `assets/equipment-defaults.json`. User values always take precedence.
- Retired equipment stays in the ledger with status `Retired` (excluded from due-date alerts).
