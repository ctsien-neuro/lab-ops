#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pre-write permission guard based on collaboration.mode in lab.config.json.

    python lab_guard.py --path projects/alice/study/00-proposal.md
    python lab_guard.py --path protocols/02-protocol-example/02-protocol-example.md

Exit code: 0 = allowed to write directly, 1 = PI confirmation required.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import lab_common as common


def _is_group_protocol(path: Path, cfg: dict | None) -> bool:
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


def decide(mode: str, path: Path, cfg: dict | None = None, lang: str | None = None) -> tuple[bool, str]:
    use_lang = common.normalize_lang(lang) or (cfg.get("language", "zh") if cfg else "zh")
    is_en = use_lang == "en"
    name = path.name
    name_low = name.lower()

    if mode == "open":
        return True, (
            "open mode: anyone can edit; add a line to the Change Log."
            if is_en
            else "open 模式：谁都能改，改完在「变更记录」留一行即可。"
        )

    if mode == "pi-only":
        return False, (
            "pi-only mode: only the PI can edit this record. Share the proposed change for PI approval."
            if is_en
            else "pi-only 模式：这份记录只有 PI 能写。把要改的内容告诉 PI，由 PI 的会话执行。"
        )

    if mode == "file":
        if _is_group_protocol(path, cfg):
            return False, (
                "file mode: group Protocols are lab-wide standards approved by the PI. Share the draft or revision for PI sign-off."
                if is_en
                else "file 模式：组内标准 Protocol 是全组通用规矩，由 PI 定稿/拍板。请把拟定稿或改版内容交给 PI 确认。"
            )
        if name.startswith("00-立项书") or name_low.startswith("00-proposal"):
            return False, (
                "file mode: project proposals ('00-proposal' / '00-立项书') are PI-owned. Send suggested edits to the PI."
                if is_en
                else "file 模式：「00-立项书」由 PI 独占（定调与改方向）。请把修改意见交给 PI。"
            )
        if name.startswith("01-档案") or name_low.startswith("01-record"):
            return True, (
                "file mode: project records ('01-record' / '01-档案') are maintained by the lead student; sync INDEX.md afterward."
                if is_en
                else "file 模式：「01-档案」归执行人（学生）维护，组会前更新。改完记得同步索引。"
            )
        if name.startswith("02-协议") or name_low.startswith("02-protocol"):
            return True, (
                "file mode: project protocols ('02-protocol' / '02-协议') may be drafted by students, but ask the PI to review before finalizing."
                if is_en
                else "file 模式：课题内「02-协议」学生写，但需要 PI 审过才能定稿——写完提醒 PI 过一遍。"
            )
        return True, (
            "file mode: not on the restricted list; edit and log the change."
            if is_en
            else "file 模式：该文件不在独占清单内，按通用约定改完留痕。"
        )

    if mode == "field":
        return True, (
            "field mode: editing allowed, following per-section ownership notes. Ask before editing ambiguous sections."
            if is_en
            else "field 模式：允许写，但每节归谁看节内标注（如「本节 PI 定稿」「本节学生维护」）。"
            "标注不清就先问，别替别人定稿。"
        )

    return True, (
        f"Unknown mode {mode!r}; treating as open."
        if is_en
        else f"未知模式 {mode!r}，按 open 处理。"
    )


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--path", required=True, help="Target file path before editing")
    ap.add_argument("--config", help="Path to lab.config.json")
    ap.add_argument("--lang", choices=list(common.SUPPORTED_LANGS), default=None, help="Output language: zh or en")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    cfg = common.load_config(args.config, lang_override=args.lang)
    lang = cfg["language"]
    is_en = lang == "en"
    mode = cfg["collaboration"]["mode"]
    allowed, reason = decide(mode, Path(args.path), cfg, lang=lang)

    if args.json:
        print(json.dumps({"mode": mode, "path": args.path, "allowed": allowed, "reason": reason, "language": lang}, ensure_ascii=False, indent=2))
    elif is_en:
        print(f"Collaboration mode: {mode} ({common.collab_desc(mode, 'en')})")
        print(f"Target: {args.path}")
        print(("Write allowed. " if allowed else "PI confirmation required. ") + reason)
    else:
        print(f"协作模式：{mode}（{common.collab_desc(mode, 'zh')}）")
        print(f"目标：{args.path}")
        print(("允许写入。" if allowed else "需要 PI 确认。") + " " + reason)
    return 0 if allowed else 1


if __name__ == "__main__":
    raise SystemExit(main())
