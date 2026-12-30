#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""设备周期助手：给新设备提建议周期，或审计台账里可疑的周期。

用户填写的值永远优先；这里只在「明显不合理」时开口。

    python lab_equip.py --name 正置荧光显微镜
    python lab_equip.py --name 电子天平 --base 2026-03
    python lab_equip.py --audit
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import lab_common as common

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULTS = SKILL_DIR / "assets" / "equipment-defaults.json"


def load_rules() -> list[dict]:
    if not DEFAULTS.exists():
        return []
    return json.loads(DEFAULTS.read_text(encoding="utf-8")).get("rules", [])


def match_rule(name: str, category: str = "") -> dict | None:
    text = f"{name} {category}".lower()
    for rule in load_rules():
        if any(k.lower() in text for k in rule["keywords"]):
            return rule
    return None


def add_months(year: int, month: int, n: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + n
    return total // 12, total % 12 + 1


def audit(cfg: dict, today: tuple[int, int]) -> tuple[list[str], list[str]]:
    """返回 (problems, tips)。日期倒挂算问题；周期可疑只算提示。"""
    problems: list[str] = []
    tips: list[str] = []
    rows = common.table_rows(cfg["paths"]["equipment"], ("名称",), ("台账",))

    for row in rows:
        name = common.pick(row, "名称")
        category = common.pick(row, "类别")
        if common.pick(row, "状态") == cfg["vocab"]["equipment"]["retired"]:
            continue
        for column, value in row.items():
            if not column.startswith("下次"):
                continue
            nxt = common.parse_month(value)
            if not nxt:
                continue
            out = common.months_until(nxt, today)

            if out > 36:
                tips.append(f"{name}：{column} 距今 {out} 个月，多半写错了年份")
            if out < -12:
                tips.append(f"{name}：{column} 已过 {-out} 个月，可能早做过了但没记")

            suffix = column[2:]
            last = common.parse_month(common.pick(row, "上次" + suffix))
            if not last:
                continue
            span = common.months_until(nxt, last)
            if span <= 0:
                problems.append(f"{name}：{column}（{nxt[0]}-{nxt[1]:02d}）早于「上次{suffix}」，日期倒挂")
                continue
            rule = match_rule(name, category)
            # 只比语义相同的列：规则说的是「下次维护」，就别拿「下次校准」的间隔去比
            if rule and rule["column"][2:] == suffix:
                ref = rule["months"]
                if span < ref / 4 or span > ref * 4:
                    tips.append(
                        f"{name}：{column} 间隔 {span} 个月，与惯例 {ref} 个月差得较远"
                        f"（惯例只是参考，你有依据就保留）"
                    )
    return problems, tips


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--name", help="设备名称，用于匹配建议周期")
    ap.add_argument("--category", default="", help="类别，可选")
    ap.add_argument("--base", help="上次时间 YYYY-MM；默认从今天起算")
    ap.add_argument("--audit", action="store_true", help="审计整个台账")
    ap.add_argument("--config", help="配置文件路径")
    args = ap.parse_args()

    if args.audit:
        cfg = common.load_config(args.config)
        today = common.today_pair()
        problems, tips = audit(cfg, today)
        if problems:
            print("## 需要处理\n")
            for p in problems:
                print(f"- {p}")
        if tips:
            print("## 仅供参考\n")
            for t in tips:
                print(f"- {t}")
        if not problems and not tips:
            print("台账里的周期没发现问题。")
        return 1 if problems else 0

    if not args.name:
        raise SystemExit("给一个 --name，或用 --audit 审计台账")

    rule = match_rule(args.name, args.category)
    if not rule:
        print(f"「{args.name}」没有匹配到已知类别，无法推断周期。")
        print("请自己定一个：写清列名（下次校准 / 下次维护 / 下次检定 / 下次年检）与具体日期。")
        print("原则：宁可写具体日期，不要写「半年一次」——脚本算不出来。")
        return 0

    base = common.parse_month(args.base) if args.base else common.today_pair()
    if not base:
        raise SystemExit("--base 需要 YYYY-MM 形式")
    due = add_months(base[0], base[1], rule["months"])

    print(f"名称：{args.name}")
    if args.category:
        print(f"类别：{args.category}")
    print(f"建议：{rule['column']} · 每 {rule['months']} 个月")
    print(f"依据：{rule['basis']}（置信度：{rule['confidence']}）")
    print(f"从 {base[0]}-{base[1]:02d} 起算 → {due[0]}-{due[1]:02d}")
    print()
    print("这只是起点，不是规定。你填了就按你填的算，脚本只在明显不合理时提示。")
    if rule["confidence"] == "可选":
        print("这类设备可以干脆不填周期（写 —），没有校准要求时别为了填而填。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
