#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Initialize a lab record skeleton or create a new project folder.

Existing files are always skipped so this script can be re-run safely.

Usage:
    python lab_init.py --root D:\\lab --lang en
    python lab_init.py --root D:\\lab --lang zh --dry-run
    python lab_init.py --new-project alice/sleep-spindles
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import lab_common as common

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "assets" / "templates"

LAYOUT_ZH = [
    ("TEAM.md", "people/TEAM.md"),
    ("ALUMNI.md", "people/ALUMNI.md"),
    ("IDEAS.md", "ideas/IDEAS.md"),
    ("EQUIPMENT.md", "equipment/EQUIPMENT.md"),
    ("PROJECT_INDEX.md", "projects/INDEX.md"),
    ("projects/_template/00-立项书.md", "projects/_template/00-立项书.md"),
    ("projects/_template/01-档案.md", "projects/_template/01-档案.md"),
    ("projects/_template/02-协议-模板.md", "projects/_template/02-协议-模板.md"),
]

LAYOUT_EN = [
    ("en/TEAM.md", "people/TEAM.md"),
    ("en/ALUMNI.md", "people/ALUMNI.md"),
    ("en/IDEAS.md", "ideas/IDEAS.md"),
    ("en/EQUIPMENT.md", "equipment/EQUIPMENT.md"),
    ("en/PROJECT_INDEX.md", "projects/INDEX.md"),
    ("en/projects/_template/00-proposal.md", "projects/_template/00-proposal.md"),
    ("en/projects/_template/01-record.md", "projects/_template/01-record.md"),
    ("en/projects/_template/02-protocol-template.md", "projects/_template/02-protocol-template.md"),
]

PROJECT_FILES_ZH = ["00-立项书.md", "01-档案.md", "02-协议-模板.md"]
PROJECT_FILES_EN = ["00-proposal.md", "01-record.md", "02-protocol-template.md"]


def render(text: str, academic: dict) -> str:
    today = date.today()
    return (
        text.replace("{{DATE}}", today.strftime("%Y-%m-%d"))
        .replace("{{YYYY_MM}}", today.strftime("%Y-%m"))
        .replace("{{DURATION}}", str(academic["duration_years"]))
        .replace("{{ENTRY_MONTH}}", str(academic["entry_month"]))
        .replace("{{GRAD_MONTH}}", str(academic["graduation_month"]))
    )


def default_config(collab: str = "open", lang: str = "zh") -> dict:
    roles, default_role = common.default_roles_for(lang)
    vocab = common.default_vocab_for(lang)
    return {
        "version": 1,
        "language": lang,
        "root": ".",
        "academic": dict(common.DEFAULT_ACADEMIC),
        "paths": dict(common.DEFAULT_PATHS),
        "collaboration": {"mode": collab},
        "default_role": default_role,
        "roles": roles,
        "vocabularies": vocab,
    }


