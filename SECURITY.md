# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| `v2.1.x` | Yes |
| `v2.0.x` | Security fixes via upgrade to `v2.1.x` |
| `< v2.0` | No (upgrade to `v2.1.x`) |

## Security Architecture

`lab-ops` is designed to be **local-first, offline, and zero-dependency**:

- **Pure Python 3.8+ standard library** for all core scripts (`skills/lab-ops/scripts/`) and the read-only Dashboard MCP server (`mcp/lab_ops_mcp.py`).
- **Zero external network calls & zero telemetry**: the single-file offline Dashboard (`mcp/dashboard.html`) contains no external URLs, CDNs, or remote scripts.
- **Read-only local dashboard**: `mcp/lab_ops_mcp.py --serve` binds strictly to `127.0.0.1` and rejects non-`GET` methods with HTTP `405`. The DSH Cordis adapter (`platforms/dsh/lib/index.js`) enforces the host's `/api` trust fence (or strict loopback) and read-only `GET` handlers.
- **Write-permission guard**: `lab_guard.py` enforces the lab's configured collaboration mode (`open`, `file`, `field`, or `pi-only`) before modifying record files.
- **Release safety gates**: automated privacy scanning (`tests/desensitize.py`) and strict allowlist packaging (`tests/preflight.py` / `tests/pack_dist.py`) run before every public release.

## Reporting a Vulnerability

If you discover a security issue or privacy leak risk, please report it privately via **GitHub Security Advisories**:

- https://github.com/ctsien-neuro/lab-ops/security/advisories/new

For non-sensitive bugs or hardening suggestions, open a GitHub Issue:

- https://github.com/ctsien-neuro/lab-ops/issues

Please avoid attaching real personal data, lab records, credentials, or private paths in any report.
