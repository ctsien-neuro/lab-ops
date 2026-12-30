#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""初始化实验室记录骨架，或新建一个课题目录。

已存在的文件一律跳过，可以反复运行；不会覆盖任何已有内容。

用法：
    python lab_init.py --root D:\\lab              # 建骨架
    python lab_init.py --root D:\\lab --dry-run    # 只看要建什么
    python lab_init.py --new-project 张三/痛觉敏化  # 新建课题目录
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import lab_common as common

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "assets" / "templates"

LAYOUT = [
    ("TEAM.md", "people/TEAM.md"),
    ("ALUMNI.md", "people/ALUMNI.md"),
    ("IDEAS.md", "ideas/IDEAS.md"),
    ("EQUIPMENT.md", "equipment/EQUIPMENT.md"),
    ("PROJECT_INDEX.md", "projects/INDEX.md"),
    ("projects/_template/00-立项书.md", "projects/_template/00-立项书.md"),
    ("projects/_template/01-档案.md", "projects/_template/01-档案.md"),
    ("projects/_template/02-协议-模板.md", "projects/_template/02-协议-模板.md"),
]

PROJECT_FILES = ["00-立项书.md", "01-档案.md", "02-协议-模板.md"]


def render(text: str, academic: dict) -> str:
    today = date.today()
    return (
        text.replace("{{DATE}}", today.strftime("%Y-%m-%d"))
        .replace("{{YYYY_MM}}", today.strftime("%Y-%m"))
        .replace("{{DURATION}}", str(academic["duration_years"]))
        .replace("{{ENTRY_MONTH}}", str(academic["entry_month"]))
        .replace("{{GRAD_MONTH}}", str(academic["graduation_month"]))
    )


def default_config(collab: str = "open") -> dict:
    return {
        "version": 1,
        "root": ".",
        "academic": dict(common.DEFAULT_ACADEMIC),
        "paths": dict(common.DEFAULT_PATHS),
        "collaboration": {"mode": collab},
        "default_role": common.DEFAULT_ROLE,
        "roles": {k: dict(v) for k, v in common.DEFAULT_ROLES.items()},
        "vocabularies": {
            "project_status": list(common.DEFAULT_VOCAB["project_status"]),
            "idea": dict(common.DEFAULT_VOCAB["idea"]),
            "equipment": dict(common.DEFAULT_VOCAB["equipment"]),
        },
    }


def init_root(root: Path, dry_run: bool, collab: str = "open") -> int:
    created, skipped = [], []
    print(f"实验室根目录：{root}")
    for src_rel, dst_rel in LAYOUT:
        src = TEMPLATES / src_rel
        dst = root / dst_rel
        if not src.exists():
            raise SystemExit(f"模板缺失：{src}")
        if dst.exists():
            skipped.append(dst_rel)
            continue
        created.append(dst_rel)
        if dry_run:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(render(src.read_text(encoding="utf-8"), common.DEFAULT_ACADEMIC), encoding="utf-8")

    # 第五模块（规）：组内标准目录默认初始化为空目录，通过 lab_protocol.py new 按模板新建
    protocols_rel = common.DEFAULT_PATHS["group_standards"]
    protocols_dir = root / protocols_rel
    if protocols_dir.exists():
        skipped.append(f"{protocols_rel}/")
    else:
        created.append(f"{protocols_rel}/")
        if not dry_run:
            protocols_dir.mkdir(parents=True, exist_ok=True)

    cfg_path = root / "lab.config.json"
    cfg_state = "已存在，跳过"
    if not cfg_path.exists():
        cfg_state = "将创建" if dry_run else "已创建"
        if not dry_run:
            cfg_path.write_text(
                json.dumps(default_config(collab), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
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
        print(f"  4. 协作模式现为 {collab}（{common.COLLAB_MODES.get(collab, '')}）；要换就改 lab.config.json 的 collaboration.mode")
    return 0


def new_project(cfg: dict, spec: str, dry_run: bool) -> int:
    spec = spec.replace("\\", "/").strip("/")
    if "/" not in spec:
        raise SystemExit("格式应为 <负责人>/<课题名>，例如 张三/痛觉敏化")
    project_dir = cfg["paths"]["projects_root"] / spec
    if project_dir.exists():
        raise SystemExit(f"目录已存在：{project_dir}")
    print(f"课题目录：{project_dir}")
    for name in PROJECT_FILES:
        src = TEMPLATES / "projects" / "_template" / name
        dst = project_dir / name
        print(f"  {'将创建' if dry_run else '已创建'}  {name}")
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(render(src.read_text(encoding="utf-8"), cfg["academic"]), encoding="utf-8")
    index = cfg["paths"]["projects_index"]
    print()
    print("别忘了在索引里加一行：")
    print(f"  {index}")
    print(f"  | {spec.split('/')[0]} | {spec.split('/')[-1]} | {spec} | 构思 | <一句话摘要> | {date.today():%Y-%m-%d} |")
    return 0


def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--root", help="实验室根目录（初始化用）")
    ap.add_argument("--collab", choices=list(common.COLLAB_MODES), default="open", help="协作模式，默认 open")
    ap.add_argument("--new-project", dest="new_project", help="<负责人>/<课题名>")
    ap.add_argument("--config", help="配置文件路径")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.new_project:
        return new_project(common.load_config(args.config), args.new_project, args.dry_run)

    root = Path(args.root).expanduser() if args.root else Path.cwd()
    return init_root(root, args.dry_run, args.collab)


if __name__ == "__main__":
    raise SystemExit(main())
