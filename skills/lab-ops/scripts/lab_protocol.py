#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Group Protocols (5th pillar): create, revise/archive, migrate, series, list, and check.

Supports both Chinese (02-协议-*, 00-说明-*, 归档/) and English (02-protocol-*, 00-series-*, archive/)
conventions seamlessly.

    python scripts/lab_protocol.py new    --name 02-protocol-topic --title "Topic Protocol" --lang en
    python scripts/lab_protocol.py revise <path> --level minor|major --change "..." --why "..."
    python scripts/lab_protocol.py migrate <path> [--apply]
    python scripts/lab_protocol.py series new --name paper-writing --lang en
    python scripts/lab_protocol.py check  [file or dir]
    python scripts/lab_protocol.py list
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
from datetime import date
from pathlib import Path

import lab_common as common

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE_ZH = SKILL / "assets" / "templates" / "group-protocol.md"
SERIES_TEMPLATE_ZH = SKILL / "assets" / "templates" / "group-protocol-series.md"
TEMPLATE_EN = SKILL / "assets" / "templates" / "en" / "group-protocol.md"
SERIES_TEMPLATE_EN = SKILL / "assets" / "templates" / "en" / "group-protocol-series.md"

PREFIX_ZH = "02-协议-"
PREFIX_EN = "02-protocol-"
SERIES_PREFIX_ZH = "00-说明-"
SERIES_PREFIX_EN = "00-series-"

