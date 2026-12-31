#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Full read-only lab audit across all five record books:
people, projects, ideas, equipment, and group Protocols.

    python lab_check.py
    python lab_check.py --as-of 2027-07
    python lab_check.py --stale-days 90
    python lab_check.py --json
    python lab_check.py --lang en

Exit code: 0 = clean, 1 = issues found, 2 = config missing.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

import lab_common as common
import lab_equip
import lab_protocol

COL_OWNER = ("负责人", "学生", "Lead", "Owner")
COL_PROJECT_NAME = ("课题名", "Project", "Title")
COL_DIR = ("目录", "Folder", "Dir")
COL_STATUS = ("状态", "Status")
COL_UPDATED = ("最后更新", "Last Updated", "Updated")
COL_IDEA = ("想法", "Idea")
COL_DATE = ("日期", "Date")
COL_EQUIP_NAME = ("名称", "Name")


def vocab_statuses(cfg: dict, key: str) -> set[str]:
    value = cfg["vocab"][key]
    return set(value.values()) if isinstance(value, dict) else set(value)


def age_days(value: str, today: date) -> int | None:
    m = common.parse_month(value)
    if not m:
        return None
    return (today - date(m[0], m[1], 1)).days


def project_dir(root: Path, owner_raw: str, name: str, dir_hint: str) -> Path:
    if dir_hint and dir_hint not in common.PLACEHOLDER:
        p = Path(dir_hint)
        return p if p.is_absolute() else (root / p)
    owner = re.sub(r"[（(].*?[)）]", "", owner_raw).strip()
    return root / owner / name


def _is_next_col(column: str) -> bool:
    return column.startswith("下次") or column.lower().startswith("next ")


def check_projects(cfg: dict, today: date, stale_days: int, lang: str | None = None) -> tuple[list[str], list[dict]]:
    is_en = (common.normalize_lang(lang) or cfg.get("language", "zh")) == "en"
    problems: list[str] = []
    rows_out: list[dict] = []
    index = cfg["paths"]["projects_index"]
    root = cfg["paths"]["projects_root"]
    rows = common.table_rows(index, (COL_PROJECT_NAME, COL_STATUS), common.SEC_PROJECTS_ACTIVE)

    for row in rows:
        owner = common.pick(row, *COL_OWNER)
        name = common.pick(row, *COL_PROJECT_NAME)
        status = common.pick(row, *COL_STATUS)
        updated = common.pick(row, *COL_UPDATED)
        dir_hint = common.pick(row, *COL_DIR)
        pdir = project_dir(root, owner, name, dir_hint)
        has_record = (pdir / "01-档案.md").exists() or (pdir / "01-record.md").exists()

        if not pdir.exists():
            if is_en:
                extra = " (missing Folder column; inferred from lead/project)" if not dir_hint else ""
                problems.append(f"Project '{name}': folder not found: {pdir}{extra}")
            else:
                extra = "（索引缺「目录」列，按 负责人/课题名 推的，可能对不上）" if not dir_hint else ""
                problems.append(f"课题「{name}」目录不存在：{pdir}{extra}")
        elif not has_record:
            problems.append(
                f"Project '{name}': missing 01-record.md / 01-档案.md in {pdir}"
                if is_en
                else f"课题「{name}」缺 01-档案.md：{pdir}"
            )
        if status and status not in vocab_statuses(cfg, "project_status"):
            problems.append(
                f"Project '{name}': status '{status}' is not in configured project_status vocabulary"
                if is_en
                else f"课题「{name}」状态「{status}」不在约定取值内"
            )
        age = age_days(updated, today)
        if age is not None and age > stale_days:
            problems.append(
                f"Project '{name}': last updated {age} days ago (may be stale)"
                if is_en
                else f"课题「{name}」最后更新距今 {age} 天，可能已停更或忘了记"
            )

        rows_out.append({"owner": owner, "name": name, "dir": str(pdir), "status": status, "age_days": age})

    if root.exists():
        indexed = {Path(r["dir"]).resolve() for r in rows_out}
        for owner_dir in root.iterdir():
            if not owner_dir.is_dir() or owner_dir.name.startswith(("_", ".")):
                continue
            for pdir in owner_dir.iterdir():
                if pdir.is_dir() and pdir.resolve() not in indexed:
                    problems.append(
                        f"Folder {pdir} exists on disk but is missing from the project index"
                        if is_en
                        else f"目录 {pdir} 存在但索引里没有这一行"
                    )
    return problems, rows_out


