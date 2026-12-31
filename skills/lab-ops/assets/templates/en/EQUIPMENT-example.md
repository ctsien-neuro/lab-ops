# Equipment Ledger (Example)

This is an **example file** showing how to record diverse instrument types. Do not use it as your live ledger; `lab_init.py` does not copy it automatically.

| ID | Name | Category | Model / Config | Location | Owner | Status | Purchased | Warranty Until | Next Calibration | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EQ-001 | Upright Fluorescence Microscope | Imaging | Nikon Ni-U, DAPI/FITC/TRITC, LED | Microscopy Rm | Alex | In Use | 2021-03 | 2026-03 | 2027-04 | Mercury lamp upgraded to LED in 2025-06 |
| EQ-002 | Cryostat | Sectioning | Leica CM1950 | Sample Prep | Sam | In Use | 2022-09 | 2027-09 | 2027-01 | Blades stored in Cabinet 2 |
| EQ-003 | Refrigerated Microcentrifuge | Centrifuge | Eppendorf 5424R, 24x1.5 mL | Molecular Rm | Jordan | In Use | 2020-05 | 2025-05 | — | Next Maintenance 2027-03 (rotor check semi-annually) |
| EQ-004 | Behavior Tracking Rig | Behavior | EthoVision XT + 4 open fields | Behavior Rm | Taylor | In Use | 2023-04 | 2026-04 | 2026-12 | Camera calibration; stimulus checked quarterly |
| EQ-005 | -80 C Ultra-Low Freezer | Cold Storage | DW-HL388 | Sample Prep | Sam | In Repair | 2019-11 | 2024-11 | — | Compressor noise reported 2026-11-20 |
| EQ-006 | Analytical Balance | Analysis | Mettler ME204, 0.1 mg | Molecular Rm | Jordan | In Use | 2021-06 | 2026-06 | 2027-06 | Annual metrology certificate |
| PC-01 | Compute Workstation | Compute | Dual Xeon / 256 GB ECC / 2x GPU | Server Rack | — | In Use | 2023-05 | 2026-05 | — | No periodic calibration; dust cleaning as needed |

Notes:

- Keep `Next <Type>` column names consistent within a category; scripts detect every column starting with `Next `.
- Add multiple columns when an instrument tracks two schedules (e.g., `Next Calibration` + `Next Maintenance`).
- Write `—` for compute nodes or equipment without fixed calibration cycles.
