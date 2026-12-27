#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""课题结题：课题目录移进 _archive，索引里从「课题一览」挪到「已结题」。

默认只预览，加 --apply 才动文件。目录和索引是一起变的，先看清楚再执行。

    python lab_archive.py --project 张三/痛觉敏化 --date 2027-06
    python lab_archive.py --project 张三/痛觉敏化 --date 2027-06 --output "论文一篇" --apply
"""

from __future__ import annotations

import argparse
import shutil
from datetime import date
from pathlib import Path

import lab_common as common

ACTIVE_SECTIONS = ("课题一览", "课题")
DONE_SECTIONS = ("已结题",)


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def row_for(header: list[str], values: dict[str, str]) -> str:
    out = []
    for column in header:
        key = next((k for k in values if column.startswith(k)), None)
        out.append(values.get(key, "—") if key else "—")
    return "| " + " | ".join(out) + " |"


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--project", required=True, help="<负责人>/<课题目录名>，或索引「目录」列的完整值")
    ap.add_argument("--date", default=None, help="结题年月 YYYY-MM，默认本月")
    ap.add_argument("--output", default="—", help="产出，例如「论文一篇」「专利一件」")
    ap.add_argument("--apply", action="store_true", help="真的移动并改索引（默认只预览）")
    ap.add_argument("--config", help="配置文件路径")
    args = ap.parse_args()

    cfg = common.load_config(args.config)
    index = cfg["paths"]["projects_index"]
    root = cfg["paths"]["projects_root"]
    text = index.read_text(encoding="utf-8")
    lines = text.splitlines()

    active = common.section_bounds(text, ACTIVE_SECTIONS)
    done = common.section_bounds(text, DONE_SECTIONS)
    if active is None:
        raise SystemExit(f"索引里没有「## 课题一览」小节：{index}")
    if done is None:
        raise SystemExit(f"索引里没有「## 已结题」小节：{index}")

    # 在「课题一览」里找到这一行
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
        owner = common.pick(row, "负责人", "学生").replace("（", "(").split("(")[0].strip()
        name = common.pick(row, "课题名")
        dirhint = common.pick(row, "目录")
        candidates = {f"{owner}/{name}", dirhint, dirhint.replace("/", "\\")}
        if args.project in candidates or args.project == Path(dirhint).name:
            hit_line, hit_row = i, row
            break

    if hit_line is None:
        raise SystemExit(f"「课题一览」里没有匹配 {args.project} 的行。检查 --project 是否与「目录」列或 负责人/课题名 一致。")

    owner_clean = common.pick(hit_row, "负责人", "学生").replace("（", "(").split("(")[0].strip()
    name = common.pick(hit_row, "课题名")
    dirhint = common.pick(hit_row, "目录")
    src = (root / dirhint) if dirhint and dirhint not in common.PLACEHOLDER else (root / owner_clean / name)
    dst = root / "_archive" / f"{src.parent.name}-{src.name}"

    if not src.exists():
        raise SystemExit(f"课题目录不存在：{src}")
    if dst.exists():
        raise SystemExit(f"归档目标已存在，先人工确认：{dst}")

    month = args.date or date.today().strftime("%Y-%m")

    # 已结题表的表头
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
        raise SystemExit(f"「已结题」小节里没有表格：{index}")

    values = {
        "学生": owner_clean,
        "负责人": owner_clean,
        "课题名": name,
        "结题时间": month,
        "产出": args.output,
        "目录": f"_archive/{dst.name}",
    }
    new_row = row_for(done_header, values)

    print(f"课题目录：{src}")
    print(f"归档到：  {dst}")
    print(f"索引行：  从「课题一览」移除 → 追加到「已结题」")
    print(f"           {new_row}")

    if not args.apply:
        print("\n这是预览。确认无误后加 --apply 执行。")
        return 0

    dst.parent.mkdir(parents=True, exist_ok=True)
    # 改索引前先留原文：这是全库最容易被写坏的一步，必须可回滚
    from datetime import datetime

    backup = index.with_name(f"{index.name}.bak-{datetime.now():%Y%m%d-%H%M%S}")
    backup.write_text(text, encoding="utf-8")
    shutil.move(str(src), str(dst))

    # 先在「已结题」里定好落点（绝对行号），再删活跃行，避免行号被顶偏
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

    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n已归档，索引已更新。")
    print(f"索引改前的原文已备份：{backup.name}（要回滚就把它拷回去）")
    print("别忘了：课题档案里补一句结题说明（产出、遗留问题、数据在哪）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
