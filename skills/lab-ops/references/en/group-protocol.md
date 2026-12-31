# Group Protocols (Fifth Pillar: Overview & Commands)

Group Protocols live under `paths.group_standards` (default `protocols/`) and are equal in status to People, Projects, Ideas, and Equipment.

In `collaboration.mode = "file"`, `lab_guard.py` requires PI confirmation (exit code `1`) before modifying any Group Protocol, whereas project-level `02-protocol-*.md` files remain student-draftable (exit code `0`, PI review before finalizing).

## Common Commands

```bash
# Create a new English Group Protocol
python scripts/lab_protocol.py new --category paper-writing --name abstract --title "Abstract Drafting" --lang en

# Revise an active Protocol (archives previous version into archive/ automatically)
python scripts/lab_protocol.py revise protocols/paper-writing/02-protocol-abstract/02-protocol-abstract.md \
  --level minor --change "Tighten word count" --why "Journal limit"

# Convert legacy bullet Change Log to 4-column table (preview by default)
python scripts/lab_protocol.py migrate <path-to-protocol.md> [--apply]

# Manage a Protocol Series and its index guide (00-series-<name>.md)
python scripts/lab_protocol.py series new --name paper-writing --title "Paper Writing Series" --lang en
python scripts/lab_protocol.py series list

# Validate and list all active Protocols
python scripts/lab_protocol.py check
python scripts/lab_protocol.py list
```
