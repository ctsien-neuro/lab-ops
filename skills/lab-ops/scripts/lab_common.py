#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lab-ops 共用：配置解析、Markdown 表格解析、人员校验。

其他脚本 import 这里，不要在别处重复实现年级算法——算法一分散就会出现两套口径。
"""

from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path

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
DEFAULT_COLLAB = {"mode": "open"}

PLACEHOLDER = {"（暂无）", "-", "—", "", "待补"}


SEARCH_ORDER = "命令行 --config → $LAB_CONFIG → 当前目录向上查找 → $DSH_HOME → ~/.dsh"


def find_config(explicit: str | None = None) -> tuple[Path | None, str]:
    """按「近的优先」找配置，返回 (路径, 来源说明)。

    当前目录向上查找排在 $DSH_HOME 之前：在同一台机器上跑两个实验室时，
    「我人在哪个实验室目录里」比「机器级的默认配置」更能说明意图。
    """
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


def load_config(explicit: str | None = None) -> dict:
    path, source = find_config(explicit)
    if path is None:
        raise SystemExit(
            "找不到 lab.config.json。\n"
            f"查找顺序：{SEARCH_ORDER}\n"
            "这个实验室还没初始化 → python scripts/lab_init.py --root <根目录>\n"
            "配置在别处 → 加 --config <路径>，或设置 LAB_CONFIG 环境变量。"
        )
    if not path.exists():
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

    # 向后兼容 v1.x 老配置：未显式填写 group_standards 且默认 protocols/ 尚不存在时，自动识别已有的 实验资源/组内标准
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
    academic = {**DEFAULT_ACADEMIC, **raw.get("academic", {})}
    collaboration = {**DEFAULT_COLLAB, **raw.get("collaboration", {})}
    mode = collaboration.get("mode")
    if mode not in COLLAB_MODES:
        collaboration["mode"] = "open"

    roles = raw.get("roles")
    if not isinstance(roles, dict) or not roles:
        roles = dict(DEFAULT_ROLES)
    default_role = raw.get("default_role") or DEFAULT_ROLE
    if default_role not in roles:
        default_role = next(iter(roles))

    vocab_raw = raw.get("vocabularies", {})
    vocab = dict(DEFAULT_VOCAB)
    if "project_status" in vocab_raw:
        vocab["project_status"] = list(vocab_raw["project_status"])
    for key in ("idea", "equipment"):
        if key in vocab_raw:
            vocab[key] = {**DEFAULT_VOCAB[key], **vocab_raw[key]}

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
        "raw": raw,
    }


def _is_h2(line: str) -> bool:
    """只认二级标题：H1 常是文件标题（「课题索引」），用前缀匹配会误伤。"""
    return line.startswith("## ") and not line.startswith("### ")


def section_bounds(text: str, sections: tuple[str, ...]) -> tuple[int, int] | None:
    """返回某个二级小节在行号上的 (起, 止)；找不到返回 None。"""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if _is_h2(line) and any(line.lstrip("#").strip().startswith(s) for s in sections):
            start = i + 1
            break
    if start is None:
        return None
    for j in range(start, len(lines)):
        if _is_h2(lines[j]):
            return start, j
    return start, len(lines)


def _section_lines(text: str, sections: tuple[str, ...] | None) -> list[str]:
    """取出某个二级小节的行；找不到小节就退回全文（由 lab_check 另行报警）。"""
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
    for line in path.read_text(encoding="utf-8").splitlines():
        if _is_h2(line) and any(line.lstrip("#").strip().startswith(s) for s in sections):
            return True
    return False


def table_rows(
    path: Path,
    required: tuple[str, ...],
    section: tuple[str, ...] | None = None,
) -> list[dict[str, str]]:
    """取指定小节里第一张表头含 required 各字段的表格；返回行字典。"""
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
        if not all(any(field in h for h in header) for field in required):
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
    """取某小节里第一张表的表头；找不到返回空列表。"""
    if not path.exists():
        return []
    for line in _section_lines(path.read_text(encoding="utf-8"), section):
        if line.strip().startswith("|"):
            return [c.strip() for c in line.strip().strip("|").split("|")]
    return []


def pick(row: dict[str, str], *prefixes: str) -> str:
    for key, value in row.items():
        if any(key.startswith(p) for p in prefixes):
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


DEFAULT_ROLES = {
    "硕士": {"prefix": "研", "student": True},
    "博士": {"prefix": "博", "student": True},
    "博士后": {"student": False},
    "其他": {"student": False},
}
DEFAULT_ROLE = "硕士"

DEFAULT_VOCAB = {
    "project_status": ["构思", "在建", "实验", "写作", "暂停", "结题"],
    "idea": {"pending": "待判", "promoted": "已升格", "dropped": "弃"},
    "equipment": {"in_use": "在用", "repair": "维修中", "idle": "闲置", "retired": "已报废"},
}

CN_NUM = "一二三四五六七八九十"


def grade_label(prefix: str, idx: int) -> str:
    """按身份前缀排年级：研一/研二… 或 博一/博二…；序号越界就退回数字。"""
    if idx < 1:
        return "—"
    return f"{prefix}{CN_NUM[idx - 1]}" if idx <= len(CN_NUM) else f"{prefix}{idx}"


def check_people(cfg: dict, as_of: tuple[int, int]) -> dict:
    """重算年级并找出所有不一致。返回 rows / problems / collisions / counts。"""
    acad = cfg["academic"]
    entry_month = int(acad["entry_month"])
    duration = int(acad["duration_years"])
    phd_years = int(acad.get("phd_years", 4))
    grad_month = int(acad["graduation_month"])

    team = table_rows(cfg["paths"]["team"], ("姓名", "入学", "年级"), ("名单",))
    alumni = table_rows(cfg["paths"]["alumni"], ("姓名", "毕业"), ("名录",))

    problems: list[str] = []
    rows: list[dict] = []
    sy = school_year(as_of[0], as_of[1], entry_month)
    roles = cfg.get("roles") or DEFAULT_ROLES
    default_role = cfg.get("default_role") or DEFAULT_ROLE

    for row in team:
        name = pick(row, "姓名")
        enroll = parse_month(pick(row, "入学"))
        stored = pick(row, "年级")
        grad = parse_month(pick(row, "预计毕业"))
        role_raw = pick(row, "身份") or default_role
        role = role_raw if role_raw in roles else default_role
        spec = roles.get(role, {})
        is_student = bool(spec.get("student", True))
        if enroll is None:
            problems.append(f"{name}：入学年月无法解析（{pick(row, '入学')!r}）")
            continue
        # 「学制」列可覆盖身份默认值：硕博连读写 5，延期写实际年数
        override = re.match(r"\s*(\d+)", pick(row, "学制") or "")
        role_years = spec.get("years")
        base_years = role_years if role_years else (phd_years if role == "博士" else duration)
        years = int(override.group(1)) if override else int(base_years)
        idx = sy - enroll[0] + 1
        label = grade_label(spec.get("prefix", "研"), idx) if is_student else "—"
        if idx < 1:
            problems.append(f"{name}：入学时间在未来（{enroll[0]}-{enroll[1]:02d}），先确认再入名单")

        if not is_student:
            rows.append(
                {
                    "name": name,
                    "role": role,
                    "abbr": pick(row, "缩写"),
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
                f"{name}：表内年级「{stored}」与按 {as_of[0]}-{as_of[1]:02d} 重算的「{label}」不一致"
                "（定时任务漏跑或手改过）"
            )
        if grad and grad != expect_grad:
            problems.append(
                f"{name}：预计毕业 {grad[0]}-{grad[1]:02d} 与学制推算的 "
                f"{expect_grad[0]}-{expect_grad[1]:02d}（{years} 年）不一致"
            )
        if idx > years:
            problems.append(f"{name}：重算已到第 {idx} 年，超过 {years} 年学制，应走毕业转档")
        if left < 0:
            problems.append(
                f"{name}：预计毕业 {expect_grad[0]}-{expect_grad[1]:02d} 已过 {-left} 个月，"
                "仍在在校名单里，应转入毕业生名录（或核实是否延期）"
            )

        rows.append(
            {
                "name": name,
                "role": role,
                "abbr": pick(row, "缩写"),
                "enroll": f"{enroll[0]}-{enroll[1]:02d}",
                "stored": stored or "—",
                "label": label,
                "grad": f"{expect_grad[0]}-{expect_grad[1]:02d}",
                "years": years,
                "left": left,
            }
        )

    for field, label in (("缩写", "缩写"), ("拼音", "拼音")):
        seen: dict[str, list[str]] = {}
        for row in team:
            key = pick(row, field).lower()
            if key:
                seen.setdefault(key, []).append(pick(row, "姓名"))
        for key, names in seen.items():
            if len(names) > 1:
                problems.append(f"{label}「{key}」重复：{'、'.join(names)}")

    surname_groups: dict[str, list[str]] = {}
    for row in team + alumni:
        py = pick(row, "拼音")
        if not py:
            continue
        surname_groups.setdefault(py.split()[0].lower(), []).append(pick(row, "姓名"))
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


def report_people(cfg: dict, as_of: tuple[int, int]) -> tuple[str, int]:
    r = check_people(cfg, as_of)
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
    base_years = int(cfg["academic"]["duration_years"])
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
        pending = [pick(x, "姓名") for x in r["alumni"] if pick(x, "毕业去向") in PLACEHOLDER]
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
