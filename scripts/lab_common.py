#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lab-ops shared core: config loading, bilingual Markdown table parsing, and roster checks.

Other scripts import from here so grade/graduation logic stays single-sourced.
"""

from __future__ import annotations

import json
import locale
import os
import re
from datetime import date
from pathlib import Path

SUPPORTED_LANGS = ("zh", "en")

DEFAULT_PATHS = {
    "team": "people/TEAM.md",
    "alumni": "people/ALUMNI.md",
    "ideas": "ideas/IDEAS.md",
    "equipment": "equipment/EQUIPMENT.md",
    "projects_index": "projects/INDEX.md",
    "projects_root": "projects",
    "group_standards": "protocols",
}

DEFAULT_ACADEMIC = {
    "duration_years": 3,
    "phd_years": 4,
    "entry_month": 9,
    "graduation_month": 6,
}

COLLAB_MODES = {
    "open": "谁都能改，改完留痕",
    "file": "文件级：立项书与组内标准 PI 独占，档案学生可改",
    "field": "字段级：每节标注谁可改（靠标注，脚本只提醒）",
    "pi-only": "只有 PI 写，其他人只读",
}
COLLAB_MODES_EN = {
    "open": "Anyone can edit; log changes",
    "file": "File-level: proposals and group Protocols are PI-only; project records are student-editable",
    "field": "Field-level: per-section ownership notes (reminder only)",
    "pi-only": "PI writes only; others read-only",
}
DEFAULT_COLLAB = {"mode": "open"}

DEFAULT_ROLES = {
    "硕士": {"prefix": "研", "student": True},
    "博士": {"prefix": "博", "student": True},
    "博士后": {"student": False},
    "其他": {"student": False},
}
DEFAULT_ROLE = "硕士"

DEFAULT_ROLES_EN = {
    "Master's": {"prefix": "M", "student": True},
    "PhD": {"prefix": "PhD ", "student": True},
    "Postdoc": {"student": False},
    "Other": {"student": False},
}
DEFAULT_ROLE_EN = "Master's"

DEFAULT_VOCAB = {
    "project_status": ["构思", "在建", "实验", "写作", "暂停", "结题"],
    "idea": {"pending": "待判", "promoted": "已升格", "dropped": "弃"},
    "equipment": {"in_use": "在用", "repair": "维修中", "idle": "闲置", "retired": "已报废"},
}
DEFAULT_VOCAB_EN = {
    "project_status": ["Ideation", "Setup", "Experiments", "Writing", "Paused", "Completed"],
    "idea": {"pending": "Pending", "promoted": "Promoted", "dropped": "Dropped"},
    "equipment": {"in_use": "In Use", "repair": "In Repair", "idle": "Idle", "retired": "Retired"},
}

PLACEHOLDER = {
    "（暂无）",
    "(None)",
    "None",
    "-",
    "—",
    "",
    "待补",
    "TBD",
    "N/A",
    "n/a",
}

# Bilingual section heading prefixes
SEC_TEAM = ("名单", "Roster")
SEC_ALUMNI = ("名录", "Alumni")
SEC_IDEAS = ("想法", "Ideas")
SEC_EQUIPMENT = ("台账", "Ledger")
SEC_PROJECTS_ACTIVE = ("课题一览", "课题", "Active Projects", "Projects")
SEC_PROJECTS_DONE = ("已结题", "Completed Projects", "Completed")

# Bilingual column alias tuples
COL_NAME = ("姓名", "Name")
COL_ROMAN = ("拼音", "Romanized", "Pinyin")
COL_ABBR = ("缩写", "Initials", "Abbr")
COL_SURNAME = ("姓氏", "Surname")
COL_ROLE = ("身份", "Role")
COL_ENROLL = ("入学", "Enrolled", "Entry")
COL_PROGRAM = ("学制", "Program", "Duration")
COL_YEAR = ("年级", "Year")
COL_EXPECTED_GRAD = ("预计毕业", "Expected Grad", "Expected Graduation")
COL_GRAD = ("毕业", "Graduated", "Expected Grad")
COL_DEST = ("毕业去向", "Destination")

SEARCH_ORDER = "命令行 --config → $LAB_CONFIG → 当前目录向上查找 → $DSH_HOME → ~/.dsh"
SEARCH_ORDER_EN = "CLI --config → $LAB_CONFIG → walk up from cwd → $DSH_HOME → ~/.dsh"


def normalize_lang(value: str | None) -> str | None:
    if not value:
        return None
    low = value.strip().lower().replace("_", "-")
    if low.startswith("zh"):
        return "zh"
    if low.startswith("en"):
        return "en"
    return None


def detect_system_lang() -> str:
    """Detect preferred CLI language: $LAB_LANG -> $LC_ALL/$LANG -> system locale -> en."""
    env_lab = normalize_lang(os.environ.get("LAB_LANG"))
    if env_lab:
        return env_lab
    for env_key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        hit = normalize_lang(os.environ.get(env_key))
        if hit:
            return hit
    try:
        loc_lang, _ = locale.getdefaultlocale()  # noqa: S606
        hit = normalize_lang(loc_lang)
        if hit:
            return hit
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes

            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            # Primary language ID 0x04 = Chinese
            if (lang_id & 0x3FF) == 0x04:
                return "zh"
        except Exception:
            pass
    return "en"


def collab_desc(mode: str, lang: str = "zh") -> str:
    if lang == "en":
        return COLLAB_MODES_EN.get(mode, "unknown")
    return COLLAB_MODES.get(mode, "未知")


def default_roles_for(lang: str) -> tuple[dict, str]:
    if lang == "en":
        return {k: dict(v) for k, v in DEFAULT_ROLES_EN.items()}, DEFAULT_ROLE_EN
    return {k: dict(v) for k, v in DEFAULT_ROLES.items()}, DEFAULT_ROLE


def default_vocab_for(lang: str) -> dict:
    src = DEFAULT_VOCAB_EN if lang == "en" else DEFAULT_VOCAB
    return {
        "project_status": list(src["project_status"]),
        "idea": dict(src["idea"]),
        "equipment": dict(src["equipment"]),
    }


def find_config(explicit: str | None = None) -> tuple[Path | None, str]:
    """Find lab.config.json nearest-first, returning (path, source_label)."""
    if explicit:
        return Path(explicit).expanduser(), "命令行 --config"
    env = os.environ.get("LAB_CONFIG")
    if env:
        return Path(env).expanduser(), "$LAB_CONFIG"
    here = Path.cwd().resolve()
    for directory in (here, *here.parents):
        candidate = directory / "lab.config.json"
        if candidate.exists():
            return candidate, f"向上查找自 {directory}"
    dsh_home = os.environ.get("DSH_HOME")
    if dsh_home:
        candidate = Path(dsh_home) / "lab.config.json"
        if candidate.exists():
            return candidate, "$DSH_HOME"
    fallback = Path.home() / ".dsh" / "lab.config.json"
    if fallback.exists():
        return fallback, "~/.dsh"
    return None, "（未找到）"


def format_source(source: str, lang: str = "zh") -> str:
    if lang != "en":
        return source
    if source == "命令行 --config":
        return "CLI --config"
    if source.startswith("向上查找自 "):
        return "walked up from " + source[len("向上查找自 "):]
    if source == "（未找到）":
        return "(not found)"
    return source


def load_config(explicit: str | None = None, lang_override: str | None = None) -> dict:
    err_lang = normalize_lang(lang_override) or "zh"
    path, source = find_config(explicit)
    if path is None:
        if err_lang == "en":
            raise SystemExit(
                "lab.config.json not found.\n"
                f"Search order: {SEARCH_ORDER_EN}\n"
                "Initialize a new lab -> python scripts/lab_init.py --root <dir> --lang en\n"
                "Or specify -> --config <path> or set LAB_CONFIG."
            )
        raise SystemExit(
            "找不到 lab.config.json。\n"
            f"查找顺序：{SEARCH_ORDER}\n"
            "这个实验室还没初始化 → python scripts/lab_init.py --root <根目录>\n"
            "配置在别处 → 加 --config <路径>，或设置 LAB_CONFIG 环境变量。"
        )
    if not path.exists():
        if err_lang == "en":
            raise SystemExit(f"Config path does not exist: {path} (source: {format_source(source, 'en')})")
        raise SystemExit(f"配置指向的路径不存在：{path}（来源：{source}）")
    raw = json.loads(path.read_text(encoding="utf-8"))
    base = path.parent
    root = Path(raw.get("root", ".")).expanduser()
    if not root.is_absolute():
        root = (base / root).resolve()
    raw_paths = raw.get("paths") or {}
    paths = {}
    for key, value in {**DEFAULT_PATHS, **raw_paths}.items():
        p = Path(value).expanduser()
        paths[key] = p if p.is_absolute() else (root / p).resolve()

    # Backward compatibility with v1.x configs that used 实验资源/组内标准
    gs_explicit = "group_standards" in raw_paths
    if not gs_explicit and not paths["group_standards"].is_dir():
        pr = paths["projects_root"]
        legacy_candidates = (
            root / "实验资源" / "组内标准",
            root / "组内标准",
            pr.parent / "实验资源" / "组内标准",
            pr.parent.parent / "实验资源" / "组内标准",
        )
        for cand in legacy_candidates:
            if cand.is_dir():
                paths["group_standards"] = cand.resolve()
                break

    # Resolve language: explicit override > config.language > legacy zh default
    cfg_lang = normalize_lang(raw.get("language")) or "zh"
    lang = normalize_lang(lang_override) or cfg_lang

    academic = {**DEFAULT_ACADEMIC, **raw.get("academic", {})}
    collaboration = {**DEFAULT_COLLAB, **raw.get("collaboration", {})}
    mode = collaboration.get("mode")
    if mode not in COLLAB_MODES:
        collaboration["mode"] = "open"

    fallback_roles, fallback_default_role = default_roles_for(cfg_lang)
    roles = raw.get("roles")
    if not isinstance(roles, dict) or not roles:
        roles = fallback_roles
    default_role = raw.get("default_role") or fallback_default_role
    if default_role not in roles:
        default_role = next(iter(roles))

    vocab_raw = raw.get("vocabularies", {})
    vocab = default_vocab_for(cfg_lang)
    if "project_status" in vocab_raw:
        vocab["project_status"] = list(vocab_raw["project_status"])
    for key in ("idea", "equipment"):
        if key in vocab_raw:
            vocab[key] = {**vocab[key], **vocab_raw[key]}

    return {
        "config_file": path,
        "source": source,
        "root": root,
        "paths": paths,
        "group_standards_explicit": gs_explicit,
        "academic": academic,
        "collaboration": collaboration,
        "roles": roles,
        "default_role": default_role,
        "vocab": vocab,
        "language": lang,
        "raw": raw,
    }


def _is_h2(line: str) -> bool:
    """Match H2 headings only so H1 titles do not hijack section lookup."""
    return line.startswith("## ") and not line.startswith("### ")


def section_bounds(text: str, sections: tuple[str, ...]) -> tuple[int, int] | None:
    """Return (start, end) line indices for the first matching H2 section (case-insensitive)."""
    lines = text.splitlines()
    lowered = tuple(s.lower() for s in sections)
    start = None
    for i, line in enumerate(lines):
        if _is_h2(line):
            heading = line.lstrip("#").strip().lower()
            if any(heading.startswith(s) for s in lowered):
                start = i + 1
                break
    if start is None:
        return None
    for j in range(start, len(lines)):
        if _is_h2(lines[j]):
            return start, j
    return start, len(lines)


def _section_lines(text: str, sections: tuple[str, ...] | None) -> list[str]:
    if not sections:
        return text.splitlines()
    bounds = section_bounds(text, sections)
    if bounds is None:
        return text.splitlines()
    start, end = bounds
    return text.splitlines()[start:end]


def has_section(path: Path, sections: tuple[str, ...]) -> bool:
    if not path.exists():
        return False
    lowered = tuple(s.lower() for s in sections)
    for line in path.read_text(encoding="utf-8").splitlines():
        if _is_h2(line):
            heading = line.lstrip("#").strip().lower()
            if any(heading.startswith(s) for s in lowered):
                return True
    return False


def _header_matches(header: list[str], field: str | tuple[str, ...]) -> bool:
    aliases = (field,) if isinstance(field, str) else field
    low_aliases = tuple(a.lower() for a in aliases)
    return any(any(a in h.lower() for a in low_aliases) for h in header)


def table_rows(
    path: Path,
    required: tuple[str | tuple[str, ...], ...],
    section: tuple[str, ...] | None = None,
) -> list[dict[str, str]]:
    """Extract rows from the first table in `section` whose header matches all `required` fields."""
    if not path.exists():
        return []
    lines = _section_lines(path.read_text(encoding="utf-8"), section)

    blocks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if line.strip().startswith("|"):
            current.append(line.strip())
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)

    def cells(line: str) -> list[str]:
        return [c.strip() for c in line.strip().strip("|").split("|")]

    for block in blocks:
        if len(block) < 2:
            continue
        header = cells(block[0])
        if not all(_header_matches(header, field) for field in required):
            continue
        rows = []
        for line in block[2:]:
            values = cells(line)
            if not values or values[0] in PLACEHOLDER:
                continue
            rows.append(dict(zip(header, values)))
        return rows
    return []


def table_header(path: Path, section: tuple[str, ...] | None = None) -> list[str]:
    if not path.exists():
        return []
    for line in _section_lines(path.read_text(encoding="utf-8"), section):
        if line.strip().startswith("|"):
            return [c.strip() for c in line.strip().strip("|").split("|")]
    return []


def pick(row: dict[str, str], *prefixes: str) -> str:
    low_prefixes = tuple(p.lower() for p in prefixes)
    for key, value in row.items():
        low_key = key.lower()
        if any(low_key.startswith(p) for p in low_prefixes):
            return value
    return ""


def parse_month(value: str) -> tuple[int, int] | None:
    m = re.match(r"(\d{4})[-/.](\d{1,2})", (value or "").strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def school_year(year: int, month: int, entry_month: int) -> int:
    return year if month >= entry_month else year - 1


def months_until(target: tuple[int, int], start: tuple[int, int]) -> int:
    return (target[0] - start[0]) * 12 + (target[1] - start[1])


CN_NUM = "一二三四五六七八九十"


def grade_label(prefix: str, idx: int) -> str:
    """Format year label: M1/PhD 1 for ASCII prefixes, 研一/博一 for CJK prefixes."""
    if idx < 1:
        return "—"
    if prefix.isascii():
        return f"{prefix}{idx}"
    return f"{prefix}{CN_NUM[idx - 1]}" if idx <= len(CN_NUM) else f"{prefix}{idx}"


def check_people(cfg: dict, as_of: tuple[int, int], lang: str | None = None) -> dict:
    """Recompute program years and detect roster inconsistencies."""
    out_lang = normalize_lang(lang) or cfg.get("language", "zh")
    is_en = out_lang == "en"

    acad = cfg["academic"]
    entry_month = int(acad["entry_month"])
    duration = int(acad["duration_years"])
    phd_years = int(acad.get("phd_years", 4))
    grad_month = int(acad["graduation_month"])

    team = table_rows(cfg["paths"]["team"], (COL_NAME, COL_ENROLL, COL_YEAR), SEC_TEAM)
    alumni = table_rows(cfg["paths"]["alumni"], (COL_NAME, COL_GRAD), SEC_ALUMNI)

    problems: list[str] = []
    rows: list[dict] = []
    sy = school_year(as_of[0], as_of[1], entry_month)
    roles = cfg.get("roles") or DEFAULT_ROLES
    default_role = cfg.get("default_role") or DEFAULT_ROLE

    for row in team:
        name = pick(row, *COL_NAME)
        enroll_raw = pick(row, *COL_ENROLL)
        enroll = parse_month(enroll_raw)
        stored = pick(row, *COL_YEAR)
        grad = parse_month(pick(row, *COL_EXPECTED_GRAD))
        role_raw = pick(row, *COL_ROLE) or default_role
        role = role_raw if role_raw in roles else default_role
        spec = roles.get(role, {})
        is_student = bool(spec.get("student", True))
        if enroll is None:
            problems.append(
                f"{name}: cannot parse entry date ({enroll_raw!r})"
                if is_en
                else f"{name}：入学年月无法解析（{enroll_raw!r}）"
            )
            continue
        override = re.match(r"\s*(\d+)", pick(row, *COL_PROGRAM) or "")
        role_years = spec.get("years")
        is_phd = role in ("博士", "PhD", "Doctoral")
        base_years = role_years if role_years else (phd_years if is_phd else duration)
        years = int(override.group(1)) if override else int(base_years)
        idx = sy - enroll[0] + 1
        default_prefix = "M" if is_en else "研"
        label = grade_label(spec.get("prefix", default_prefix), idx) if is_student else "—"
        if idx < 1:
            problems.append(
                f"{name}: entry date is in the future ({enroll[0]}-{enroll[1]:02d}); confirm before listing"
                if is_en
                else f"{name}：入学时间在未来（{enroll[0]}-{enroll[1]:02d}），先确认再入名单"
            )

        if not is_student:
            rows.append(
                {
                    "name": name,
                    "role": role,
                    "abbr": pick(row, *COL_ABBR),
                    "enroll": f"{enroll[0]}-{enroll[1]:02d}",
                    "stored": stored or "—",
                    "label": "—",
                    "grad": "—",
                    "years": "—",
                    "left": None,
                }
            )
            continue

        expect_grad = (enroll[0] + years, grad_month)
        left = months_until(expect_grad, as_of)

        if stored and stored not in PLACEHOLDER and stored != label:
            problems.append(
                f"{name}: stored year '{stored}' does not match recomputed '{label}' as of {as_of[0]}-{as_of[1]:02d} "
                "(missed scheduled update or manual edit)"
                if is_en
                else f"{name}：表内年级「{stored}」与按 {as_of[0]}-{as_of[1]:02d} 重算的「{label}」不一致"
                "（定时任务漏跑或手改过）"
            )
        if grad and grad != expect_grad:
            problems.append(
                f"{name}: expected graduation {grad[0]}-{grad[1]:02d} does not match "
                f"{expect_grad[0]}-{expect_grad[1]:02d} ({years}-year program)"
                if is_en
                else f"{name}：预计毕业 {grad[0]}-{grad[1]:02d} 与学制推算的 "
                f"{expect_grad[0]}-{expect_grad[1]:02d}（{years} 年）不一致"
            )
        if idx > years:
            problems.append(
                f"{name}: now in year {idx}, exceeding the {years}-year program — move to alumni register"
                if is_en
                else f"{name}：重算已到第 {idx} 年，超过 {years} 年学制，应走毕业转档"
            )
        if left < 0:
            problems.append(
                f"{name}: expected graduation {expect_grad[0]}-{expect_grad[1]:02d} passed {-left} month(s) ago; "
                "still on active roster — transfer to alumni or confirm extension"
                if is_en
                else f"{name}：预计毕业 {expect_grad[0]}-{expect_grad[1]:02d} 已过 {-left} 个月，"
                "仍在在校名单里，应转入毕业生名录（或核实是否延期）"
            )

        rows.append(
            {
                "name": name,
                "role": role,
                "abbr": pick(row, *COL_ABBR),
                "enroll": f"{enroll[0]}-{enroll[1]:02d}",
                "stored": stored or "—",
                "label": label,
                "grad": f"{expect_grad[0]}-{expect_grad[1]:02d}",
                "years": years,
                "left": left,
            }
        )

    dup_specs = ((COL_ABBR, "Initials" if is_en else "缩写"), (COL_ROMAN, "Romanized name" if is_en else "拼音"))
    for aliases, label_name in dup_specs:
        seen: dict[str, list[str]] = {}
        for row in team:
            key = pick(row, *aliases).lower()
            if key and key not in PLACEHOLDER:
                seen.setdefault(key, []).append(pick(row, *COL_NAME))
        for key, names in seen.items():
            if len(names) > 1:
                sep = ", " if is_en else "、"
                problems.append(
                    f"Duplicate {label_name.lower()} '{key}': {sep.join(names)}"
                    if is_en
                    else f"{label_name}「{key}」重复：{sep.join(names)}"
                )

    surname_groups: dict[str, list[str]] = {}
    for row in team + alumni:
        py = pick(row, *COL_ROMAN)
        if not py or py in PLACEHOLDER:
            continue
        surname_groups.setdefault(py.split()[0].lower(), []).append(pick(row, *COL_NAME))
    collisions = {k: v for k, v in surname_groups.items() if len(v) > 1}

    counts: dict[str, int] = {}
    for r in rows:
        if r["label"] == "—":
            continue
        counts[r["label"]] = counts.get(r["label"], 0) + 1

    return {
        "rows": rows,
        "problems": problems,
        "collisions": collisions,
        "counts": counts,
        "alumni": alumni,
        "school_year": sy,
    }


def report_people(cfg: dict, as_of: tuple[int, int], lang: str | None = None) -> tuple[str, int]:
    out_lang = normalize_lang(lang) or cfg.get("language", "zh")
    is_en = out_lang == "en"
    r = check_people(cfg, as_of, lang=out_lang)
    base_years = int(cfg["academic"]["duration_years"])

    if is_en:
        lines = [
            f"# Roster Check (as of {as_of[0]}-{as_of[1]:02d}, academic year {r['school_year']}-{r['school_year'] + 1})",
            "",
            f"Active {len(r['rows'])} · Alumni {len(r['alumni'])}",
            "",
        ]
        if r["counts"]:
            lines.append("Year distribution: " + " · ".join(f"{k} {v}" for k, v in sorted(r["counts"].items())))
            lines.append("")
        lines.append("| Name | Role | Initials | Enrolled | Stored Year | Computed Year | Expected Grad | Months Left |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for row in r["rows"]:
            if row["years"] == "—":
                grad_cell = "—"
            elif row["years"] == base_years:
                grad_cell = row["grad"]
            else:
                grad_cell = f"{row['grad']} ({row['years']}y)"
            left_cell = "—" if row["left"] is None else f"{row['left']:+d}"
            lines.append(
                f"| {row['name']} | {row['role']} | {row['abbr']} | {row['enroll']} | "
                f"{row['stored']} | {row['label']} | {grad_cell} | {left_cell} |"
            )
        due = [x for x in r["rows"] if x["left"] is not None and 0 <= x["left"] <= 6]
        if due:
            lines.append("")
            lines.append("Graduating within 6 months: " + ", ".join(f"{x['name']} ({x['grad']})" for x in due))
        if r["alumni"]:
            pending = [pick(x, *COL_NAME) for x in r["alumni"] if pick(x, *COL_DEST) in PLACEHOLDER]
            tail = (
                f", destination TBD for {len(pending)}: {', '.join(pending)}"
                if pending
                else ", all destinations recorded"
            )
            lines.append("")
            lines.append(f"Alumni {len(r['alumni'])}{tail}")
        if r["collisions"]:
            lines.append("")
            lines.append("Surname collisions (clarify before acting):")
            for key, names in r["collisions"].items():
                lines.append(f"- {key}: {', '.join(names)}")
        if r["problems"]:
            lines.append("")
            lines.append("## Action Needed")
            lines.append("")
            for p in r["problems"]:
                lines.append(f"- {p}")
        else:
            lines.append("")
            lines.append("No roster issues found.")
        return "\n".join(lines), len(r["problems"])

    lines = [
        f"# 名单体检（按 {as_of[0]}-{as_of[1]:02d} 重算，学年 {r['school_year']}-{r['school_year'] + 1}）",
        "",
        f"在校 {len(r['rows'])} 人 · 已毕业 {len(r['alumni'])} 人",
        "",
    ]
    if r["counts"]:
        lines.append("年级分布：" + " · ".join(f"{k} {v}" for k, v in sorted(r["counts"].items())))
        lines.append("")
    lines.append("| 姓名 | 身份 | 缩写 | 入学 | 表内年级 | 重算年级 | 预计毕业 | 距今（月） |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in r["rows"]:
        if row["years"] == "—":
            grad_cell = "—"
        elif row["years"] == base_years:
            grad_cell = row["grad"]
        else:
            grad_cell = f"{row['grad']}（{row['years']} 年）"
        left_cell = "—" if row["left"] is None else f"{row['left']:+d}"
        lines.append(
            f"| {row['name']} | {row['role']} | {row['abbr']} | {row['enroll']} | "
            f"{row['stored']} | {row['label']} | {grad_cell} | {left_cell} |"
        )
    due = [x for x in r["rows"] if x["left"] is not None and 0 <= x["left"] <= 6]
    if due:
        lines.append("")
        lines.append("6 个月内毕业：" + "、".join(f"{x['name']}（{x['grad']}）" for x in due))
    if r["alumni"]:
        pending = [pick(x, *COL_NAME) for x in r["alumni"] if pick(x, *COL_DEST) in PLACEHOLDER]
        tail = f"，去向待补 {len(pending)} 人：{'、'.join(pending)}" if pending else "，去向都已填"
        lines.append("")
        lines.append(f"毕业生 {len(r['alumni'])} 人{tail}")
    if r["collisions"]:
        lines.append("")
        lines.append("姓氏拼音撞名（提到时要先确认对象）：")
        for key, names in r["collisions"].items():
            lines.append(f"- {key}：{'、'.join(names)}")
    if r["problems"]:
        lines.append("")
        lines.append("## 需要处理")
        lines.append("")
        for p in r["problems"]:
            lines.append(f"- {p}")
    else:
        lines.append("")
        lines.append("名单没有发现问题。")
    return "\n".join(lines), len(r["problems"])


def setup_stdout() -> None:
    try:
        import sys

        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass


def today_pair() -> tuple[int, int]:
    d = date.today()
    return d.year, d.month
