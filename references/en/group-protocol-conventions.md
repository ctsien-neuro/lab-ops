# Group Protocol Naming, Metadata & Series Conventions

- **Folder & filename**: each active Protocol lives in its own identically named folder: `protocols/<optional-series>/02-protocol-<slug>/02-protocol-<slug>.md` (Chinese: `02-协议-<主题>`).
- **Seven required metadata fields** (`| Field | Value |`): `Version`, `Date`, `Status` (`Active` / `Archived`), `Location` (backtick-wrapped relative path), `Scope`, `Example`, and `One-Line Standard`.
- **Change Log**: 4-column Markdown table under `## Change Log` (`| Version | Date | Changes | Rationale |`). Last row must match header `Version` and `Date`.
- **Archival**: `revise` moves the superseded `.md` (and matching `.docx`/`.pdf` exports if present) into `archive/<stem>-<old-date>-<old-version>.md` with `Status: Archived`. Never delete prior versions.
- **Protocol Series**: place related Protocols inside a shared subfolder and add `00-series-<series>.md` (Chinese: `00-说明-<series>.md`). Ordering precedence: series guide table > metadata `Order` > filename numeric prefix > name. `>=2` Protocols without a series guide produce a non-blocking warning; unlisted members warn; ghost references error.
