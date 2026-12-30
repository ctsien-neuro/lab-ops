#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""组内标准 Protocol（第五模块「规」）：新建、改版归档、列表与体检。

    python scripts/lab_protocol.py new    --name 02-协议-<主题> --category <分类> --title "<标题> Protocol" ...
    python scripts/lab_protocol.py revise <文件名或路径> --level minor|major --change "..." --why "..."
    python scripts/lab_protocol.py check  [文件或目录]
    python scripts/lab_protocol.py list

目录按统一配置顺序从 lab.config.json 的 paths.group_standards 读取（默认 protocols/，
旧配置未填该字段时自动兼容已有的 实验资源/组内标准）；也可用 --config 或 --standards-dir 指定。
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path

import lab_common as common

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "assets" / "templates" / "group-protocol.md"

PREFIX = "02-协议-"
FIELDS = ("版本", "日期", "文件状态", "维护位置", "适用范围", "关联示例", "一句话标准")
CURRENT = "现行版"
ARCHIVED = "已归档"
ARCHIVE_DIR = "归档"
VERSION_RE = re.compile(r"v\d+(?:\.\d+)?")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# 新建时如果调用方没给，就留下明确的待补占位，让 check 提醒你（而不是编一个）
DEFAULTS = {
    "english": "（英文标题待补）",
    "scope": "组内通用（具体范围待补）",
    "example": "无",
    "one_line": "**待补：用一句话写清这份 Protocol 的底线。**",
    "usage": "待补：第一次用先读第 2 节一页速查，再按第 4 节标准流程执行。",
}


# --------------------------------------------------------------------------
# 定位组内标准目录（复用 lab_common 统一配置查找顺序）
# --------------------------------------------------------------------------
def find_standards(
    explicit: str | None = None,
    config_path: str | None = None,
) -> tuple[Path, str, Path | None]:
    """返回 (组内标准目录, 来源说明, 实验室根目录或None)。"""
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_absolute():
            p = Path.cwd() / p
        return p.resolve(), "命令行 --standards-dir", None
    env = os.environ.get("GROUP_PROTOCOL_DIR")
    if env:
        p = Path(env).expanduser().resolve()
        return p, "$GROUP_PROTOCOL_DIR", None

    if config_path:
        cfg = common.load_config(config_path)
        return cfg["paths"]["group_standards"], f"{cfg['config_file']}（{cfg['source']}）", cfg["root"]

    cfg_file, _ = common.find_config(None)
    if cfg_file is not None and cfg_file.exists():
        cfg = common.load_config(None)
        return cfg["paths"]["group_standards"], f"{cfg['config_file']}（{cfg['source']}）", cfg["root"]

    # 无 lab.config.json 时的独立目录兜底（向上查找已有目录）
    here = Path.cwd().resolve()
    for directory in (here, *here.parents):
        for rel in (Path("protocols"), Path("实验资源") / "组内标准", Path("组内标准")):
            candidate = directory / rel
            if candidate.is_dir():
                return candidate.resolve(), f"当前目录向上查找：{candidate}", directory

    raise SystemExit(
        "找不到组内标准目录。\n"
        "解决办法（任选其一）：\n"
        "  1. 先初始化实验室或通过 --config 指向 lab.config.json（默认使用 paths.group_standards）\n"
        "  2. 设环境变量 GROUP_PROTOCOL_DIR\n"
        "  3. 命令行加 --standards-dir <目录>"
    )


# --------------------------------------------------------------------------
# 读 / 改：元数据表、变更记录
# --------------------------------------------------------------------------
def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _is_sep(line: str) -> bool:
    s = line.strip()
    if not s.startswith("|"):
        return False
    body = s.replace("|", "").replace("-", "").replace(":", "").replace(" ", "")
    return body == "" and "-" in s


def _meta_block(lines: list[str]):
    """返回 (fields, 表头行号, 表结束行号)；找不到返回 None。"""
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        head = _cells(line)
        if len(head) >= 2 and "字段" in head[0].replace("*", "") and "内容" in head[1]:
            fields: dict[str, str] = {}
            j = i + 1
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                if _is_sep(lines[j]):
                    j += 1
                    continue
                c = _cells(lines[j])
                if len(c) >= 2:
                    fields[c[0].replace("*", "").strip()] = c[1].strip()
                j += 1
            return fields, i, j
    return None


