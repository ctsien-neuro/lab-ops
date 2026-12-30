#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写前守卫：按实验室选的协作模式，判断这个文件能不能直接改。

模式在 lab.config.json 的 collaboration.mode：
  open     谁都能改，改完留痕
  file     文件级：立项书与组内标准 PI 独占，档案学生可改，课题协议学生写 PI 审
  field    字段级：每节标注谁可改（脚本只提醒，靠标注执行）
  pi-only  只有 PI 写，其他人只读

    python lab_guard.py --path projects/张三/痛觉敏化/00-立项书.md
    python lab_guard.py --path protocols/02-协议-示例标准/02-协议-示例标准.md

退出码 0 = 可以直接写；1 = 需要 PI 确认。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import lab_common as common


def _is_group_protocol(path: Path, cfg: dict | None) -> bool:
    """判断目标路径是否位于第五模块「组内标准（group_standards）」目录下。"""
    if not cfg:
        return False
    gs_dir = cfg["paths"].get("group_standards")
    if not gs_dir:
        return False
    gs_resolved = Path(gs_dir).resolve()
    candidates = [path.expanduser()]
    if not candidates[0].is_absolute():
        candidates = [
            (cfg["root"] / path).resolve(),
            (Path.cwd() / path).resolve(),
        ]
    else:
        candidates = [candidates[0].resolve()]

    for cand in candidates:
        try:
            cand.relative_to(gs_resolved)
            return True
        except ValueError:
            continue
    return False


def decide(mode: str, path: Path, cfg: dict | None = None) -> tuple[bool, str]:
    name = path.name
    if mode == "open":
        return True, "open 模式：谁都能改，改完在「变更记录」留一行即可。"

    if mode == "pi-only":
        return False, "pi-only 模式：这份记录只有 PI 能写。把要改的内容告诉 PI，由 PI 的会话执行。"

    if mode == "file":
        if _is_group_protocol(path, cfg):
            return (
                False,
                "file 模式：组内标准 Protocol 是全组通用规矩，由 PI 定稿/拍板。请把拟定稿或改版内容交给 PI 确认。",
            )
        if name.startswith("00-立项书"):
            return False, "file 模式：「00-立项书」由 PI 独占（定调与改方向）。请把修改意见交给 PI。"
        if name.startswith("01-档案"):
            return True, "file 模式：「01-档案」归执行人（学生）维护，组会前更新。改完记得同步索引。"
        if name.startswith("02-协议"):
            return True, "file 模式：课题内「02-协议」学生写，但需要 PI 审过才能定稿——写完提醒 PI 过一遍。"
        return True, "file 模式：该文件不在独占清单内，按通用约定改完留痕。"

    if mode == "field":
        return True, (
            "field 模式：允许写，但每节归谁看节内标注（如「本节 PI 定稿」「本节学生维护」）。"
            "标注不清就先问，别替别人定稿。"
        )

    return True, f"未知模式 {mode!r}，按 open 处理。"


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--path", required=True, help="准备写入的文件")
    ap.add_argument("--config", help="配置文件路径")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    cfg = common.load_config(args.config)
    mode = cfg["collaboration"]["mode"]
    allowed, reason = decide(mode, Path(args.path), cfg)

    if args.json:
        print(json.dumps({"mode": mode, "path": args.path, "allowed": allowed, "reason": reason}, ensure_ascii=False, indent=2))
    else:
        print(f"协作模式：{mode}（{common.COLLAB_MODES.get(mode, '未知')}）")
        print(f"目标：{args.path}")
        print(("允许写入。" if allowed else "需要 PI 确认。") + " " + reason)
    return 0 if allowed else 1


if __name__ == "__main__":
    raise SystemExit(main())