PROTOCOL_NAME_RE = re.compile(r"^(\d{1,3})-(?:协议|protocol)-(?:(\d{1,3})-)?(.+)$", re.IGNORECASE)
PROTOCOL_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_])(\d{1,3}-(?:协议|protocol)-[^\s/`\"'|()（）\[\]，,。；;：:<>]+)",
    re.IGNORECASE,
)
ARCHIVED_STEM_RE = re.compile(r"-\d{4}-\d{2}-\d{2}-v\d+(?:\.\d+)?$")

FIELDS_ZH = ("版本", "日期", "文件状态", "维护位置", "适用范围", "关联示例", "一句话标准")
FIELDS_EN = ("Version", "Date", "Status", "Location", "Scope", "Example", "One-Line Standard")

# Canonical field mapping (canonical_en <-> zh)
KEY_ZH_TO_EN = {
    "版本": "Version",
    "日期": "Date",
    "文件状态": "Status",
    "状态": "Status",
    "维护位置": "Location",
    "适用范围": "Scope",
    "关联示例": "Example",
    "一句话标准": "One-Line Standard",
    "一句话定位": "One-Line Summary",
    "序号": "Order",
    "系列": "Series",
}
KEY_EN_TO_ZH = {
    "version": "版本",
    "date": "日期",
    "status": "文件状态",
    "location": "维护位置",
    "scope": "适用范围",
    "example": "关联示例",
    "one-line standard": "一句话标准",
    "one-line summary": "一句话定位",
    "order": "序号",
    "series": "系列",
}

CURRENT_ZH = "现行版"
ARCHIVED_ZH = "已归档"
CURRENT_EN = "Active"
ARCHIVED_EN = "Archived"
CURRENT_VALUES = {CURRENT_ZH, CURRENT_EN, "active"}

ARCHIVE_DIR_ZH = "归档"
ARCHIVE_DIR_EN = "archive"
ARCHIVE_DIRS = {ARCHIVE_DIR_ZH, ARCHIVE_DIR_EN}

VERSION_RE = re.compile(r"v\d+(?:\.\d+)?")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

DEFAULTS_ZH = {
    "english": "（英文标题待补）",
    "scope": "组内通用（具体范围待补）",
    "example": "无",
    "one_line": "**待补：用一句话写清这份 Protocol 的底线。**",
    "usage": "待补：第一次用先读第 2 节一页速查，再按第 4 节标准流程执行。",
}
DEFAULTS_EN = {
    "subtitle": "TBD: short subtitle",
    "scope": "Lab-wide (specify scope)",
    "example": "None",
    "one_line": "TBD: state the non-negotiable standard in one sentence.",
    "usage": "TBD: read Section 2 for the quick reference, then follow Section 4 step by step.",
}


def _in_archive_dir(p: Path) -> bool:
    return any(part.lower() in ARCHIVE_DIRS for part in p.parts)


def _norm_key(key: str) -> str:
    k = key.replace("*", "").strip()
    if k in KEY_ZH_TO_EN:
        return KEY_ZH_TO_EN[k]
    low = k.lower()
    for zh, en in KEY_ZH_TO_EN.items():
        if low == en.lower():
            return en
    return k


def _meta_get(fields: dict[str, str], canonical_en: str, default: str = "") -> str:
    """Lookup a metadata field by canonical English key or its Chinese equivalent."""
    if canonical_en in fields:
        return fields[canonical_en]
    zh_key = KEY_EN_TO_ZH.get(canonical_en.lower())
    if zh_key and zh_key in fields:
        return fields[zh_key]
    low = canonical_en.lower()
    for k, v in fields.items():
        if k.lower() == low:
            return v
    return default


def _detect_doc_lang(text: str, path: Path | None = None) -> str:
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            head = _cells(line)
            if len(head) >= 2:
                c0 = head[0].replace("*", "").strip().lower()
                c1 = head[1].strip().lower()
                if c0 == "field" and c1 in ("value", "content"):
                    return "en"
                if "字段" in c0 and "内容" in c1:
                    return "zh"
    if path is not None:
        low_stem = path.stem.lower()
        if "-protocol-" in low_stem or low_stem.startswith(SERIES_PREFIX_EN):
            return "en"
        if "-协议-" in path.stem or path.stem.startswith(SERIES_PREFIX_ZH):
            return "zh"
    return "zh"


def _resolve_lang(explicit: str | None, config_path: str | None = None) -> str:
    norm = common.normalize_lang(explicit)
    if norm:
        return norm
    if config_path:
        try:
            return common.load_config(config_path)["language"]
        except SystemExit:
            pass
    cfg_file, _ = common.find_config(None)
    if cfg_file is not None and cfg_file.exists():
        try:
            return common.load_config(None)["language"]
        except SystemExit:
            pass
    return "zh"


# --------------------------------------------------------------------------
# Locate group standards directory (reuses lab_common config lookup)
# --------------------------------------------------------------------------
def find_standards(
    explicit: str | None = None,
    config_path: str | None = None,
    lang: str | None = None,
) -> tuple[Path, str, Path | None]:
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_absolute():
            p = Path.cwd() / p
        return p.resolve(), "CLI --standards-dir" if lang == "en" else "命令行 --standards-dir", None
    env = os.environ.get("GROUP_PROTOCOL_DIR")
    if env:
        p = Path(env).expanduser().resolve()
        return p, "$GROUP_PROTOCOL_DIR", None

    if config_path:
        cfg = common.load_config(config_path, lang_override=lang)
        return cfg["paths"]["group_standards"], f"{cfg['config_file']} ({cfg['source']})", cfg["root"]

    cfg_file, _ = common.find_config(None)
    if cfg_file is not None and cfg_file.exists():
        cfg = common.load_config(None, lang_override=lang)
        return cfg["paths"]["group_standards"], f"{cfg['config_file']} ({cfg['source']})", cfg["root"]

    here = Path.cwd().resolve()
    for directory in (here, *here.parents):
        for rel in (Path("protocols"), Path("实验资源") / "组内标准", Path("组内标准")):
            candidate = directory / rel
            if candidate.is_dir():
                label = (
                    f"walked up from cwd: {candidate}"
                    if lang == "en"
                    else f"当前目录向上查找：{candidate}"
                )
                return candidate.resolve(), label, directory

    if lang == "en":
        raise SystemExit(
            "Group Protocols directory not found.\n"
            "Options:\n"
            "  1. Initialize a lab or pass --config <lab.config.json> (uses paths.group_standards)\n"
            "  2. Set GROUP_PROTOCOL_DIR\n"
            "  3. Pass --standards-dir <dir>"
        )
    raise SystemExit(
        "找不到组内标准目录。\n"
        "解决办法（任选其一）：\n"
        "  1. 先初始化实验室或通过 --config 指向 lab.config.json（默认使用 paths.group_standards）\n"
        "  2. 设环境变量 GROUP_PROTOCOL_DIR\n"
        "  3. 命令行加 --standards-dir <目录>"
    )


# --------------------------------------------------------------------------
# Read / edit: metadata table, change log
# --------------------------------------------------------------------------
def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _is_sep(line: str) -> bool:
    s = line.strip()
    if not s.startswith("|"):
        return False
    body = s.replace("|", "").replace("-", "").replace(":", "").replace(" ", "")
    return body == "" and "-" in s


def _meta_block(lines: list[str]):
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        head = _cells(line)
        if len(head) >= 2:
            c0 = head[0].replace("*", "").strip().lower()
            c1 = head[1].strip().lower()
            is_zh = "字段" in c0 and "内容" in c1
            is_en = c0 == "field" and c1 in ("value", "content")
            if is_zh or is_en:
                fields: dict[str, str] = {}
                j = i + 1
                while j < len(lines) and lines[j].lstrip().startswith("|"):
                    if _is_sep(lines[j]):
                        j += 1
                        continue
                    c = _cells(lines[j])
                    if len(c) >= 2:
                        fields[c[0].replace("*", "").strip()] = c[1].strip()
                    j += 1
                return fields, i, j
    return None


def read_meta(text: str) -> dict[str, str]:
    block = _meta_block(text.splitlines())
    return block[0] if block else {}


def _endswith_nl(text: str) -> str:
    return text if text.endswith("\n") else text + "\n"


def set_fields(text: str, updates: dict[str, str]) -> str:
    lines = text.splitlines()
    block = _meta_block(lines)
    if not block:
        raise SystemExit("找不到元数据表（| 字段 | 内容 | 或 | Field | Value |）。")
    fields, start, end = block
    # Map update keys flexibly to whichever language keys exist in this file
    resolved_updates: dict[str, str] = {}
    for uk, uv in updates.items():
        if uk in fields:
            resolved_updates[uk] = uv
            continue
        canon = _norm_key(uk)
        zh_k = KEY_EN_TO_ZH.get(canon.lower())
        matched = None
        for existing in fields:
            if existing == canon or existing.lower() == canon.lower() or (zh_k and existing == zh_k):
                matched = existing
                break
        if matched is None:
            raise SystemExit(f"元数据表缺少字段：{uk}")
        resolved_updates[matched] = uv

    for i in range(start + 1, end):
        if _is_sep(lines[i]):
            continue
        c = _cells(lines[i])
        key = c[0].replace("*", "").strip()
        if key in resolved_updates:
            lines[i] = f"| {key} | {resolved_updates[key]} |"
    return _endswith_nl("\n".join(lines))


def _changelog_heading(lines: list[str]) -> int | None:
    for i, line in enumerate(lines):
        s = line.strip()
        if re.match(r"^##\s+(?:\d+[.、]\s*)?(?:变更记录|Change\s+Log)\s*$", s, re.IGNORECASE):
            return i
    return None


def changelog_table(lines: list[str]):
    hi = _changelog_heading(lines)
    if hi is None:
        return None
    i = hi + 1
    while i < len(lines) and not lines[i].startswith("## "):
        if lines[i].lstrip().startswith("|"):
            start = i
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                i += 1
            header = _cells(lines[start])
            low_header = [h.lower() for h in header]
            is_zh = "版本" in header and "日期" in header
            is_en = "version" in low_header and "date" in low_header
            if is_zh or is_en:
                rows = []
                for k in range(start + 1, i):
                    if not _is_sep(lines[k]):
                        rows.append(_cells(lines[k]))
                return header, rows
        else:
            i += 1
    return None


def _clean_cell(value: str) -> str:
    return " ".join(value.split()).replace("|", "\\|").strip()


def append_changelog(text: str, version: str, day: str, change: str, why: str) -> str:
    lines = text.splitlines()
    hi = _changelog_heading(lines)
    if hi is None:
        raise SystemExit("找不到「## 变更记录」/ '## Change Log' 小节。")
    doc_lang = _detect_doc_lang(text)
    table = changelog_table(lines)
    if table is None:
        end = hi + 1
        while end < len(lines) and not lines[end].startswith("## "):
            end += 1
        while end > hi + 1 and not lines[end - 1].strip():
            end -= 1
        bullet = (
            f"- **{day}** {version}: {change}. Rationale: {why}"
            if doc_lang == "en"
            else f"- **{day}** {version}：{change}。为什么：{why}"
        )
        lines.insert(end, bullet)
        return _endswith_nl("\n".join(lines))

    header, rows = table
    if len(header) < 4:
        raise SystemExit(
            "Change Log table requires 4 columns: Version | Date | Changes | Rationale."
            if doc_lang == "en"
            else "变更记录表头需要 4 列：版本 | 日期 | 改了什么 | 为什么。"
        )
    if version in {r[0].strip() for r in rows if r}:
        raise SystemExit(
            f"{version} already exists in Change Log."
            if doc_lang == "en"
            else f"变更记录里已有 {version}，不要重复。"
        )

    hi2 = hi + 1
    last = hi
    while hi2 < len(lines) and not lines[hi2].startswith("## "):
        if lines[hi2].lstrip().startswith("|"):
            last = hi2
        hi2 += 1
    row = f"| {version} | {day} | {_clean_cell(change)} | {_clean_cell(why)} |"
    lines.insert(last + 1, row)
    return _endswith_nl("\n".join(lines))


def changelog_has_version(text: str, version: str, day: str) -> bool | None:
    table = changelog_table(text.splitlines())
    if table is None:
        return None
    _, rows = table
    if not rows:
        return False
    last = rows[-1]
    return len(last) >= 2 and last[0].strip() == version and last[1].strip() == day


def _parse_legacy_bullet(body: str) -> tuple[str, str, str, str]:
    text = body.strip()
    version = ""
    day = ""

    dm = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if dm:
        day = dm.group(1)
        text = (text[:dm.start()] + " " + text[dm.end():]).strip()

    vm = re.search(r"(?<![A-Za-z0-9])(v\d+(?:\.\d+)?)(?![A-Za-z0-9.])", text)
    if vm:
        version = vm.group(1)
        text = (text[:vm.start()] + " " + text[vm.end():]).strip()

    text = text.replace("**", "").strip()
    text = re.sub(r"^[\s:：\-—·，,、()（）\[\]]+", "", text)
    text = re.sub(r"[\s()（）\[\]]+$", "", text)

    why = "—"
    wm = re.search(r"[。；;\.\s]*(?:为什么|原因|Rationale|Why|Reason)\s*[:：]\s*(.+)$", text, re.IGNORECASE)
    if wm:
        why = _clean_cell(wm.group(1).strip().rstrip("。.")) or "—"
        text = text[:wm.start()].strip()

    change = _clean_cell(text.strip().strip(":：-—·，,、。.").strip()) or "—"
    return version or "—", day or "—", change, why


def parse_legacy_changelog(
    lines: list[str],
    header_version: str = "",
    header_date: str = "",
) -> tuple[int, int, list[tuple[str, str, str, str]]]:
    hi = _changelog_heading(lines)
    if hi is None:
        raise SystemExit("找不到「## 变更记录」/ '## Change Log' 小节。")

    end_sec = hi + 1
    while end_sec < len(lines) and not lines[end_sec].startswith("## "):
        end_sec += 1

    first_bullet: int | None = None
    last_bullet: int | None = None
    rows: list[tuple[str, str, str, str]] = []
    for i in range(hi + 1, end_sec):
        m = re.match(r"^\s*[-*]\s+(.*)$", lines[i])
        if m:
            if first_bullet is None:
                first_bullet = i
            last_bullet = i
            rows.append(_parse_legacy_bullet(m.group(1)))

    if first_bullet is None or last_bullet is None or not rows:
        raise SystemExit("变更记录 / Change Log 下没有找到可转换的列表项。")

    lv, ld, lc, lw = rows[-1]
    if (not lv or lv == "—") and header_version and VERSION_RE.fullmatch(header_version.strip()):
        lv = header_version.strip()
    if (not ld or ld == "—") and header_date and DATE_RE.fullmatch(header_date.strip()):
        ld = header_date.strip()
    rows[-1] = (lv, ld, lc, lw)

    return first_bullet, last_bullet + 1, rows


def migrate_changelog_text(text: str) -> tuple[str, list[tuple[str, str, str, str]], bool]:
    lines = text.splitlines()
    hi = _changelog_heading(lines)
    if hi is None:
        raise SystemExit("找不到「## 变更记录」/ '## Change Log' 小节。")
    if changelog_table(lines) is not None:
        return _endswith_nl("\n".join(lines)), [], False

    meta = read_meta(text)
    doc_lang = _detect_doc_lang(text)
    start, stop, rows = parse_legacy_changelog(
        lines,
        header_version=_meta_get(meta, "Version"),
        header_date=_meta_get(meta, "Date"),
    )
    head_row = (
        "| Version | Date | Changes | Rationale |"
        if doc_lang == "en"
        else "| 版本 | 日期 | 改了什么 | 为什么 |"
    )
    table_lines = [
        head_row,
        "| --- | --- | --- | --- |",
        *(f"| {v} | {d} | {c} | {w} |" for v, d, c, w in rows),
    ]
    new_lines = lines[:start] + table_lines + lines[stop:]
    return _endswith_nl("\n".join(new_lines)), rows, True


# --------------------------------------------------------------------------
# Version helpers
# --------------------------------------------------------------------------
def parse_version(v: str) -> tuple[int, int | None]:
    m = re.fullmatch(r"v(\d+)(?:\.(\d+))?", v.strip())
    if not m:
        raise SystemExit(f"Invalid version format: {v} (expected v1 / v1.1 / v2.0)")
    return int(m.group(1)), (int(m.group(2)) if m.group(2) is not None else None)


def bump_version(v: str, level: str) -> str:
    major, minor = parse_version(v)
    if level == "major":
        return f"v{major + 1}.0"
    return f"v{major}.{1 if minor is None else minor + 1}"


# --------------------------------------------------------------------------
# new
# --------------------------------------------------------------------------
def _location_for(folder: Path, standards: Path, lab_root: Path | None = None) -> str:
    candidates: list[Path] = []
    if lab_root is not None:
        candidates.append(lab_root.resolve())
    if standards.name == "组内标准" and standards.parent.name == "实验资源":
        candidates.append(standards.parent.parent.resolve())
    candidates.append(standards.parent.resolve())

    resolved_folder = folder.resolve()
    for base in candidates:
        try:
            rel = resolved_folder.relative_to(base)
            return rel.as_posix().rstrip("/") + "/"
        except ValueError:
            continue
    return resolved_folder.as_posix().rstrip("/") + "/"


def _safe_name(name: str) -> str:
    if any(ch in name for ch in '/\\:*?"<>|'):
        raise SystemExit(f"Invalid characters in name: {name}")
    if not name.strip():
        raise SystemExit("--name cannot be empty.")
    return name.strip()


def cmd_new(args) -> int:
    lang = _resolve_lang(getattr(args, "lang", None), getattr(args, "config", None))
    is_en = lang == "en"
    standards, _source, lab_root = find_standards(args.standards_dir, getattr(args, "config", None), lang=lang)
    name = _safe_name(args.name)
    if not PROTOCOL_NAME_RE.match(name):
        name = (PREFIX_EN if is_en else PREFIX_ZH) + name

    if args.category and any(part in ("", ".", "..") for part in re.split(r"[\\/]+", args.category.strip("/\\"))):
        raise SystemExit("Invalid --category." if is_en else "--category 不合法。")
    folder = standards
    if args.category:
        parts = [p for p in re.split(r"[\\/]+", args.category.strip("/\\")) if p]
        folder = standards.joinpath(*parts)
    protocol_dir = folder / name
    target = protocol_dir / f"{name}.md"

    same_name = [p for p in standards.rglob(name) if p.is_dir()] if standards.is_dir() else []
    if protocol_dir.exists() or same_name:
        where = protocol_dir if protocol_dir.exists() else same_name[0]
        raise SystemExit(
            f"Protocol already exists: {where}\nUse 'revise' to update versions."
            if is_en
            else f"已存在同名 Protocol：{where}\n这不是新建；要改版本请用 revise。"
        )
    tpl_path = TEMPLATE_EN if is_en else TEMPLATE_ZH
    if not tpl_path.exists():
        raise SystemExit(f"Template missing: {tpl_path}")

    day = args.date or date.today().isoformat()
    if not DATE_RE.fullmatch(day):
        raise SystemExit("--date must use YYYY-MM-DD." if is_en else "--date 需要 YYYY-MM-DD 形式。")

    title = args.title.strip()
    if not title.endswith("Protocol"):
        title = title + " Protocol"

    version = args.version or "v1"
    parse_version(version)

    location = _location_for(protocol_dir, standards, lab_root)
    text = tpl_path.read_text(encoding="utf-8")
    if is_en:
        mapping = {
            "{{TITLE}}": title,
            "{{SUBTITLE}}": args.english or DEFAULTS_EN["subtitle"],
            "{{VERSION}}": version,
            "{{DATE}}": day,
            "{{STATUS}}": CURRENT_EN,
            "{{LOCATION}}": location,
            "{{SCOPE}}": args.scope or DEFAULTS_EN["scope"],
            "{{EXAMPLE}}": args.example or DEFAULTS_EN["example"],
            "{{ONE_LINE}}": (args.one_line or DEFAULTS_EN["one_line"]).replace("**", "").strip(),
            "{{USAGE}}": args.usage or DEFAULTS_EN["usage"],
            "{{PURPOSE}}": "TBD: what problem does this Protocol solve and who uses it?",
            "{{NOT_APPLICABLE}}": "TBD: scenarios explicitly out of scope.",
            "{{QUICK_REFERENCE}}": "TBD: a compact table or 3-7 bullets for quick onboarding.",
            "{{PRINCIPLES}}": "TBD: non-negotiable rules and preconditions.",
            "{{WORKFLOW}}": "TBD: step-by-step workflow (Step 0 …) with inputs, actions, outputs, and pass criteria.",
            "{{DETAILS}}": "TBD: key parameters, edge cases, and decision rules.",
            "{{CHECKLIST}}": "TBD: actionable pre-delivery checklist items.",
            "{{MISTAKES}}": "TBD: common pitfalls and prohibited shortcuts.",
            "{{REFERENCES}}": "TBD: sources and links (or `None`).",
            "{{CHANGE}}": args.change or "Initial draft",
            "{{WHY}}": args.why or "First release",
        }
    else:
        mapping = {
            "{{TITLE}}": title,
            "{{ENGLISH_TITLE}}": args.english or DEFAULTS_ZH["english"],
            "{{VERSION}}": version,
            "{{DATE}}": day,
            "{{STATUS}}": CURRENT_ZH,
            "{{LOCATION}}": location,
            "{{SCOPE}}": args.scope or DEFAULTS_ZH["scope"],
            "{{EXAMPLE}}": args.example or DEFAULTS_ZH["example"],
            "{{ONE_LINE}}": (args.one_line or DEFAULTS_ZH["one_line"]).replace("**", "").strip(),
            "{{USAGE}}": args.usage or DEFAULTS_ZH["usage"],
            "{{PURPOSE}}": "待补：这份 Protocol 要解决什么问题？服务于哪个判断或流程？谁用？",
            "{{NOT_APPLICABLE}}": "待补：哪些场景不适用，或容易和什么混淆？",
            "{{QUICK_REFERENCE}}": "待补：用一张表或 3–7 条，让第一次做的人一分钟知道关键步骤和判断。",
            "{{PRINCIPLES}}": "待补：列出不可让步的原则。",
            "{{WORKFLOW}}": "待补：分步标准流程（Step 0 …），每步写清输入 → 操作 → 输出 → 判据。",
            "{{DETAILS}}": "待补：容易做错的细节、参数、边界条件、决策树。",
            "{{CHECKLIST}}": "待补：可执行的交付前自查清单，逐项可打勾。",
            "{{MISTAKES}}": "待补：常见错误与禁止事项。",
            "{{REFERENCES}}": "待补：依据、来源、入口。没有就写「无」。",
            "{{CHANGE}}": args.change or "初稿",
            "{{WHY}}": args.why or "首次成文",
        }
    for key, value in mapping.items():
        text = text.replace(key, value)

    if getattr(args, "order", None):
        order_val = _clean_cell(str(args.order))
        if order_val:
            if is_en:
                text = text.replace(f"| Version | {version} |\n", f"| Version | {version} |\n| Order | {order_val} |\n", 1)
            else:
                text = text.replace(f"| 版本 | {version} |\n", f"| 版本 | {version} |\n| 序号 | {order_val} |\n", 1)

    if args.dry_run:
        print(f"[dry-run] Would create: {target}" if is_en else f"[dry-run] 会新建：{target}")
        return 0

    protocol_dir.mkdir(parents=True, exist_ok=False)
    target.write_text(text, encoding="utf-8", newline="\n")
    if is_en:
        print(f"Created: {target}")
        print(f"  Version {version} · {day} · {CURRENT_EN}")
        series_doc = find_series_doc(folder) if args.category else None
        if series_doc is not None:
            print(f"  Note: series doc '{series_doc.name}' exists — sync its Protocol table and Change Log.")
        print("  Next: replace 'TBD:' sections and run:")
        print(f'    python "{Path(__file__).resolve()}" check "{target}"')
    else:
        print(f"已新建：{target}")
        print(f"  版本 {version} · {day} · 现行版")
        series_doc = find_series_doc(folder) if args.category else None
        if series_doc is not None:
            print(f"  提示：所在系列已有说明文档「{series_doc.name}」，定稿后请同步更新其第 3 节目录表与变更记录。")
        print("  下一步：把正文里的「待补：」按参考模板写成 Protocol 内容，然后跑：")
        print(f'    python "{Path(__file__).resolve()}" check "{target}"')
    return 0


# --------------------------------------------------------------------------
# revise
# --------------------------------------------------------------------------
def _resolve_protocol_path(value: str, standards: str | None, config_path: str | None = None) -> Path:
    p = Path(value).expanduser()
    if p.is_file():
        return p.resolve()
    if standards or config_path or not p.is_absolute():
        try:
            root, _, _ = find_standards(standards, config_path)
        except SystemExit:
            root = None
        if root:
            candidates = [root / p]
            candidates += list(root.rglob(p.name)) if p.name else []
            for c in candidates:
                if c.is_file():
                    return c.resolve()
    raise SystemExit(f"Protocol file not found / 找不到 Protocol 文件：{value}")


def cmd_revise(args) -> int:
    target = _resolve_protocol_path(args.file, args.standards_dir, getattr(args, "config", None))
    if _in_archive_dir(target):
        raise SystemExit("Archived version cannot be edited directly. Edit the active file in the parent directory.")
    text = target.read_text(encoding="utf-8")
    doc_lang = _detect_doc_lang(text, target)
    is_en = doc_lang == "en"
    fields = read_meta(text)
    req = FIELDS_EN if is_en else FIELDS_ZH
    missing = [f for f in req if not _meta_get(fields, _norm_key(f))]
    if missing:
        raise SystemExit(
            f"Metadata table missing fields: {', '.join(missing)}"
            if is_en
            else f"元数据表缺字段：{', '.join(missing)}"
        )
    old_version = _meta_get(fields, "Version").strip()
    old_day = _meta_get(fields, "Date").strip()
    parse_version(old_version)
    if not DATE_RE.fullmatch(old_day):
        raise SystemExit(f"Invalid previous date: {old_day}" if is_en else f"旧日期格式不对：{old_day}")

    new_version = bump_version(old_version, args.level)
    day = args.date or date.today().isoformat()
    if not DATE_RE.fullmatch(day):
        raise SystemExit("--date must use YYYY-MM-DD." if is_en else "--date 需要 YYYY-MM-DD 形式。")

    archive_name = ARCHIVE_DIR_EN if is_en else ARCHIVE_DIR_ZH
    archive_dir = target.parent / archive_name
    archive_md = archive_dir / f"{target.stem}-{old_day}-{old_version}.md"
    if archive_md.exists():
        raise SystemExit(
            f"Archive file already exists (refusing to overwrite): {archive_md}"
            if is_en
            else f"归档文件已存在，拒绝覆盖：{archive_md}"
        )
    if not args.dry_run:
        archive_dir.mkdir(exist_ok=True)

    archived_text = set_fields(text, {"Status": ARCHIVED_EN} if is_en else {"文件状态": ARCHIVED_ZH})
    current = set_fields(
        text,
        {"Version": new_version, "Date": day, "Status": CURRENT_EN}
        if is_en
        else {"版本": new_version, "日期": day, "文件状态": CURRENT_ZH},
    )
    current = append_changelog(current, new_version, day, args.change, args.why)

    if args.dry_run:
        if is_en:
            print(f"[dry-run] Archive → {archive_md}")
            print(f"[dry-run] Active  → {new_version} · {day}")
        else:
            print(f"[dry-run] 归档 → {archive_md}")
            print(f"[dry-run] 现行版 → {new_version} · {day}")
        return 0

    archive_md.write_text(archived_text, encoding="utf-8", newline="\n")
    target.write_text(current, encoding="utf-8", newline="\n")

    moved = []
    for suffix in (".docx", ".pdf"):
        src = target.with_suffix(suffix)
        if src.exists():
            dst = archive_dir / f"{target.stem}-{old_day}-{old_version}{suffix}"
            if dst.exists():
                raise SystemExit(f"Archive target already exists: {dst}")
            shutil.move(str(src), str(dst))
            moved.append(dst.name)

    if is_en:
        print(f"Revised: {target.name}")
        print(f"  {old_version} → {new_version} ({day})")
        print(f"  Archived previous version: {archive_md}")
        if moved:
            print(f"  Moved prior exports to archive: {', '.join(moved)}")
        print("  Next: update body content, then run check.")
        print("  Change Log entry added:", args.change)
    else:
        print(f"已改版：{target.name}")
        print(f"  {old_version} → {new_version}（{day}）")
        print(f"  旧版归档：{archive_md}")
        if moved:
            print(f"  旧导出已移入归档：{', '.join(moved)}")
            print("  注意：现行目录里已没有这两个旧导出；改完正文后请重新导出新版 docx/pdf。")
        print("  下一步：现在把正文改成新版内容，再跑 check。")
        print("  变更记录已追加一行：", args.change)
    return 0


# --------------------------------------------------------------------------
# Series discovery, ordering, and consistency checks
# --------------------------------------------------------------------------
def protocol_files(root: Path) -> list[Path]:
    return sorted(
        p for p in root.rglob("*.md")
        if PROTOCOL_NAME_RE.match(p.stem) and not _in_archive_dir(p)
    )


def _parse_order_num(val: str) -> tuple[int, ...] | None:
    s = (val or "").strip().lstrip("#").strip()
    if not s or not re.fullmatch(r"\d+(?:\.\d+)*", s):
        return None
    return tuple(int(part) for part in s.split("."))


def _protocol_sort_key(
    p: Path,
    fields: dict[str, str],
    series_order: dict[str, tuple[int, str]],
) -> tuple:
    if p.stem in series_order:
        return (0, series_order[p.stem][0], 0, (), p.stem)
    meta_num = _parse_order_num(_meta_get(fields, "Order"))
    if meta_num is not None:
        return (1, 0, 0, meta_num, p.stem)
    m = PROTOCOL_NAME_RE.match(p.stem)
    if m:
        prefix_num = int(m.group(1))
        sub_num = int(m.group(2)) if m.group(2) is not None else 999999
        return (2, prefix_num, sub_num, (), p.stem)
    return (3, 999999, 999999, (), p.stem)


def find_series_doc(series_dir: Path) -> Path | None:
    if not series_dir.is_dir():
        return None
    docs = sorted(
        p for p in series_dir.glob("00-*.md")
        if p.is_file() and (p.name.startswith(SERIES_PREFIX_ZH) or p.name.lower().startswith(SERIES_PREFIX_EN))
    )
    return docs[0] if docs else None


def _clean_ref_stem(raw: str) -> str | None:
    stem = raw.strip().rstrip("/")
    if stem.endswith(".md"):
        stem = stem[:-3]
    if not stem or not PROTOCOL_NAME_RE.match(stem):
        return None
    if ARCHIVED_STEM_RE.search(stem):
        return None
    if any(tok in stem for tok in ("<", ">", "…", "...")):
        return None
    return stem


def _is_placeholder_ref(stem: str) -> bool:
    return bool(re.search(r"主题[A-Z0-9]$", stem)) or stem.endswith(("-主题", "-示例", "-example", "-topic"))


def parse_series_doc(doc_path: Path, standards_root: Path) -> dict:
    text = doc_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    meta = read_meta(text)
    title = doc_path.stem
    for line in lines:
        if line.startswith("# "):
            title = line[2:].strip()
            break

    ordered_refs: list[dict] = []
    table_refs: list[str] = []
    seen_stems: set[str] = set()
    ref_stems: set[str] = set()

    i = 0
    while i < len(lines):
        if not lines[i].lstrip().startswith("|"):
            i += 1
            continue
        block_start = i
        while i < len(lines) and lines[i].lstrip().startswith("|"):
            i += 1
        block = lines[block_start:i]
        if len(block) < 2:
            continue
        header = _cells(block[0])
        stage_idx = next(
            (idx for idx, h in enumerate(header) if any(k in h.lower() for k in ("阶段", "主题", "stage", "topic"))),
            None,
        )
        num_idx = next(
            (idx for idx, h in enumerate(header) if any(k in h.lower() for k in ("序号", "order")) or h == "#"),
            None,
        )
        for row_line in block[1:]:
            if _is_sep(row_line):
                continue
            cells = _cells(row_line)
            stage_label = cells[stage_idx].strip() if stage_idx is not None and stage_idx < len(cells) else ""
            row_num_str = cells[num_idx].strip() if num_idx is not None and num_idx < len(cells) else ""
            for cell in cells:
                for m in PROTOCOL_REF_RE.finditer(cell):
                    stem = _clean_ref_stem(m.group(1))
                    if not stem or _is_placeholder_ref(stem):
                        continue
                    ref_stems.add(stem)
                    if stem not in seen_stems:
                        seen_stems.add(stem)
                        table_refs.append(stem)
                        ordered_refs.append(
                            {
                                "stem": stem,
                                "order_num": row_num_str or str(len(ordered_refs) + 1),
                                "stage": stage_label if stage_label not in ("—", "-", "待补", "TBD") else "",
                            }
                        )

    in_code = False
    for line in lines:
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or s.startswith("|"):
            continue
        for bt in re.findall(r"`([^`]+)`", line):
            for m in PROTOCOL_REF_RE.finditer(bt):
                stem = _clean_ref_stem(m.group(1))
                if not stem or _is_placeholder_ref(stem):
                    continue
                if "示例" in stem:
                    continue
                ref_stems.add(stem)
                if stem not in seen_stems:
                    seen_stems.add(stem)
                    table_refs.append(stem)
                    ordered_refs.append(
                        {
                            "stem": stem,
                            "order_num": str(len(ordered_refs) + 1),
                            "stage": "",
                        }
                    )

    one_line = (
        _meta_get(meta, "One-Line Summary")
        or _meta_get(meta, "One-Line Standard")
        or "—"
    ).replace("**", "").strip()
    return {
        "path": doc_path,
        "rel": _display(doc_path, standards_root),
        "title": title,
        "meta": meta,
        "version": _meta_get(meta, "Version", "—"),
        "date": _meta_get(meta, "Date", "—"),
        "scope": _meta_get(meta, "Scope", "—"),
        "one_line": one_line,
        "ordered_refs": ordered_refs,
        "table_refs": table_refs,
        "referenced_stems": ref_stems,
    }


def _order_badge_for(
    p: Path,
    fields: dict[str, str],
    series_order: dict[str, tuple[int, str]],
    idx: int,
    in_series: bool,
) -> str:
    if p.stem in series_order:
        return f"#{idx + 1}"
    meta_num = _meta_get(fields, "Order").strip()
    if meta_num and _parse_order_num(meta_num) is not None:
        return meta_num if meta_num.startswith("#") else f"#{meta_num}"
    m = PROTOCOL_NAME_RE.match(p.stem)
    if m and m.group(2) is not None:
        return m.group(2)
    if in_series:
        return f"#{idx + 1}"
    return ""


def discover_series(standards_dir: Path, lang: str = "zh") -> dict:
    is_en = lang == "en"
    if not standards_dir.exists():
        return {"series": [], "standalone": []}

    root_resolved = standards_dir.resolve()
    all_protos = protocol_files(standards_dir)

    standalone_raw: list[tuple[Path, dict[str, str]]] = []
    for p in all_protos:
        if p.parent.parent.resolve() == root_resolved:
            fields = read_meta(p.read_text(encoding="utf-8"))
            standalone_raw.append((p, fields))
    standalone_raw.sort(key=lambda item: _protocol_sort_key(item[0], item[1], {}))
    standalone = [
        {
            "path": p,
            "fields": fields,
            "order_index": i + 1,
            "order_label": _order_badge_for(p, fields, {}, i, False),
            "stage": "",
        }
        for i, (p, fields) in enumerate(standalone_raw)
    ]

    series_list: list[dict] = []
    for d in sorted(standards_dir.iterdir()):
        if not d.is_dir():
            continue
        if d.name.lower() in ARCHIVE_DIRS or d.name.startswith((".", "_")):
            continue
        if PROTOCOL_NAME_RE.match(d.name):
            continue

        doc_path = find_series_doc(d)
        protos = protocol_files(d)
        if doc_path is None and not protos:
            continue

        doc_info = parse_series_doc(doc_path, standards_dir) if doc_path else None
        series_order: dict[str, tuple[int, str]] = {}
        if doc_info:
            for idx, ref in enumerate(doc_info["ordered_refs"]):
                series_order[ref["stem"]] = (idx, ref["stage"])

        proto_meta = [(p, read_meta(p.read_text(encoding="utf-8"))) for p in protos]
        proto_meta.sort(key=lambda item: _protocol_sort_key(item[0], item[1], series_order))

        actual_stems = {p.stem for p, _ in proto_meta}
        errors: list[str] = []
        warnings: list[str] = []
        ghosts: list[str] = []
        unlisted: list[str] = []

        if doc_info:
            for ref in doc_info["table_refs"]:
                if ref not in actual_stems:
                    ghosts.append(ref)
                    errors.append(
                        f"Series '{d.name}' doc references missing Protocol: {ref}"
                        if is_en
                        else f"系列「{d.name}」的说明文档引用了不存在的 Protocol：{ref}"
                    )
            for p, _ in proto_meta:
                if p.stem not in doc_info["referenced_stems"]:
                    unlisted.append(p.stem)
                    warnings.append(
                        f"Series '{d.name}' doc ({doc_info['path'].name}) does not yet list: {p.stem}"
                        if is_en
                        else f"系列「{d.name}」的说明文档（{doc_info['path'].name}）尚未登记：{p.stem}"
                    )
        elif len(proto_meta) >= 2:
            s_prefix = SERIES_PREFIX_EN if is_en else SERIES_PREFIX_ZH
            warnings.append(
                f"Series '{d.name}' has {len(proto_meta)} Protocols — consider adding {s_prefix}{d.name}.md to unify ordering and scope"
                if is_en
                else f"系列「{d.name}」包含 {len(proto_meta)} 份 Protocol，建议新建系列说明文档（{SERIES_PREFIX_ZH}{d.name}.md）统一顺序与边界"
            )

        ordered_items = []
        for i, (p, fields) in enumerate(proto_meta):
            stage = series_order[p.stem][1] if p.stem in series_order else ""
            ordered_items.append(
                {
                    "path": p,
                    "fields": fields,
                    "order_index": i + 1,
                    "order_label": _order_badge_for(p, fields, series_order, i, True),
                    "stage": stage,
                }
            )

        series_list.append(
            {
                "name": d.name,
                "dir": d,
                "doc": doc_info,
                "protocols": ordered_items,
                "unlisted": unlisted,
                "ghosts": ghosts,
                "errors": errors,
                "warnings": warnings,
            }
        )

    return {"series": series_list, "standalone": standalone}


def check_one(p: Path, root: Path, lang: str | None = None) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    text = p.read_text(encoding="utf-8")
    out_lang = common.normalize_lang(lang) or _detect_doc_lang(text, p)
    is_en = out_lang == "en"
    fields = read_meta(text)

    if not PROTOCOL_NAME_RE.match(p.stem):
        errors.append(
            "Filename must match 'NN-protocol-topic' or 'NN-协议-主题'"
            if is_en
            else "文件名需符合「NN-协议-主题」格式（默认 02-协议-主题）"
        )
    if p.parent.name != p.stem:
        errors.append(
            f"Folder name '{p.parent.name}' does not match filename '{p.stem}'"
            if is_en
            else f"所在文件夹名「{p.parent.name}」与文件名「{p.stem}」不一致（按约定必须同名）"
        )

    req_fields = FIELDS_EN if is_en else FIELDS_ZH
    for f in req_fields:
        if not _meta_get(fields, _norm_key(f)):
            errors.append(f"Metadata table missing field: {f}" if is_en else f"元数据表缺字段：{f}")

    if fields:
        v = _meta_get(fields, "Version")
        if not VERSION_RE.fullmatch(v):
            errors.append(f"Invalid version format: {v}" if is_en else f"版本号格式不对：{v}")
        d = _meta_get(fields, "Date")
        if not DATE_RE.fullmatch(d):
            errors.append(f"Invalid date format: {d}" if is_en else f"日期格式不对：{d}")
        st = _meta_get(fields, "Status")
        if st not in CURRENT_VALUES:
            errors.append(
                f"Active Protocol status must be 'Active' or '现行版', got: {st}"
                if is_en
                else f"现行版文件状态应为「现行版」，实际：{st}"
            )
        if "`" not in _meta_get(fields, "Location"):
            warnings.append(
                "Location value is not wrapped in backticks"
                if is_en
                else "维护位置没有用反引号包住"
            )

    leftover = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", text)))
    if leftover:
        errors.append(
            f"Unfilled template placeholder(s): {', '.join(leftover)}"
            if is_en
            else f"还有未填模板占位符：{', '.join(leftover)}"
        )
    if "待补：" in text or "（待补）" in text or "TBD:" in text:
        warnings.append(
            "Contains 'TBD:' placeholder content (replace before finalizing)"
            if is_en
            else "还有「待补」占位内容（交付前应替换；若是有意的「待确认」，可保留）"
        )

    heads = [l.strip() for l in text.splitlines() if l.startswith("## ")]
    if not any(l.startswith("# ") for l in text.splitlines()):
        errors.append("Missing H1 title" if is_en else "缺 H1 标题")

    sec_checks = (
        ("Purpose", r"^##\s+\d+[\.、]?\s*(目的|Purpose)"),
        ("Procedure", r"^##\s+\d+[\.、]?\s*(标准.*流程|标准操作流程|Standard\s+Procedure|Procedure)"),
        ("Checklist", r"^##\s+\d+[\.、]?\s*.*(质量检查|自查|自检|检查清单|Checklist)"),
        ("Pitfalls", r"^##\s+\d+[\.、]?\s*(常见错误|Common\s+Pitfalls|Pitfalls)"),
        ("Change Log", r"^##\s+(\d+[\.、]\s*)?(变更记录|Change\s+Log)"),
    )
    zh_labels = {"Purpose": "目的", "Procedure": "流程", "Checklist": "检查清单", "Pitfalls": "常见错误", "Change Log": "变更记录"}
    for label, pattern in sec_checks:
        if not any(re.match(pattern, h, re.IGNORECASE) for h in heads):
            warnings.append(
                f"Section '{label}' not found (recommended by template)"
                if is_en
                else f"没找到「{zh_labels[label]}」一级小节（模板建议保留）"
            )

    if _changelog_heading(text.splitlines()) is None:
        errors.append("Missing '## Change Log' / '## 变更记录' section" if is_en else "找不到「## 变更记录」小节")
    else:
        table = changelog_table(text.splitlines())
        if table is None:
            warnings.append(
                "Change Log uses legacy bullet format instead of a 4-column table; consider running migrate"
                if is_en
                else "变更记录不是四列表格（旧式写法）；建议按模板改成表"
            )
        else:
            header, _rows = table
            if len(header) < 4:
                errors.append(
                    "Change Log table has fewer than 4 columns"
                    if is_en
                    else "变更记录表头不足 4 列"
                )
            ok_version = changelog_has_version(text, _meta_get(fields, "Version"), _meta_get(fields, "Date"))
            if not ok_version:
                errors.append(
                    "Last Change Log row version/date does not match header metadata"
                    if is_en
                    else "变更记录最后一行的版本/日期与文件头不一致"
                )

    return errors, warnings, fields


def _display(p: Path, root: Path) -> str:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(p)


def audit_standards(standards_dir: Path, lang: str = "zh") -> tuple[list[str], list[str], list[dict]]:
    is_en = lang == "en"
    if not standards_dir.exists():
        return [], [], []
    discovered = discover_series(standards_dir, lang=lang)
    problems: list[str] = []
    tips: list[str] = []
    items: list[dict] = []

    ordered_entries: list[tuple[str, Path]] = []
    for s in discovered["series"]:
        for entry in s["protocols"]:
            ordered_entries.append((s["name"], entry["path"]))
    for entry in discovered["standalone"]:
        ordered_entries.append(("", entry["path"]))

    for series_name, p in ordered_entries:
        rel = _display(p, standards_dir)
        errors, warnings, fields = check_one(p, standards_dir, lang=lang)
        prefix = f"Group Protocol '{rel}': " if is_en else f"组内标准「{rel}」："
        for err in errors:
            problems.append(f"{prefix}{err}")
        for warn in warnings:
            tips.append(f"{prefix}{warn}")
        items.append(
            {
                "series": series_name,
                "path": rel,
                "version": _meta_get(fields, "Version"),
                "date": _meta_get(fields, "Date"),
                "status": _meta_get(fields, "Status"),
            }
        )

    for s in discovered["series"]:
        problems.extend(s["errors"])
        tips.extend(s["warnings"])

    return problems, tips, items


def cmd_check(args) -> int:
    lang = _resolve_lang(getattr(args, "lang", None), getattr(args, "config", None))
    is_en = lang == "en"
    root, _source, _ = find_standards(args.standards_dir, getattr(args, "config", None), lang=lang)
    check_all_series = False
    target_series_name: str | None = None

    if args.target:
        t = Path(args.target).expanduser()
        if not t.exists():
            t = root / args.target
        if t.is_dir():
            files = protocol_files(t)
            if t.resolve() == root.resolve():
                check_all_series = True
            elif t.resolve().parent == root.resolve() and not PROTOCOL_NAME_RE.match(t.name):
                target_series_name = t.name
        elif t.is_file():
            files = [t.resolve()]
        else:
            raise SystemExit(f"Not found: {args.target}" if is_en else f"找不到：{args.target}")
        if not files and not target_series_name:
            print("No Protocol files found." if is_en else "没有找到任何 NN-协议-*.md。")
            return 1
    else:
        check_all_series = True
        files = protocol_files(root) if root.exists() else []
        if not files:
            discovered = discover_series(root, lang=lang) if root.exists() else {"series": []}
            if not discovered["series"]:
                print("0 Protocol(s), 0 error(s)." if is_en else "0 份 Protocol，0 个错误。")
                return 0

    bad = 0
    for p in files:
        errors, warnings, fields = check_one(p, root, lang=lang)
        tag = "OK  " if not errors else "FAIL"
        version = _meta_get(fields, "Version", "?")
        print(f"{tag} {version:<6} {_display(p, root)}")
        for e in errors:
            print(f"       ERROR  {e}")
            bad += 1
        for w in warnings:
            print(f"       warn   {w}")

    if check_all_series or target_series_name:
        discovered = discover_series(root, lang=lang)
        for s in discovered["series"]:
            if target_series_name and s["name"] != target_series_name:
                continue
            if not s["errors"] and not s["warnings"]:
                continue
            tag = "FAIL" if s["errors"] else "INFO"
            if is_en:
                print(f"{tag} [Series] {s['name']} ({len(s['protocols'])})")
            else:
                print(f"{tag} [系列] {s['name']}（{len(s['protocols'])} 份）")
            for e in s["errors"]:
                print(f"       ERROR  {e}")
                bad += 1
            for w in s["warnings"]:
                print(f"       warn   {w}")

    if is_en:
        print(f"\n{len(files)} Protocol(s), {bad} error(s).")
    else:
        print(f"\n{len(files)} 份 Protocol，{bad} 个错误。")
    return 1 if bad else 0


def cmd_list(args) -> int:
    lang = _resolve_lang(getattr(args, "lang", None), getattr(args, "config", None))
    is_en = lang == "en"
    root, _source, _ = find_standards(args.standards_dir, getattr(args, "config", None), lang=lang)
    if not root.exists():
        return 0
    discovered = discover_series(root, lang=lang)
    if not discovered["series"] and not discovered["standalone"]:
        return 0

    if not discovered["series"]:
        for entry in discovered["standalone"]:
            p, fields = entry["path"], entry["fields"]
            print(f"{_meta_get(fields, 'Version', '?'):<5} {_meta_get(fields, 'Date', '?'):<10} {_display(p, root)}")
        return 0

    for s in discovered["series"]:
        if is_en:
            doc_tag = f"doc {s['doc']['version']}" if s["doc"] else "no series doc"
            print(f"## Series: {s['name']} ({len(s['protocols'])} · {doc_tag})")
        else:
            doc_tag = f"说明 {s['doc']['version']}" if s["doc"] else "未建系列说明"
            print(f"## 系列：{s['name']}（{len(s['protocols'])} 份 · {doc_tag}）")
        for entry in s["protocols"]:
            p, fields = entry["path"], entry["fields"]
            order_tag = f"{entry['order_label']:<4}" if entry["order_label"] else ""
            print(f"{order_tag}{_meta_get(fields, 'Version', '?'):<5} {_meta_get(fields, 'Date', '?'):<10} {_display(p, root)}")
        print()

    if discovered["standalone"]:
        print(
            f"## Standalone ({len(discovered['standalone'])})"
            if is_en
            else f"## 独立标准（{len(discovered['standalone'])} 份）"
        )
        for entry in discovered["standalone"]:
            p, fields = entry["path"], entry["fields"]
            print(f"{_meta_get(fields, 'Version', '?'):<5} {_meta_get(fields, 'Date', '?'):<10} {_display(p, root)}")
    return 0


def cmd_series_new(args) -> int:
    lang = _resolve_lang(getattr(args, "lang", None), getattr(args, "config", None))
    is_en = lang == "en"
    standards, _source, lab_root = find_standards(args.standards_dir, getattr(args, "config", None), lang=lang)
    series_name = _safe_name(args.name)
    if any(part in ("", ".", "..") for part in re.split(r"[\\/]+", series_name)):
        raise SystemExit("Invalid --name." if is_en else "--name 不合法。")
    series_dir = standards / series_name
    existing_doc = find_series_doc(series_dir)
    if existing_doc is not None:
        raise SystemExit(
            f"Series doc already exists: {existing_doc}"
            if is_en
            else f"该系列已存在说明文档：{existing_doc}"
        )
    tpl_path = SERIES_TEMPLATE_EN if is_en else SERIES_TEMPLATE_ZH
    if not tpl_path.exists():
        raise SystemExit(f"Series template missing: {tpl_path}")

    day = args.date or date.today().isoformat()
    if not DATE_RE.fullmatch(day):
        raise SystemExit("--date must use YYYY-MM-DD." if is_en else "--date 需要 YYYY-MM-DD 形式。")

    version = args.version or "v1"
    parse_version(version)
    prefix = SERIES_PREFIX_EN if is_en else SERIES_PREFIX_ZH
    title = (args.title or (f"{series_name} Series Guide" if is_en else f"{series_name}系列说明")).strip()
    target = series_dir / f"{prefix}{series_name}.md"
    location = _location_for(series_dir, standards, lab_root)

    existing_protos = []
    if series_dir.is_dir():
        proto_meta = [(p, read_meta(p.read_text(encoding="utf-8"))) for p in protocol_files(series_dir)]
        proto_meta.sort(key=lambda item: _protocol_sort_key(item[0], item[1], {}))
        existing_protos = proto_meta

    if existing_protos:
        row_lines = []
        for idx, (p, fields) in enumerate(existing_protos, 1):
            pv = _meta_get(fields, "Version", "v1")
            scope = _meta_get(fields, "Scope", "—")
            m = PROTOCOL_NAME_RE.match(p.stem)
            theme = m.group(3) if m else p.stem
            row_lines.append(f"| {idx} | {theme} | `{p.stem}` | {pv} | {_clean_cell(scope)} |")
        proto_rows = "\n".join(row_lines)
        change_text = args.change or (
            f"Initial draft: index {len(existing_protos)} existing Protocol(s)"
            if is_en
            else f"初稿：建立系列说明并收录现有 {len(existing_protos)} 份 Protocol"
        )
    else:
        proto_rows = "| 1 | TBD | — | — | TBD |" if is_en else "| 1 | 待补 | — | — | 待补 |"
        change_text = args.change or ("Initial series skeleton" if is_en else "初稿：建立系列说明骨架")

    text = tpl_path.read_text(encoding="utf-8")
    if is_en:
        mapping = {
            "{{TITLE}}": title,
            "{{SUBTITLE}}": args.english or f"{series_name} workflow & index",
            "{{VERSION}}": version,
            "{{DATE}}": day,
            "{{STATUS}}": CURRENT_EN,
            "{{LOCATION}}": location,
            "{{SCOPE}}": args.scope or f"All Protocols in the {series_name} series",
            "{{ONE_LINE}}": (args.one_line or f"TBD: summarize what the '{series_name}' series covers.").replace("**", "").strip(),
            "{{USAGE}}": args.usage or "Start with Section 2 for the order, then open the matching Protocol in Section 3.",
            "{{PURPOSE}}": f"TBD: define scope, audience, and boundaries for '{series_name}'.",
            "{{FLOW}}": "TBD: describe reading/execution order and handoffs.",
            "{{PROTOCOL_ROWS}}": proto_rows,
            "{{SERIES_NAME}}": series_name,
            "{{CHANGE}}": change_text,
            "{{WHY}}": args.why or "Manage related Protocols as a series",
        }
    else:
        mapping = {
            "{{TITLE}}": title,
            "{{ENGLISH_TITLE}}": args.english or "（英文标题待补）",
            "{{VERSION}}": version,
            "{{DATE}}": day,
            "{{STATUS}}": CURRENT_ZH,
            "{{LOCATION}}": location,
            "{{SCOPE}}": args.scope or f"{series_name}系列全部组内标准",
            "{{ONE_LINE}}": (args.one_line or f"待补：用一句话说明「{series_name}」系列解决什么问题。").replace("**", "").strip(),
            "{{USAGE}}": args.usage or "第一次使用本系列的同学，先看第 2 节顺序，再按第 3 节打开对应 Protocol。",
            "{{PURPOSE}}": f"待补：说明「{series_name}」系列覆盖的范围、适用对象与不适用场景。",
            "{{FLOW}}": "待补：按执行或阅读顺序写清各份 Protocol 的衔接关系。",
            "{{PROTOCOL_ROWS}}": proto_rows,
            "{{SERIES_NAME}}": series_name,
            "{{CHANGE}}": change_text,
            "{{WHY}}": args.why or "统一管理系列内 Protocol",
        }
    for key, value in mapping.items():
        text = text.replace(key, value)

    if args.dry_run:
        print(
            f"[dry-run] Would create series doc: {target} ({len(existing_protos)} existing)"
            if is_en
            else f"[dry-run] 会新建系列说明：{target}（收录 {len(existing_protos)} 份现有 Protocol）"
        )
        return 0

    series_dir.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    if is_en:
        print(f"Created series doc: {target}")
        print(f"  Indexed existing Protocols: {len(existing_protos)} · {version} · {day}")
        print("  Next: fill scope/handoffs and run check.")
    else:
        print(f"已新建系列说明：{target}")
        print(f"  收录现有 Protocol：{len(existing_protos)} 份 · 版本 {version} · {day}")
        print("  下一步：补齐定位与执行顺序，然后跑 check 验证系列一致性。")
    return 0


def cmd_series_list(args) -> int:
    lang = _resolve_lang(getattr(args, "lang", None), getattr(args, "config", None))
    is_en = lang == "en"
    root, _source, _ = find_standards(args.standards_dir, getattr(args, "config", None), lang=lang)
    if not root.exists():
        print("0 series, 0 standalone." if is_en else "0 个系列，0 份独立标准。")
        return 0
    discovered = discover_series(root, lang=lang)
    if not discovered["series"]:
        print(
            f"0 series, {len(discovered['standalone'])} standalone."
            if is_en
            else f"0 个系列，{len(discovered['standalone'])} 份独立标准。"
        )
        return 0
    for s in discovered["series"]:
        if is_en:
            doc_status = f"{s['doc']['path'].name} ({s['doc']['version']})" if s["doc"] else "no doc"
            warn_tag = f"  [unlisted {len(s['unlisted'])}]" if s["unlisted"] else ""
            err_tag = f"  [ghost {len(s['ghosts'])}]" if s["ghosts"] else ""
            print(f"{s['name']}  {len(s['protocols'])}  {doc_status}{warn_tag}{err_tag}")
        else:
            doc_status = f"{s['doc']['path'].name}（{s['doc']['version']}）" if s["doc"] else "未建说明"
            warn_tag = f"  [待同步 {len(s['unlisted'])}]" if s["unlisted"] else ""
            err_tag = f"  [幽灵引用 {len(s['ghosts'])}]" if s["ghosts"] else ""
            print(f"{s['name']}  {len(s['protocols'])} 份  {doc_status}{warn_tag}{err_tag}")
    if discovered["standalone"]:
        print(
            f"(standalone)  {len(discovered['standalone'])}"
            if is_en
            else f"（独立标准）  {len(discovered['standalone'])} 份"
        )
    return 0


def cmd_migrate(args) -> int:
    target = _resolve_protocol_path(args.file, args.standards_dir, getattr(args, "config", None))
    if _in_archive_dir(target):
        raise SystemExit("Archived version cannot be migrated. Edit the active file.")

    text = target.read_text(encoding="utf-8")
    doc_lang = _detect_doc_lang(text, target)
    is_en = doc_lang == "en"
    new_text, rows, changed = migrate_changelog_text(text)
    if not changed:
        print(
            f"Already a 4-column table, no migration needed: {target}"
            if is_en
            else f"已是四列表格，无需转换：{target}"
        )
        return 0

    head_row = (
        "| Version | Date | Changes | Rationale |"
        if is_en
        else "| 版本 | 日期 | 改了什么 | 为什么 |"
    )
    table_preview = "\n".join(
        [
            head_row,
            "| --- | --- | --- | --- |",
            *(f"| {v} | {d} | {c} | {w} |" for v, d, c, w in rows),
        ]
    )

    if not args.apply:
        if is_en:
            print(f"[preview] Would convert Change Log in {target} ({len(rows)} row(s)); file unchanged:\n")
            print(table_preview)
            print("\nPass --apply to write changes.")
        else:
            print(f"[预览] 将转换 {target} 的变更记录（共 {len(rows)} 行），当前未改动文件：\n")
            print(table_preview)
            print("\n确认无误后加 --apply 执行写入。")
        return 0

    target.write_text(new_text, encoding="utf-8", newline="\n")
    if is_en:
        print(f"Converted Change Log to 4-column table: {target} ({len(rows)} row(s))")
        print("  Next: run check:")
        print(f'    python "{Path(__file__).resolve()}" check "{target}"')
    else:
        print(f"已转换变更记录为四列表格：{target}（共 {len(rows)} 行）")
        print("  下一步：跑 check 验证：")
        print(f'    python "{Path(__file__).resolve()}" check "{target}"')
    return 0


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(description="Group Protocols (5th pillar) CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--standards-dir", dest="standards_dir", default=None, help="Group standards directory")
    shared.add_argument("--config", dest="config", default=None, help="Path to lab.config.json")
    shared.add_argument("--lang", choices=list(common.SUPPORTED_LANGS), default=None, help="Language: zh or en")

    p = sub.add_parser("new", parents=[shared], help="Create a new Protocol from template")
    p.add_argument("--name", required=True, help="Folder/file slug, e.g. 02-protocol-topic or 02-协议-示例")
    p.add_argument("--title", required=True, help="H1 title (appends 'Protocol' if missing)")
    p.add_argument("--category", default="", help="Optional series subdirectory")
    p.add_argument("--order", default="", help="Optional explicit order value inside series")
    p.add_argument("--english", default="", help="Subtitle / English title")
    p.add_argument("--scope", default="")
    p.add_argument("--example", default="")
    p.add_argument("--one-line", dest="one_line", default="")
    p.add_argument("--usage", default="")
    p.add_argument("--date", default=None)
    p.add_argument("--version", default="v1")
    p.add_argument("--change", default=None)
    p.add_argument("--why", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("revise", parents=[shared], help="Revise Protocol: archive previous version and bump version")
    p.add_argument("file", help="Path or name of active Protocol .md")
    p.add_argument("--level", choices=("minor", "major"), default="minor")
    p.add_argument("--change", required=True, help="What changed")
    p.add_argument("--why", required=True, help="Rationale")
    p.add_argument("--date", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_revise)

    p = sub.add_parser("migrate", parents=[shared], help="Convert legacy bullet Change Log into 4-column table")
    p.add_argument("file", help="Path or name of active Protocol .md")
    p.add_argument("--apply", action="store_true", help="Write changes (default: preview only)")
    p.set_defaults(func=cmd_migrate)

    p = sub.add_parser("check", parents=[shared], help="Validate Protocol metadata, sections, and series consistency")
    p.add_argument("target", nargs="?", default=None)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("list", parents=[shared], help="List Protocols grouped by series")
    p.set_defaults(func=cmd_list)

    ps = sub.add_parser("series", help="Manage Protocol Series and index docs")
    ps_sub = ps.add_subparsers(dest="series_cmd", required=True)
    psn = ps_sub.add_parser("new", parents=[shared], help="Create series index doc (auto-lists existing Protocols)")
    psn.add_argument("--name", required=True, help="Series directory name")
    psn.add_argument("--title", default="")
    psn.add_argument("--english", default="")
    psn.add_argument("--scope", default="")
    psn.add_argument("--one-line", dest="one_line", default="")
    psn.add_argument("--usage", default="")
    psn.add_argument("--date", default=None)
    psn.add_argument("--version", default="v1")
    psn.add_argument("--change", default=None)
    psn.add_argument("--why", default=None)
    psn.add_argument("--dry-run", action="store_true")
    psn.set_defaults(func=cmd_series_new)

    psl = ps_sub.add_parser("list", parents=[shared], help="List all Protocol Series")
    psl.set_defaults(func=cmd_series_list)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