def init_root(root: Path, dry_run: bool, collab: str = "open", lang: str | None = None) -> int:
    use_lang = common.normalize_lang(lang) or common.detect_system_lang()
    is_en = use_lang == "en"
    layout = LAYOUT_EN if is_en else LAYOUT_ZH

    created, skipped = [], []
    print(f"Lab root: {root}" if is_en else f"实验室根目录：{root}")
    for src_rel, dst_rel in layout:
        src = TEMPLATES / src_rel
        dst = root / dst_rel
        if not src.exists():
            raise SystemExit(f"Missing template: {src}" if is_en else f"模板缺失：{src}")
        if dst.exists():
            skipped.append(dst_rel)
            continue
        created.append(dst_rel)
        if dry_run:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(render(src.read_text(encoding="utf-8"), common.DEFAULT_ACADEMIC), encoding="utf-8")

    # Fifth module (Protocols): create empty protocols/ dir
    protocols_rel = common.DEFAULT_PATHS["group_standards"]
    protocols_dir = root / protocols_rel
    if protocols_dir.exists():
        skipped.append(f"{protocols_rel}/")
    else:
        created.append(f"{protocols_rel}/")
        if not dry_run:
            protocols_dir.mkdir(parents=True, exist_ok=True)

    cfg_path = root / "lab.config.json"
    if is_en:
        cfg_state = "exists (skip)"
        if not cfg_path.exists():
            cfg_state = "would create" if dry_run else "created"
            if not dry_run:
                cfg_path.write_text(
                    json.dumps(default_config(collab, use_lang), ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
        verb = "would create" if dry_run else "created"
        for item in created:
            print(f"  {verb:12s}  {item}")
        for item in skipped:
            print(f"  {'skip':12s}  {item} (already exists)")
        print(f"  {cfg_state:12s}  lab.config.json")
        if not dry_run:
            print()
            print(f"Config written: {cfg_path}")
            print("How scripts locate it (pick either):")
            print("  A. Run scripts inside this directory (auto walk-up search)")
            print(f'  B. Set LAB_CONFIG: export LAB_CONFIG="{cfg_path}" (Windows: setx LAB_CONFIG "{cfg_path}")')
            print()
            print("Next steps:")
            print("  1. Open people/TEAM.md and add current members")
            print("  2. Run python scripts/lab_check.py to verify structure")
            print("  3. Review references/conventions.md for team workflow boundaries")
            print(f"  4. Collaboration mode is {collab} ({common.collab_desc(collab, 'en')}); change collaboration.mode in lab.config.json anytime")
        return 0

    cfg_state = "已存在，跳过"
    if not cfg_path.exists():
        cfg_state = "将创建" if dry_run else "已创建"
        if not dry_run:
            cfg_path.write_text(
                json.dumps(default_config(collab, use_lang), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
    verb = "将创建" if dry_run else "已创建"
    for item in created:
        print(f"  {verb}  {item}")
    for item in skipped:
        print(f"  跳过    {item}（已存在）")
    print(f"  {cfg_state}  lab.config.json")
    if not dry_run:
        print()
        print(f"配置已写入：{cfg_path}")
        print("让它被找到，两种方式任选：")
        print("  A. 以后都从这个目录运行脚本——脚本会从当前目录向上查找 lab.config.json")
        print(f'  B. 设环境变量，例如：setx LAB_CONFIG "{cfg_path}"（bash：export LAB_CONFIG=...）')
        print()
        print("接下来：")
        print("  1. 打开 people/TEAM.md 录入成员")
        print("  2. 跑 python scripts/lab_check.py 确认结构正常")
        print("  3. 按 references/conventions.md 的分工，把文件放到团队能编辑的位置")
        print(f"  4. 协作模式现为 {collab}（{common.collab_desc(collab, 'zh')}）；要换就改 lab.config.json 的 collaboration.mode")
    return 0


def new_project(cfg: dict, spec: str, dry_run: bool, lang: str | None = None) -> int:
    use_lang = common.normalize_lang(lang) or cfg.get("language", "zh")
    is_en = use_lang == "en"
    spec = spec.replace("\\", "/").strip("/")
    if "/" not in spec:
        raise SystemExit(
            "Expected <lead>/<project-slug>, e.g. alice/sleep-spindles"
            if is_en
            else "格式应为 <负责人>/<课题名>，例如 张三/痛觉敏化"
        )
    project_dir = cfg["paths"]["projects_root"] / spec
    if project_dir.exists():
        raise SystemExit(f"Folder already exists: {project_dir}" if is_en else f"目录已存在：{project_dir}")

    files = PROJECT_FILES_EN if is_en else PROJECT_FILES_ZH
    src_base = TEMPLATES / "en" / "projects" / "_template" if is_en else TEMPLATES / "projects" / "_template"
    print(f"Project folder: {project_dir}" if is_en else f"课题目录：{project_dir}")
    for name in files:
        src = src_base / name
        dst = project_dir / name
        verb = ("would create" if dry_run else "created") if is_en else ("将创建" if dry_run else "已创建")
        print(f"  {verb}  {name}")
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(render(src.read_text(encoding="utf-8"), cfg["academic"]), encoding="utf-8")

    index = cfg["paths"]["projects_index"]
    init_status = cfg["vocab"]["project_status"][0] if cfg["vocab"]["project_status"] else ("Ideation" if is_en else "构思")
    print()
    if is_en:
        print("Add one row to the project index:")
        print(f"  {index}")
        print(f"  | {spec.split('/')[0]} | {spec.split('/')[-1]} | {spec} | {init_status} | <one-line summary> | {date.today():%Y-%m-%d} |")
    else:
        print("别忘了在索引里加一行：")
        print(f"  {index}")
        print(f"  | {spec.split('/')[0]} | {spec.split('/')[-1]} | {spec} | {init_status} | <一句话摘要> | {date.today():%Y-%m-%d} |")
    return 0


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--root", help="Lab root directory (for initialization)")
    ap.add_argument("--collab", choices=list(common.COLLAB_MODES), default="open", help="Collaboration mode (default: open)")
    ap.add_argument("--lang", choices=list(common.SUPPORTED_LANGS), default=None, help="Language: zh or en (auto-detected from locale if omitted)")
    ap.add_argument("--new-project", dest="new_project", help="<lead>/<project-slug>")
    ap.add_argument("--config", help="Path to lab.config.json")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.new_project:
        cfg = common.load_config(args.config, lang_override=args.lang)
        return new_project(cfg, args.new_project, args.dry_run, lang=args.lang)

    root = Path(args.root).expanduser() if args.root else Path.cwd()
    return init_root(root, args.dry_run, args.collab, lang=args.lang)


if __name__ == "__main__":
    raise SystemExit(main())