def read_meta(text: str) -> dict[str, str]:
    block = _meta_block(text.splitlines())
    return block[0] if block else {}


def _endswith_nl(text: str) -> str:
    return text if text.endswith("\n") else text + "\n"


def set_fields(text: str, updates: dict[str, str]) -> str:
    lines = text.splitlines()
    block = _meta_block(lines)
    if not block:
        raise SystemExit("找不到元数据表（| 字段 | 内容 |）。")
    fields, start, end = block
    missing = [k for k in updates if k not in fields]
    if missing:
        raise SystemExit(f"元数据表缺少字段：{', '.join(missing)}")
    for i in range(start + 1, end):
        if _is_sep(lines[i]):
            continue
        c = _cells(lines[i])
        key = c[0].replace("*", "").strip()
        if key in updates:
            lines[i] = f"| {key} | {updates[key]} |"
    return _endswith_nl("\n".join(lines))


def _changelog_heading(lines: list[str]) -> int | None:
    for i, line in enumerate(lines):
        if re.match(r"^##\s+(?:\d+[.、]\s*)?变更记录\s*$", line.strip()):
            return i
    return None


def changelog_table(lines: list[str]):
    """返回 (表头 cells, 数据行列表)。找不到表格返回 None。"""
    hi = _changelog_heading(lines)
    if hi is None:
        return None
    i = hi + 1
    while i < len(lines) and not lines[i].startswith("## "):
        if lines[i].lstrip().startswith("|"):
            start = i
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                i += 1
            header = _cells(lines[start])
            if "版本" in header and "日期" in header:
                rows = []
                for k in range(start + 1, i):
                    if not _is_sep(lines[k]):
                        rows.append(_cells(lines[k]))
                return header, rows
        else:
            i += 1
    return None


def _clean_cell(value: str) -> str:
    return " ".join(value.split()).replace("|", "\\|").strip()


def append_changelog(text: str, version: str, day: str, change: str, why: str) -> str:
    lines = text.splitlines()
    hi = _changelog_heading(lines)
    if hi is None:
        raise SystemExit("找不到「## 变更记录」小节。")
    table = changelog_table(lines)
    if table is None:
        # 兼容早期只用列表的 Protocol：追加一条列表项
        end = hi + 1
        while end < len(lines) and not lines[end].startswith("## "):
            end += 1
        while end > hi + 1 and not lines[end - 1].strip():
            end -= 1
        lines.insert(end, f"- **{day}** {version}：{change}。为什么：{why}")
        return _endswith_nl("\n".join(lines))

    header, rows = table
    if len(header) < 4:
        raise SystemExit("变更记录表头需要 4 列：版本 | 日期 | 改了什么 | 为什么。")
    if version in {r[0].strip() for r in rows if r}:
        raise SystemExit(f"变更记录里已有 {version}，不要重复。")

    # 表的最后一行所在行号
    hi2 = hi + 1
    last = hi
    while hi2 < len(lines) and not lines[hi2].startswith("## "):
        if lines[hi2].lstrip().startswith("|"):
            last = hi2
        hi2 += 1
    row = f"| {version} | {day} | {_clean_cell(change)} | {_clean_cell(why)} |"
    lines.insert(last + 1, row)
    return _endswith_nl("\n".join(lines))


def changelog_has_version(text: str, version: str, day: str) -> bool | None:
    """True/False；如果这份的变更记录是旧式列表（非表格），返回 None。"""
    table = changelog_table(text.splitlines())
    if table is None:
        return None
    _, rows = table
    if not rows:
        return False
    last = rows[-1]
    return len(last) >= 2 and last[0].strip() == version and last[1].strip() == day


