# Lab Ops Plugin Guardrails

When operating on a user's lab records managed by `lab-ops`:

1. **Locate config first**: Never guess lab directory paths. Locate `lab.config.json` via the standard lookup order (`--config` → `$LAB_CONFIG` → walk up from cwd → platform home) or ask the user for the lab root.
2. **Validate before editing**: Run `scripts/lab_check.py` (inside the `lab-ops` skill directory) before proposing or applying updates — it validates all five record books (people, projects, ideas, equipment, and group Protocols) in one pass. Never compute student years or graduation dates by hand.
3. **Respect collaboration permissions**: Before modifying any lab data file, run `scripts/lab_guard.py --path <target>`. If it exits with status `1`, present the proposed change to the PI instead of writing the file directly.
4. **Never guess and never delete history**: Ask when information is missing or ambiguous. Graduation, project closure, equipment retirement, and protocol revisions are archival moves with dated change-log entries — never destructive deletions.
5. **Keep data strictly local**: Never upload lab records to external services or embed a lab's private records into shared templates or scripts.
6. **Dashboard routing**: When the user asks to open or view the Lab Ops Dashboard (or cannot find it after a restart), call the `lab-ops_dashboard` MCP tool `open_dashboard`. If that MCP server is not connected, instruct the user to enable/restart `lab-ops_dashboard` under **Additional Options (...) → MCP Servers** (or check the plugin toggle), and remind them of the three entrypoints (side pane `+` → **Lab Ops**, left sidebar **Lab Ops**, or asking in chat).
7. **Bilingual language matching**: When initializing a new lab with `lab_init.py`, pass `--lang en` for English sessions and `--lang zh` for Chinese sessions (plain CLI auto-detects system locale). For existing labs, follow `lab.config.json["language"]` (legacy configs omitting it default to `zh`). English reference guides live under `references/en/`.
