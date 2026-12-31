#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Archive a completed project: move its folder into _archive and update the index.

Preview-only by default; pass --apply to actually move the folder and edit the index.

    python lab_archive.py --project alice/sleep-spindles --date 2027-06
    python lab_archive.py --project 张三/痛觉敏化 --date 2027-06 --output "论文一篇" --apply
"""

from __future__ import annotations

import argparse
import shutil
from datetime import date, datetime
from pathlib import Path

import lab_common as common

ACTIVE_SECTIONS = common.SEC_PROJECTS_ACTIVE
DONE_SECTIONS = common.SEC_PROJECTS_DONE

COL_OWNER = ("负责人", "学生", "Lead", "Owner")
COL_NAME = ("课题名", "Project", "Title")
COL_DIR = ("目录", "Folder", "Dir")


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def row_for(header: list[str], values: dict[str, str]) -> str:
    out = []
    for column in header:
        low_col = column.lower()
        key = next((k for k in values if low_col.startswith(k.lower())), None)
        out.append(values.get(key, "—") if key else "—")
    return "| " + " | ".join(out) + " |"


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--project", required=True, help="<lead>/<slug> or the exact Folder column value")
    ap.add_argument("--date", default=None, help="Completion month YYYY-MM (default: current month)")
    ap.add_argument("--output", default="—", help="Outputs (e.g., paper, patent)")
    ap.add_argument("--apply", action="store_true", help="Actually move the folder and update the index")
    ap.add_argument("--config", help="Path to lab.config.json")
    ap.add_argument("--lang", choices=list(common.SUPPORTED_LANGS), default=None, help="Output language: zh or en")
    args = ap.parse_args()

    cfg = common.load_config(args.config, lang_override=args.lang)
    is_en = cfg["language"] == "en"
    index = cfg["paths"]["projects_index"]
    root = cfg["paths"]["projects_root"]
    text = index.read_text(encoding="utf-8")
    lines = text.splitlines()

    active = common.section_bounds(text, ACTIVE_SECTIONS)
    done = common.section_bounds(text, DONE_SECTIONS)
    if active is None:
        raise SystemExit(
            f"Missing '## Active Projects' / '## 课题一览' section in {index}"
            if is_en
            else f"索引里没有「## 课题一览」小节：{index}"
        )
    if done is None:
        raise SystemExit(
            f"Missing '## Completed Projects' / '## 已结题' section in {index}"
            if is_en
            else f"索引里没有「## 已结题」小节：{index}"
        )

    header: list[str] | None = None
    hit_line: int | None = None
    hit_row: dict[str, str] = {}
    for i in range(active[0], active[1]):
        line = lines[i]
        if not line.strip().startswith("|"):
            continue
        values = cells(line)
        if header is None:
            header = values
            continue
        if set(values[0]) <= set("|-: "):
            continue
        row = dict(zip(header, values))
        owner = common.pick(row, *COL_OWNER).replace("（", "(").split("(")[0].strip()
        name = common.pick(row, *COL_NAME)
        dirhint = common.pick(row, *COL_DIR)
        candidates = {f"{owner}/{name}", dirhint, dirhint.replace("/", "\\")}
        if args.project in candidates or (dirhint and args.project == Path(dirhint).name):
            hit_line, hit_row = i, row
            break

    if hit_line is None:
        raise SystemExit(
            f"No row matching '{args.project}' in active projects table. Check --project against Folder or lead/project."
            if is_en
            else f"「课题一览」里没有匹配 {args.project} 的行。检查 --project 是否与「目录」列或 负责人/课题名 一致。"
        )

    owner_clean = common.pick(hit_row, *COL_OWNER).replace("（", "(").split("(")[0].strip()
    name = common.pick(hit_row, *COL_NAME)
    dirhint = common.pick(hit_row, *COL_DIR)
    src = (root / dirhint) if dirhint and dirhint not in common.PLACEHOLDER else (root / owner_clean / name)
    dst = root / "_archive" / f"{src.parent.name}-{src.name}"

    if not src.exists():
        raise SystemExit(f"Project folder not found: {src}" if is_en else f"课题目录不存在：{src}")
    if dst.exists():
        raise SystemExit(
            f"Archive destination already exists; check manually: {dst}"
            if is_en
            else f"归档目标已存在，先人工确认：{dst}"
        )

    month = args.date or date.today().strftime("%Y-%m")

    done_header: list[str] | None = None
    done_sep: int | None = None
    done_last: int | None = None
    placeholder_rows: list[int] = []
    for i in range(done[0], done[1]):
        line = lines[i]
        if not line.strip().startswith("|"):
            continue
        values = cells(line)
        if done_header is None:
            done_header = values
            continue
        if set(values[0]) <= set("|-: "):
            done_sep = i
            continue
        done_last = i
        if values[0] in common.PLACEHOLDER:
            placeholder_rows.append(i)
    if done_header is None:
        raise SystemExit(
            f"No table found under completed projects section in {index}"
            if is_en
            else f"「已结题」小节里没有表格：{index}"
        )

    values = {
        "学生": owner_clean,
        "负责人": owner_clean,
        "Lead": owner_clean,
        "Owner": owner_clean,
        "课题名": name,
        "Project": name,
        "结题时间": month,
        "Completed": month,
        "产出": args.output,
        "Outputs": args.output,
        "目录": f"_archive/{dst.name}",
        "Folder": f"_archive/{dst.name}",
        "Dir": f"_archive/{dst.name}",
    }
    new_row = row_for(done_header, values)

    if is_en:
        print(f"Project folder: {src}")
        print(f"Archive to:     {dst}")
        print("Index change:   move row from Active Projects → Completed Projects")
        print(f"                {new_row}")
    else:
        print(f"课题目录：{src}")
        print(f"归档到：  {dst}")
        print("索引行：  从「课题一览」移除 → 追加到「已结题」")
        print(f"           {new_row}")

    if not args.apply:
        print("\nPreview only. Pass --apply to execute." if is_en else "\n这是预览。确认无误后加 --apply 执行。")
        return 0

    dst.parent.mkdir(parents=True, exist_ok=True)
    backup = index.with_name(f"{index.name}.bak-{datetime.now():%Y%m%d-%H%M%S}")
    backup.write_text(text, encoding="utf-8")
    shutil.move(str(src), str(dst))

    if placeholder_rows:
        target, replace = placeholder_rows[0], True
    else:
        target, replace = ((done_last + 1) if done_last is not None else (done_sep + 1)), False

    del lines[hit_line]
    if target > hit_line:
        target -= 1
    if replace:
        lines[target] = new_row
    else:
        lines.insert(target, new_row)

    today = date.today().strftime("%Y-%m-%d")
    for i, line in enumerate(lines):
        if line.startswith("最后更新："):
            lines[i] = f"最后更新：{today}"
            break
        if line.lower().startswith("last updated:"):
            lines[i] = f"Last Updated: {today}"
            break

    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if is_en:
        print("\nArchived and index updated.")
        print(f"Index backup saved: {backup.name}")
        print("Reminder: add a short closure note (outputs, open items, data location) in the project record.")
    else:
        print("\n已归档，索引已更新。")
        print(f"索引改前的原文已备份：{backup.name}（要回滚就把它拷回去）")
        print("别忘了：课题档案里补一句结题说明（产出、遗留问题、数据在哪）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