# --------------------------------------------------------------------------
# 版本
# --------------------------------------------------------------------------
def parse_version(v: str) -> tuple[int, int | None]:
    m = re.fullmatch(r"v(\d+)(?:\.(\d+))?", v.strip())
    if not m:
        raise SystemExit(f"版本号格式不对：{v}（应为 v1 / v1.1 / v2.0 这种）")
    return int(m.group(1)), (int(m.group(2)) if m.group(2) is not None else None)


def bump_version(v: str, level: str) -> str:
    major, minor = parse_version(v)
    if level == "major":
        return f"v{major + 1}.0"
    return f"v{major}.{1 if minor is None else minor + 1}"


# --------------------------------------------------------------------------
# new
# --------------------------------------------------------------------------
def _location_for(folder: Path, standards: Path, lab_root: Path | None = None) -> str:
    # 优先相对实验室根目录（如 protocols/... 或 实验资源/组内标准/...），posix 斜杠，带尾斜杠
    candidates: list[Path] = []
    if lab_root is not None:
        candidates.append(lab_root.resolve())
    if standards.name == "组内标准" and standards.parent.name == "实验资源":
        candidates.append(standards.parent.parent.resolve())
    candidates.append(standards.parent.resolve())

    resolved_folder = folder.resolve()
    for base in candidates:
        try:
            rel = resolved_folder.relative_to(base)
            return rel.as_posix().rstrip("/") + "/"
        except ValueError:
            continue
    return resolved_folder.as_posix().rstrip("/") + "/"


def _safe_name(name: str) -> str:
    if any(ch in name for ch in '/\\:*?"<>|'):
        raise SystemExit(f"名称里有文件名不允许的字符：{name}")
    if not name.strip():
        raise SystemExit("--name 不能为空。")
    return name.strip()


def cmd_new(args) -> int:
    standards, source, lab_root = find_standards(args.standards_dir, getattr(args, "config", None))
    name = _safe_name(args.name)
    if not name.startswith(PREFIX):
        name = PREFIX + name

    if args.category and any(part in ("", ".", "..") for part in re.split(r"[\\/]+", args.category.strip("/\\"))):
        raise SystemExit("--category 不合法。")
    folder = standards
    if args.category:
        parts = [p for p in re.split(r"[\\/]+", args.category.strip("/\\")) if p]
        folder = standards.joinpath(*parts)
    protocol_dir = folder / name
    target = protocol_dir / f"{name}.md"

    same_name = [p for p in standards.rglob(name) if p.is_dir()] if standards.is_dir() else []
    if protocol_dir.exists() or same_name:
        where = protocol_dir if protocol_dir.exists() else same_name[0]
        raise SystemExit(f"已存在同名 Protocol：{where}\n这不是新建；要改版本请用 revise。")
    if not TEMPLATE.exists():
        raise SystemExit(f"模板缺失：{TEMPLATE}")

    day = args.date or date.today().isoformat()
    if not DATE_RE.fullmatch(day):
        raise SystemExit("--date 需要 YYYY-MM-DD 形式。")

    title = args.title.strip()
    if not title.endswith("Protocol"):
        title = title + " Protocol"

    version = args.version or "v1"
    parse_version(version)

    location = _location_for(protocol_dir, standards, lab_root)
    text = TEMPLATE.read_text(encoding="utf-8")
    mapping = {
        "{{TITLE}}": title,
        "{{ENGLISH_TITLE}}": args.english or DEFAULTS["english"],
        "{{VERSION}}": version,
        "{{DATE}}": day,
        "{{STATUS}}": CURRENT,
        "{{LOCATION}}": location,
        "{{SCOPE}}": args.scope or DEFAULTS["scope"],
        "{{EXAMPLE}}": args.example or DEFAULTS["example"],
        "{{ONE_LINE}}": (args.one_line or DEFAULTS["one_line"]).replace("**", "").strip(),
        "{{USAGE}}": args.usage or DEFAULTS["usage"],
        "{{PURPOSE}}": "待补：这份 Protocol 要解决什么问题？服务于哪个判断或流程？谁用？",
        "{{NOT_APPLICABLE}}": "待补：哪些场景不适用，或容易和什么混淆？",
        "{{QUICK_REFERENCE}}": "待补：用一张表或 3–7 条，让第一次做的人一分钟知道关键步骤和判断。",
        "{{PRINCIPLES}}": "待补：列出不可让步的原则。",
        "{{WORKFLOW}}": "待补：分步标准流程（Step 0 …），每步写清输入 → 操作 → 输出 → 判据。",
        "{{DETAILS}}": "待补：容易做错的细节、参数、边界条件、决策树。",
        "{{CHECKLIST}}": "待补：可执行的交付前自查清单，逐项可打勾。",
        "{{MISTAKES}}": "待补：常见错误与禁止事项。",
        "{{REFERENCES}}": "待补：依据、来源、入口。没有就写「无」。",
        "{{CHANGE}}": args.change or "初稿",
        "{{WHY}}": args.why or "首次成文",
    }
    for key, value in mapping.items():
        text = text.replace(key, value)

    if args.dry_run:
        print(f"[dry-run] 会新建：{target}")
        return 0

    protocol_dir.mkdir(parents=True, exist_ok=False)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"已新建：{target}")
    print(f"  版本 {version} · {day} · 现行版")
    print("  下一步：把正文里的「待补：」按参考模板写成 Protocol 内容，然后跑：")
    print(f'    python "{Path(__file__).resolve()}" check "{target}"')
    return 0


