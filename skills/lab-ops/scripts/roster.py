#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only roster check: recompute program years and flag inconsistencies.

    python roster.py
    python roster.py --as-of 2027-07
    python roster.py --lang en
"""

from __future__ import annotations

import argparse

import lab_common as common


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--as-of", dest="as_of", help="YYYY-MM (default: today)")
    ap.add_argument("--config", help="Path to lab.config.json")
    ap.add_argument("--lang", choices=list(common.SUPPORTED_LANGS), default=None, help="Output language: zh or en")
    args = ap.parse_args()

    cfg = common.load_config(args.config, lang_override=args.lang)
    lang = cfg["language"]
    is_en = lang == "en"
    as_of = common.parse_month(args.as_of) if args.as_of else common.today_pair()
    if not as_of:
        raise SystemExit("--as-of must use YYYY-MM format" if is_en else "--as-of 需要 YYYY-MM 形式")

    if is_en:
        print(f"Config: {cfg['config_file']} ({common.format_source(cfg['source'], 'en')})\n")
    else:
        print(f"配置：{cfg['config_file']}（{cfg['source']}）\n")

    text, problems = common.report_people(cfg, as_of, lang=lang)
    print(text)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
