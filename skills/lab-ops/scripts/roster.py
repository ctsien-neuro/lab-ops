#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""名单体检：只读，重算年级并列出所有不一致。

    python roster.py                 # 按今天
    python roster.py --as-of 2027-07 # 复盘历史
    python roster.py --config X      # 指定配置

退出码 0 = 没问题，1 = 有需要处理的问题。
"""

from __future__ import annotations

import argparse

import lab_common as common


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--as-of", dest="as_of", help="YYYY-MM，默认今天")
    ap.add_argument("--config", help="配置文件路径")
    args = ap.parse_args()

    cfg = common.load_config(args.config)
    as_of = common.parse_month(args.as_of) if args.as_of else common.today_pair()
    if not as_of:
        raise SystemExit("--as-of 需要 YYYY-MM 形式")

    print(f"配置：{cfg['config_file']}（{cfg['source']}）\n")

    text, problems = common.report_people(cfg, as_of)
    print(text)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