# --------------------------------------------------------------------------
# revise
# --------------------------------------------------------------------------
def _resolve_protocol_path(value: str, standards: str | None, config_path: str | None = None) -> Path:
    p = Path(value).expanduser()
    if p.is_file():
        return p.resolve()
    if standards or config_path or not p.is_absolute():
        try:
            root, _, _ = find_standards(standards, config_path)
        except SystemExit:
            root = None
        if root:
            candidates = [root / p]
            candidates += list(root.rglob(p.name)) if p.name else []
            for c in candidates:
                if c.is_file():
                    return c.resolve()
    raise SystemExit(f"找不到 Protocol 文件：{value}")


def cmd_revise(args) -> int:
    target = _resolve_protocol_path(args.file, args.standards_dir, getattr(args, "config", None))
    if ARCHIVE_DIR in target.parts:
        raise SystemExit("这是归档里的旧版本，不能改。请改现行版（上级目录里的同名 .md）。")
    text = target.read_text(encoding="utf-8")
    fields = read_meta(text)
    missing = [f for f in FIELDS if f not in fields]
    if missing:
        raise SystemExit(f"元数据表缺字段：{', '.join(missing)}")
    old_version = fields["版本"].strip()
    old_day = fields["日期"].strip()
    parse_version(old_version)
    if not DATE_RE.fullmatch(old_day):
        raise SystemExit(f"旧日期格式不对：{old_day}")

    new_version = bump_version(old_version, args.level)
    day = args.date or date.today().isoformat()
    if not DATE_RE.fullmatch(day):
        raise SystemExit("--date 需要 YYYY-MM-DD 形式。")

    archive_dir = target.parent / ARCHIVE_DIR
    archive_md = archive_dir / f"{target.stem}-{old_day}-{old_version}.md"
    if archive_md.exists():
        raise SystemExit(f"归档文件已存在，拒绝覆盖：{archive_md}")
    if not args.dry_run:
        archive_dir.mkdir(exist_ok=True)
    # 1) 旧版：复制成归档，并把状态改为「已归档」
    archived_text = set_fields(text, {"文件状态": ARCHIVED})
    # 2) 现行版：改版本号、日期；旧文件还留在原位等待内容修改
    current = set_fields(text, {"版本": new_version, "日期": day, "文件状态": CURRENT})
    current = append_changelog(current, new_version, day, args.change, args.why)

    if args.dry_run:
        print(f"[dry-run] 归档 → {archive_md}")
        print(f"[dry-run] 现行版 → {new_version} · {day}")
        return 0

    archive_md.write_text(archived_text, encoding="utf-8", newline="\n")
    target.write_text(current, encoding="utf-8", newline="\n")

    # 同步把旧的导出件移入归档（若存在）；新的导出必须由调用者重新生成
    moved = []
    for suffix in (".docx", ".pdf"):
        src = target.with_suffix(suffix)
        if src.exists():
            dst = archive_dir / f"{target.stem}-{old_day}-{old_version}{suffix}"
            if dst.exists():
                raise SystemExit(f"归档文件已存在，拒绝覆盖：{dst}")
            shutil.move(str(src), str(dst))
            moved.append(dst.name)

    print(f"已改版：{target.name}")
    print(f"  {old_version} → {new_version}（{day}）")
    print(f"  旧版归档：{archive_md}")
    if moved:
        print(f"  旧导出已移入归档：{', '.join(moved)}")
        print("  注意：现行目录里已没有这两个旧导出；改完正文后请重新导出新版 docx/pdf。")
    print("  下一步：现在把正文改成新版内容，再跑 check。")
    print("  变更记录已追加一行：", args.change)
    return 0