def check_ideas(cfg: dict, today: date, lang: str | None = None) -> tuple[list[str], dict]:
    is_en = (common.normalize_lang(lang) or cfg.get("language", "zh")) == "en"
    problems: list[str] = []
    rows = common.table_rows(cfg["paths"]["ideas"], (COL_IDEA,), common.SEC_IDEAS)
    pending = []
    for row in rows:
        status = common.pick(row, *COL_STATUS)
        if status and status not in vocab_statuses(cfg, "idea"):
            snippet = common.pick(row, *COL_IDEA)[:20]
            problems.append(
                f"Idea '{snippet}': status '{status}' is not in configured idea vocabulary"
                if is_en
                else f"灵感「{snippet}」状态「{status}」不在约定取值内"
            )
        if status == cfg["vocab"]["idea"]["pending"]:
            pending.append(row)

    old = [r for r in pending if (a := age_days(common.pick(r, *COL_DATE), today)) and a > 90]
    if old:
        problems.append(
            f"{len(old)} pending idea(s) older than 90 days — triage them (promote / merge / drop)"
            if is_en
            else f"有 {len(old)} 条灵感待判超过 90 天，建议这批一次性判掉（升格 / 合并 / 弃）"
        )
    return problems, {"total": len(rows), "pending": len(pending), "stale": len(old)}


def check_equipment(cfg: dict, today: date, lang: str | None = None) -> tuple[list[str], dict]:
    is_en = (common.normalize_lang(lang) or cfg.get("language", "zh")) == "en"
    problems: list[str] = []
    rows = common.table_rows(cfg["paths"]["equipment"], (COL_EQUIP_NAME,), common.SEC_EQUIPMENT)
    due: list[str] = []
    broken: list[str] = []
    for row in rows:
        name = common.pick(row, *COL_EQUIP_NAME)
        status = common.pick(row, *COL_STATUS)
        if status and status not in vocab_statuses(cfg, "equipment"):
            problems.append(
                f"Equipment '{name}': status '{status}' is not in configured equipment vocabulary"
                if is_en
                else f"设备「{name}」状态「{status}」不在约定取值内"
            )
        if status == cfg["vocab"]["equipment"]["repair"]:
            broken.append(name)
        if status == cfg["vocab"]["equipment"]["retired"]:
            continue
        for column, value in row.items():
            if not _is_next_col(column):
                continue
            target = common.parse_month(value)
            if target and (target[0], target[1]) <= (today.year, today.month):
                due.append(
                    f"{name} ({column} {target[0]}-{target[1]:02d})"
                    if is_en
                    else f"{name}（{column} {target[0]}-{target[1]:02d}）"
                )
    if due:
        problems.append(
            "Periodic actions due: " + ", ".join(due)
            if is_en
            else "定期动作到期：" + "、".join(due)
        )
    return problems, {"total": len(rows), "due": len(due), "in_repair": broken}


UPGRADE_TARGETS = {
    "team": ("TEAM.md", common.SEC_TEAM),
    "alumni": ("ALUMNI.md", common.SEC_ALUMNI),
    "ideas": ("IDEAS.md", common.SEC_IDEAS),
    "equipment": ("EQUIPMENT.md", common.SEC_EQUIPMENT),
    "projects_index": ("PROJECT_INDEX.md", common.SEC_PROJECTS_ACTIVE),
}

COLUMN_ALIASES = {
    "学生": "负责人",
    "owner": "Lead",
    "expected graduation": "Expected Grad",
    "dir": "Folder",
}


def norm_col(name: str) -> str:
    base = name.split("（")[0].split("(")[0].strip()
    return COLUMN_ALIASES.get(base, COLUMN_ALIASES.get(base.lower(), base))


