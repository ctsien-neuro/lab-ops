#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全库体检：配置、人员、课题索引、灵感、设备、组内标准一次过一遍。只读。

    python lab_check.py
    python lab_check.py --as-of 2027-07     # 复盘历史漏跑
    python lab_check.py --stale-days 90     # 调整「太久没更新」的阈值
    python lab_check.py --json              # 机器可读

退出码 0 = 没问题，1 = 有问题，2 = 配置缺失。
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


def vocab_statuses(cfg: dict, key: str) -> set[str]:
    """状态词表来自配置，实验室可以换成自己的说法。"""
    value = cfg["vocab"][key]
    return set(value.values()) if isinstance(value, dict) else set(value)


def age_days(value: str, today: date) -> int | None:
    m = common.parse_month(value)
    if not m:
        return None
    return (today - date(m[0], m[1], 1)).days


def project_dir(root, owner_raw: str, name: str, dir_hint: str):
    """定位课题目录：优先用索引的「目录」列，其次 负责人/课题名。

    索引里的课题名常是长标题，目录名是短 slug，二者不等价；所以「目录」列才是权威。
    """
    if dir_hint and dir_hint not in common.PLACEHOLDER:
        p = Path(dir_hint)
        return p if p.is_absolute() else (root / p)
    owner = re.sub(r"[（(].*?[)）]", "", owner_raw).strip()
    return root / owner / name


def check_projects(cfg: dict, today: date, stale_days: int) -> tuple[list[str], list[dict]]:
    problems: list[str] = []
    rows_out: list[dict] = []
    index = cfg["paths"]["projects_index"]
    root = cfg["paths"]["projects_root"]
    rows = common.table_rows(index, ("课题名", "状态"), ("课题一览", "课题"))

    for row in rows:
        owner = common.pick(row, "负责人", "学生")
        name = common.pick(row, "课题名")
        status = common.pick(row, "状态")
        updated = common.pick(row, "最后更新")
        pdir = project_dir(root, owner, name, common.pick(row, "目录"))
        archive = pdir / "01-档案.md"

        if not pdir.exists():
            problems.append(
                f"课题「{name}」目录不存在：{pdir}"
                + ("（索引缺「目录」列，按 负责人/课题名 推的，可能对不上）" if not common.pick(row, "目录") else "")
            )
        elif not archive.exists():
            problems.append(f"课题「{name}」缺 01-档案.md：{pdir}")
        if status and status not in vocab_statuses(cfg, "project_status"):
            problems.append(f"课题「{name}」状态「{status}」不在约定取值内")
        age = age_days(updated, today)
        if age is not None and age > stale_days:
            problems.append(f"课题「{name}」最后更新距今 {age} 天，可能已停更或忘了记")

        rows_out.append({"owner": owner, "name": name, "dir": str(pdir), "status": status, "age_days": age})

    # 反向：有目录但索引里没有
    if root.exists():
        indexed = {Path(r["dir"]).resolve() for r in rows_out}
        for owner_dir in root.iterdir():
            if not owner_dir.is_dir() or owner_dir.name.startswith(("_", ".")):
                continue
            for pdir in owner_dir.iterdir():
                if pdir.is_dir() and pdir.resolve() not in indexed:
                    problems.append(f"目录 {pdir} 存在但索引里没有这一行")
    return problems, rows_out


def check_ideas(cfg: dict, today: date) -> tuple[list[str], dict]:
    problems: list[str] = []
    rows = common.table_rows(cfg["paths"]["ideas"], ("想法",), ("想法",))
    pending = []
    for row in rows:
        status = common.pick(row, "状态")
        if status and status not in vocab_statuses(cfg, "idea"):
            problems.append(f"灵感「{common.pick(row, '想法')[:20]}」状态「{status}」不在约定取值内")
        if status == cfg["vocab"]["idea"]["pending"]:
            pending.append(row)

    old = [r for r in pending if (a := age_days(common.pick(r, "日期"), today)) and a > 90]
    if old:
        problems.append(f"有 {len(old)} 条灵感待判超过 90 天，建议这批一次性判掉（升格 / 合并 / 弃）")
    return problems, {"total": len(rows), "pending": len(pending), "stale": len(old)}


def check_equipment(cfg: dict, today: date) -> tuple[list[str], dict]:
    """识别所有「下次*」列（下次校准 / 下次维护 / 下次检定 / 下次年检…），各自算到期。"""
    problems: list[str] = []
    rows = common.table_rows(cfg["paths"]["equipment"], ("名称",), ("台账",))
    due: list[str] = []
    broken: list[str] = []
    for row in rows:
        name = common.pick(row, "名称")
        status = common.pick(row, "状态")
        if status and status not in vocab_statuses(cfg, "equipment"):
            problems.append(f"设备「{name}」状态「{status}」不在约定取值内")
        if status == cfg["vocab"]["equipment"]["repair"]:
            broken.append(name)
        if status == cfg["vocab"]["equipment"]["retired"]:
            continue
        for column, value in row.items():
            if not column.startswith("下次"):
                continue
            target = common.parse_month(value)
            if target and (target[0], target[1]) <= (today.year, today.month):
                due.append(f"{name}（{column} {target[0]}-{target[1]:02d}）")
    if due:
        problems.append("定期动作到期：" + "、".join(due))
    return problems, {"total": len(rows), "due": len(due), "in_repair": broken}