# --------------------------------------------------------------------------
# check / list
# --------------------------------------------------------------------------
def protocol_files(root: Path) -> list[Path]:
    return sorted(
        p for p in root.rglob("*.md")
        if p.name.startswith(PREFIX) and ARCHIVE_DIR not in p.parts
    )


def check_one(p: Path, root: Path) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    text = p.read_text(encoding="utf-8")
    fields = read_meta(text)

    if not p.stem.startswith(PREFIX):
        errors.append("文件名没有 02-协议- 前缀")
    if p.parent.name != p.stem:
        errors.append(f"所在文件夹名「{p.parent.name}」与文件名「{p.stem}」不一致（按约定必须同名）")
    for f in FIELDS:
        if f not in fields:
            errors.append(f"元数据表缺字段：{f}")
    if fields:
        v = fields.get("版本", "")
        if not VERSION_RE.fullmatch(v):
            errors.append(f"版本号格式不对：{v}")
        d = fields.get("日期", "")
        if not DATE_RE.fullmatch(d):
            errors.append(f"日期格式不对：{d}")
        if fields.get("文件状态") != CURRENT:
            errors.append(f"现行版文件状态应为「现行版」，实际：{fields.get('文件状态')}")
        if "`" not in fields.get("维护位置", ""):
            warnings.append("维护位置没有用反引号包住")

    leftover = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", text)))
    if leftover:
        errors.append(f"还有未填模板占位符：{', '.join(leftover)}")
    if "待补：" in text or "（待补）" in text:
        warnings.append("还有「待补」占位内容（交付前应替换；若是有意的「待确认」，可保留）")

    heads = [l.strip() for l in text.splitlines() if l.startswith("## ")]
    if not any(l.startswith("# ") for l in text.splitlines()):
        errors.append("缺 H1 标题")
    for label, pattern in (
        ("目的", r"^##\s+\d+[\.、]?\s*目的"),
        ("流程", r"^##\s+\d+[\.、]?\s*(标准.*流程|标准操作流程)"),
        ("检查清单", r"^##\s+\d+[\.、]?\s*.*(质量检查|自查|自检|检查清单)"),
        ("常见错误", r"^##\s+\d+[\.、]?\s*常见错误"),
        ("变更记录", r"^##\s+(\d+[\.、]\s*)?变更记录"),
    ):
        if not any(re.match(pattern, h) for h in heads):
            warnings.append(f"没找到「{label}」一级小节（模板建议保留）")

    if _changelog_heading(text.splitlines()) is None:
        errors.append("找不到「## 变更记录」小节")
    else:
        table = changelog_table(text.splitlines())
        if table is None:
            warnings.append("变更记录不是四列表格（旧式写法）；建议按模板改成表")
        else:
            header, rows = table
            if len(header) < 4:
                errors.append("变更记录表头不足 4 列")
            ok_version = changelog_has_version(text, fields.get("版本", ""), fields.get("日期", ""))
            if not ok_version:
                errors.append("变更记录最后一行的版本/日期与文件头不一致")

    return errors, warnings, fields


def _display(p: Path, root: Path) -> str:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(p)


