#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Equipment interval helper: suggest intervals or audit suspicious ledger dates.

User values always take precedence; the script only speaks up when a date looks off.

    python lab_equip.py --name "Confocal Microscope" --lang en
    python lab_equip.py --name 电子天平 --base 2026-03
    python lab_equip.py --audit
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import lab_common as common

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULTS = SKILL_DIR / "assets" / "equipment-defaults.json"

COL_NAME = ("名称", "Name")
COL_CATEGORY = ("类别", "Category")
COL_STATUS = ("状态", "Status")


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


def _next_suffix(column: str) -> tuple[str, str] | None:
    """Return (kind, suffix) if column represents a 'Next ...' periodic column."""
    if column.startswith("下次"):
        return "zh", column[2:]
    if column.lower().startswith("next "):
        return "en", column[5:].strip()
    return None


def _find_last_value(row: dict[str, str], kind: str, suffix: str) -> str:
    if kind == "zh":
        val = common.pick(row, "上次" + suffix)
        if val:
            return val
        return ""
    target = ("last " + suffix).lower()
    for k, v in row.items():
        if k.lower().startswith(target):
            return v
    return ""


def _rule_matches_column(rule: dict, kind: str, suffix: str) -> bool:
    if kind == "zh":
        return rule.get("column", "")[2:] == suffix
    col_en = rule.get("column_en", "")
    return col_en.lower().startswith("next ") and col_en[5:].strip().lower() == suffix.lower()


def audit(cfg: dict, today: tuple[int, int], lang: str | None = None) -> tuple[list[str], list[str]]:
    """Return (problems, tips). Reversed dates are errors; unusual spans are tips."""
    is_en = (common.normalize_lang(lang) or cfg.get("language", "zh")) == "en"
    problems: list[str] = []
    tips: list[str] = []
    rows = common.table_rows(cfg["paths"]["equipment"], (COL_NAME,), common.SEC_EQUIPMENT)

    for row in rows:
        name = common.pick(row, *COL_NAME)
        category = common.pick(row, *COL_CATEGORY)
        if common.pick(row, *COL_STATUS) == cfg["vocab"]["equipment"]["retired"]:
            continue
        for column, value in row.items():
            parsed_col = _next_suffix(column)
            if not parsed_col:
                continue
            kind, suffix = parsed_col
            nxt = common.parse_month(value)
            if not nxt:
                continue
            out = common.months_until(nxt, today)

            if out > 36:
                tips.append(
                    f"{name}: {column} is {out} months away — double-check the year"
                    if is_en
                    else f"{name}：{column} 距今 {out} 个月，多半写错了年份"
                )
            if out < -12:
                tips.append(
                    f"{name}: {column} was {-out} months ago — may be completed but unrecorded"
                    if is_en
                    else f"{name}：{column} 已过 {-out} 个月，可能早做过了但没记"
                )

            last = common.parse_month(_find_last_value(row, kind, suffix))
            if not last:
                continue
            span = common.months_until(nxt, last)
            if span <= 0:
                last_label = f"Last {suffix}" if kind == "en" else f"上次{suffix}"
                problems.append(
                    f"{name}: {column} ({nxt[0]}-{nxt[1]:02d}) is earlier than '{last_label}' (reversed dates)"
                    if is_en
                    else f"{name}：{column}（{nxt[0]}-{nxt[1]:02d}）早于「上次{suffix}」，日期倒挂"
                )
                continue
            rule = match_rule(name, category)
            if rule and _rule_matches_column(rule, kind, suffix):
                ref = rule["months"]
                if span < ref / 4 or span > ref * 4:
                    tips.append(
                        f"{name}: {column} interval is {span} month(s) vs typical {ref} (advisory only)"
                        if is_en
                        else f"{name}：{column} 间隔 {span} 个月，与惯例 {ref} 个月差得较远"
                        f"（惯例只是参考，你有依据就保留）"
                    )
    return problems, tips


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--name", help="Instrument name for interval suggestion")
    ap.add_argument("--category", default="", help="Optional category")
    ap.add_argument("--base", help="Last action date YYYY-MM (default: today)")
    ap.add_argument("--audit", action="store_true", help="Audit the entire equipment ledger")
    ap.add_argument("--config", help="Path to lab.config.json")
    ap.add_argument("--lang", choices=list(common.SUPPORTED_LANGS), default=None, help="Output language: zh or en")
    args = ap.parse_args()

    if args.audit:
        cfg = common.load_config(args.config, lang_override=args.lang)
        lang = cfg["language"]
        is_en = lang == "en"
        today = common.today_pair()
        problems, tips = audit(cfg, today, lang=lang)
        if problems:
            print("## Action Needed\n" if is_en else "## 需要处理\n")
            for p in problems:
                print(f"- {p}")
        if tips:
            print("## Notes\n" if is_en else "## 仅供参考\n")
            for t in tips:
                print(f"- {t}")
        if not problems and not tips:
            print("No interval issues found." if is_en else "台账里的周期没发现问题。")
        return 1 if problems else 0

    lang = common.normalize_lang(args.lang)
    if not lang and args.config:
        try:
            lang = common.load_config(args.config)["language"]
        except SystemExit:
            pass
    if not lang:
        lang = common.detect_system_lang()
    is_en = lang == "en"

    if not args.name:
        raise SystemExit("Provide --name or use --audit" if is_en else "给一个 --name，或用 --audit 审计台账")

    rule = match_rule(args.name, args.category)
    if not rule:
        if is_en:
            print(f"No default interval matched for '{args.name}'.")
            print("Set a concrete column name (Next Calibration / Next Maintenance / Next Inspection) and YYYY-MM date.")
        else:
            print(f"「{args.name}」没有匹配到已知类别，无法推断周期。")
            print("请自己定一个：写清列名（下次校准 / 下次维护 / 下次检定 / 下次年检）与具体日期。")
            print("原则：宁可写具体日期，不要写「半年一次」——脚本算不出来。")
        return 0

    base = common.parse_month(args.base) if args.base else common.today_pair()
    if not base:
        raise SystemExit("--base must use YYYY-MM format" if is_en else "--base 需要 YYYY-MM 形式")
    due = add_months(base[0], base[1], rule["months"])

    if is_en:
        print(f"Name: {args.name}")
        if args.category:
            print(f"Category: {args.category}")
        print(f"Suggested: {rule.get('column_en', rule['column'])} · every {rule['months']} month(s)")
        print(f"Basis: {rule.get('basis_en', rule['basis'])} (confidence: {rule.get('confidence_en', rule['confidence'])})")
        print(f"From {base[0]}-{base[1]:02d} → {due[0]}-{due[1]:02d}")
        print()
        print("Advisory starting point only; user-entered values always take precedence.")
        if rule.get("confidence") == "可选":
            print("This category may be left blank (—) if no scheduled calibration applies.")
        return 0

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