UPGRADE_TARGETS = {
    "team": ("TEAM.md", ("名单",)),
    "alumni": ("ALUMNI.md", ("名录",)),
    "ideas": ("IDEAS.md", ("想法",)),
    "equipment": ("EQUIPMENT.md", ("台账",)),
    "projects_index": ("PROJECT_INDEX.md", ("课题一览", "课题")),
}


COLUMN_ALIASES = {"学生": "负责人"}


def norm_col(name: str) -> str:
    base = name.split("（")[0].split("(")[0].strip()
    return COLUMN_ALIASES.get(base, base)


def report_upgrade(cfg: dict) -> int:
    """对比模板与数据文件的表头，列出缺失的列。升级技能后用这个查漏。"""
    tpl_dir = Path(__file__).resolve().parent.parent / "assets" / "templates"
    total = 0
    print("# 升级检查：数据文件与模板的列差异\n")
    for key, (tpl_name, sections) in UPGRADE_TARGETS.items():
        data_path = cfg["paths"][key]
        tpl_head = common.table_header(tpl_dir / tpl_name, sections)
        data_head = common.table_header(data_path, sections)
        if not tpl_head or not data_head:
            print(f"- {data_path.name}：读不到表头，跳过（检查小节标题是否被改过）")
            continue
        data_cols = {norm_col(c) for c in data_head}
        missing = [c for c in (norm_col(c) for c in tpl_head) if c not in data_cols]
        if missing:
            total += len(missing)
            print(f"\n{data_path}")
            print(f"  缺列：{' / '.join(missing)}")
            print("  做法：照模板把列名加进表头，旧数据填 —（不必重填历史）")
    if total == 0:
        print("数据文件与当前模板一致，不需要加列。")
    else:
        print(f"\n共 {total} 列。加完再跑一次 lab_check.py，确认没有新的不一致。")
    return 0


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--as-of", dest="as_of", help="YYYY-MM，默认今天")
    ap.add_argument("--config", help="配置文件路径")
    ap.add_argument("--stale-days", dest="stale_days", type=int, default=120)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--upgrade", action="store_true", help="对比模板，列出你的数据文件缺哪些新列")
    args = ap.parse_args()

    try:
        cfg = common.load_config(args.config)
    except SystemExit as exc:
        print(str(exc))
        return 2

    today = date.today()
    as_of = common.parse_month(args.as_of) if args.as_of else (today.year, today.month)
    if not as_of:
        raise SystemExit("--as-of 需要 YYYY-MM 形式")

    if args.upgrade:
        return report_upgrade(cfg)

    missing = [
        f"{key} → {path}"
        for key, path in cfg["paths"].items()
        if key not in ("projects_root", "group_standards") and not path.exists()
    ]
    structure_problems = [f"文件缺失：{m}" for m in missing]
    if cfg.get("group_standards_explicit") and not cfg["paths"]["group_standards"].exists():
        structure_problems.append(f"目录缺失：group_standards → {cfg['paths']['group_standards']}")

    expected_sections = {
        "team": ("名单",),
        "alumni": ("名录",),
        "ideas": ("想法",),
        "equipment": ("台账",),
        "projects_index": ("课题一览", "课题"),
    }
    for key, sections in expected_sections.items():
        target = cfg["paths"][key]
        if target.exists() and not common.has_section(target, sections):
            structure_problems.append(
                f"{target.name} 缺「## {sections[0]}」小节：表格定位会退回全文扫描，可能读到别的表"
            )

    people = common.check_people(cfg, as_of)
    proj_problems, projects = check_projects(cfg, today, args.stale_days)
    ideas_problems, ideas = check_ideas(cfg, today)
    equip_problems, equipment = check_equipment(cfg, today)
    sanity_problems, equip_tips = lab_equip.audit(cfg, (today.year, today.month))
    proto_problems, proto_tips, protocols = lab_protocol.audit_standards(cfg["paths"]["group_standards"])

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
                    "config": str(cfg["config_file"]),
                    "config_source": cfg["source"],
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

    print(f"# 实验室体检\n")
    print(f"配置：{cfg['config_file']}")
    print(f"来源：{cfg['source']}")
    print(f"根目录：{cfg['root']}")
    mode = cfg["collaboration"]["mode"]
    print(f"协作模式：{mode}（{common.COLLAB_MODES.get(mode, '未知')}）")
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