def report_upgrade(cfg: dict, lang: str | None = None) -> int:
    use_lang = common.normalize_lang(lang) or cfg.get("language", "zh")
    is_en = use_lang == "en"
    tpl_root = Path(__file__).resolve().parent.parent / "assets" / "templates"
    tpl_dir = (tpl_root / "en") if is_en else tpl_root
    total = 0
    print("# Schema Upgrade Check: Data Files vs. Templates\n" if is_en else "# 升级检查：数据文件与模板的列差异\n")
    for key, (tpl_name, sections) in UPGRADE_TARGETS.items():
        data_path = cfg["paths"][key]
        tpl_head = common.table_header(tpl_dir / tpl_name, sections)
        data_head = common.table_header(data_path, sections)
        if not tpl_head or not data_head:
            print(
                f"- {data_path.name}: could not read header (skipping — check section heading)"
                if is_en
                else f"- {data_path.name}：读不到表头，跳过（检查小节标题是否被改过）"
            )
            continue
        data_cols = {norm_col(c).lower() for c in data_head}
        missing = [c for c in (norm_col(c) for c in tpl_head) if c.lower() not in data_cols]
        if missing:
            total += len(missing)
            print(f"\n{data_path}")
            if is_en:
                print(f"  Missing columns: {' / '.join(missing)}")
                print("  Fix: add them to the header matching the template; fill existing rows with —")
            else:
                print(f"  缺列：{' / '.join(missing)}")
                print("  做法：照模板把列名加进表头，旧数据填 —（不必重填历史）")
    if total == 0:
        print("Data files match the current templates." if is_en else "数据文件与当前模板一致，不需要加列。")
    else:
        print(
            f"\n{total} column(s) missing. Re-run lab_check.py after updating."
            if is_en
            else f"\n共 {total} 列。加完再跑一次 lab_check.py，确认没有新的不一致。"
        )
    return 0


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--as-of", dest="as_of", help="YYYY-MM (default: today)")
    ap.add_argument("--config", help="Path to lab.config.json")
    ap.add_argument("--lang", choices=list(common.SUPPORTED_LANGS), default=None, help="Output language: zh or en")
    ap.add_argument("--stale-days", dest="stale_days", type=int, default=120)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--upgrade", action="store_true", help="Compare data headers against templates")
    args = ap.parse_args()

    try:
        cfg = common.load_config(args.config, lang_override=args.lang)
    except SystemExit as exc:
        print(str(exc))
        return 2

    lang = cfg["language"]
    is_en = lang == "en"

    today = date.today()
    as_of = common.parse_month(args.as_of) if args.as_of else (today.year, today.month)
    if not as_of:
        raise SystemExit("--as-of must use YYYY-MM format" if is_en else "--as-of 需要 YYYY-MM 形式")

    if args.upgrade:
        return report_upgrade(cfg, lang=lang)

    missing = [
        f"{key} → {path}"
        for key, path in cfg["paths"].items()
        if key not in ("projects_root", "group_standards") and not path.exists()
    ]
    structure_problems = [
        (f"Missing file: {m}" if is_en else f"文件缺失：{m}") for m in missing
    ]
    if cfg.get("group_standards_explicit") and not cfg["paths"]["group_standards"].exists():
        structure_problems.append(
            f"Missing directory: group_standards → {cfg['paths']['group_standards']}"
            if is_en
            else f"目录缺失：group_standards → {cfg['paths']['group_standards']}"
        )

    expected_sections = {
        "team": common.SEC_TEAM,
        "alumni": common.SEC_ALUMNI,
        "ideas": common.SEC_IDEAS,
        "equipment": common.SEC_EQUIPMENT,
        "projects_index": common.SEC_PROJECTS_ACTIVE,
    }
    for key, sections in expected_sections.items():
        target = cfg["paths"][key]
        if target.exists() and not common.has_section(target, sections):
            hint = sections[1] if (is_en and len(sections) > 1) else sections[0]
            structure_problems.append(
                f"{target.name} is missing '## {hint}' section: table lookup falls back to full file"
                if is_en
                else f"{target.name} 缺「## {sections[0]}」小节：表格定位会退回全文扫描，可能读到别的表"
            )

    people = common.check_people(cfg, as_of, lang=lang)
    proj_problems, projects = check_projects(cfg, today, args.stale_days, lang=lang)
    ideas_problems, ideas = check_ideas(cfg, today, lang=lang)
    equip_problems, equipment = check_equipment(cfg, today, lang=lang)
    sanity_problems, equip_tips = lab_equip.audit(cfg, (today.year, today.month), lang=lang)
    proto_problems, proto_tips, protocols = lab_protocol.audit_standards(
        cfg["paths"]["group_standards"], lang=lang
    )

    all_problems = (
        structure_problems
        + people["problems"]
        + proj_problems
        + ideas_problems
        + equip_problems
        + sanity_problems
        + proto_problems
    )
    all_tips = equip_tips + proto_tips

    if args.json:
        print(
            json.dumps(
                {
                    "language": lang,
                    "config": str(cfg["config_file"]),
                    "config_source": common.format_source(cfg["source"], lang),
                    "root": str(cfg["root"]),
                    "as_of": f"{as_of[0]}-{as_of[1]:02d}",
                    "problems": all_problems,
                    "tips": all_tips,
                    "counts": {
                        "students": len(people["rows"]),
                        "alumni": len(people["alumni"]),
                        "projects": len(projects),
                        "ideas": ideas,
                        "equipment": equipment,
                        "protocols": len(protocols),
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if all_problems else 0

    mode = cfg["collaboration"]["mode"]
    if is_en:
        print("# Lab Health Check\n")
        print(f"Config: {cfg['config_file']}")
        print(f"Source: {common.format_source(cfg['source'], 'en')}")
        print(f"Root: {cfg['root']}")
        print(f"Collaboration mode: {mode} ({common.collab_desc(mode, 'en')})")
        print(f"As of: {as_of[0]}-{as_of[1]:02d}\n")
        print(
            f"Active {len(people['rows'])} · Alumni {len(people['alumni'])} · "
            f"Projects {len(projects)} · Ideas {ideas['total']} (pending {ideas['pending']}) · "
            f"Equipment {equipment['total']} · Group Protocols {len(protocols)}\n"
        )
        if people["counts"]:
            print("Year distribution: " + " · ".join(f"{k} {v}" for k, v in sorted(people["counts"].items())) + "\n")
        if equipment["in_repair"]:
            print(cfg["vocab"]["equipment"]["repair"] + ": " + ", ".join(equipment["in_repair"]) + "\n")
        if all_tips:
            print("## Notes (non-blocking)\n")
            for tip in all_tips:
                print(f"- {tip}")
            print()
        if all_problems:
            print("## Action Needed\n")
            seen = set()
            for p in all_problems:
                if p in seen:
                    continue
                seen.add(p)
                print(f"- {p}")
            return 1
        print("No issues found.")
        return 0

    print("# 实验室体检\n")
    print(f"配置：{cfg['config_file']}")
    print(f"来源：{cfg['source']}")
    print(f"根目录：{cfg['root']}")
    print(f"协作模式：{mode}（{common.collab_desc(mode, 'zh')}）")
    print(f"口径：按 {as_of[0]}-{as_of[1]:02d} 重算\n")
    print(
        f"在校 {len(people['rows'])} 人 · 已毕业 {len(people['alumni'])} 人 · "
        f"课题 {len(projects)} 个 · 灵感 {ideas['total']} 条（待判 {ideas['pending']}） · "
        f"设备 {equipment['total']} 台 · 组内标准 {len(protocols)} 份\n"
    )
    if people["counts"]:
        print("年级分布：" + " · ".join(f"{k} {v}" for k, v in sorted(people["counts"].items())) + "\n")
    if equipment["in_repair"]:
        print(cfg["vocab"]["equipment"]["repair"] + "：" + "、".join(equipment["in_repair"]) + "\n")
    if all_tips:
        print("## 仅供参考（不影响退出码）\n")
        for tip in all_tips:
            print(f"- {tip}")
        print()
    if all_problems:
        print("## 需要处理\n")
        seen = set()
        for p in all_problems:
            if p in seen:
                continue
            seen.add(p)
            print(f"- {p}")
        return 1
    print("没有发现问题。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