def audit_standards(standards_dir: Path) -> tuple[list[str], list[str], list[dict]]:
    """供 lab_check.py 全库体检统一调用：返回 (错误列表, 提示列表, Protocol 摘要列表)。"""
    if not standards_dir.exists():
        return [], [], []
    files = protocol_files(standards_dir)
    problems: list[str] = []
    tips: list[str] = []
    items: list[dict] = []
    for p in files:
        rel = _display(p, standards_dir)
        errors, warnings, fields = check_one(p, standards_dir)
        for err in errors:
            problems.append(f"组内标准「{rel}」：{err}")
        for warn in warnings:
            tips.append(f"组内标准「{rel}」：{warn}")
        items.append(
            {
                "path": rel,
                "version": fields.get("版本", ""),
                "date": fields.get("日期", ""),
                "status": fields.get("文件状态", ""),
            }
        )
    return problems, tips, items


def cmd_check(args) -> int:
    root, source, _ = find_standards(args.standards_dir, getattr(args, "config", None))
    if args.target:
        t = Path(args.target).expanduser()
        if not t.exists():
            t = root / args.target
        if t.is_dir():
            files = protocol_files(t)
        elif t.is_file():
            files = [t.resolve()]
        else:
            raise SystemExit(f"找不到：{args.target}")
        if not files:
            print("没有找到任何 02-协议-*.md。")
            return 1
    else:
        files = protocol_files(root) if root.exists() else []
        if not files:
            print("0 份 Protocol，0 个错误。")
            return 0

    bad = 0
    for p in files:
        errors, warnings, fields = check_one(p, root)
        tag = "OK  " if not errors else "FAIL"
        version = fields.get("版本", "?")
        print(f"{tag} {version:<6} {_display(p, root)}")
        for e in errors:
            print(f"       ERROR  {e}")
            bad += 1
        for w in warnings:
            print(f"       warn   {w}")
    print(f"\n{len(files)} 份 Protocol，{bad} 个错误。")
    return 1 if bad else 0


def cmd_list(args) -> int:
    root, source, _ = find_standards(args.standards_dir, getattr(args, "config", None))
    if not root.exists():
        return 0
    for p in protocol_files(root):
        fields = read_meta(p.read_text(encoding="utf-8"))
        print(f"{fields.get('版本', '?'):<5} {fields.get('日期', '?'):<10} {_display(p, root)}")
    return 0


# --------------------------------------------------------------------------
def main() -> int:
    common.setup_stdout()
    ap = argparse.ArgumentParser(description="组内标准 Protocol（第五模块「规」）工具")
    sub = ap.add_subparsers(dest="cmd", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--standards-dir", dest="standards_dir", default=None, help="直接指定组内标准目录")
    shared.add_argument("--config", dest="config", default=None, help="lab.config.json 路径")

    p = sub.add_parser("new", parents=[shared], help="新建一份 Protocol（照固定模板起骨架）")
    p.add_argument("--name", required=True, help="文件名/文件夹名，如 02-协议-示例主题")
    p.add_argument("--title", required=True, help="H1 标题，末尾会自动补 Protocol")
    p.add_argument("--category", default="", help="组内标准下的分类子目录（可选）")
    p.add_argument("--english", default="")
    p.add_argument("--scope", default="")
    p.add_argument("--example", default="")
    p.add_argument("--one-line", dest="one_line", default="")
    p.add_argument("--usage", default="")
    p.add_argument("--date", default=None)
    p.add_argument("--version", default="v1")
    p.add_argument("--change", default=None)
    p.add_argument("--why", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("revise", parents=[shared], help="改版：归档旧版、版本号+1、追加变更记录")
    p.add_argument("file", help="现行版 .md 的路径，或相对组内标准目录的路径/文件名")
    p.add_argument("--level", choices=("minor", "major"), default="minor")
    p.add_argument("--change", required=True, help="改了什么（写进变更记录）")
    p.add_argument("--why", required=True, help="为什么（写进变更记录）")
    p.add_argument("--date", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_revise)

    p = sub.add_parser("check", parents=[shared], help="体检 Protocol 元数据/模板/变更记录")
    p.add_argument("target", nargs="?", default=None)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("list", parents=[shared], help="列出所有 Protocol 的版本")
    p.set_defaults(func=cmd_list)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
