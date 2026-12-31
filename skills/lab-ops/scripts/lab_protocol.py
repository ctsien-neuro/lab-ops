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
SERIES_TEMPLATE = SKILL / "assets" / "templates" / "group-protocol-series.md"

PREFIX = "02-协议-"
SERIES_PREFIX = "00-说明-"
PROTOCOL_NAME_RE = re.compile(r"^(\d{1,3})-协议-(?:(\d{1,3})-)?(.+)$")
PROTOCOL_REF_RE = re.compile(r"(?<![A-Za-z0-9_])(\d{1,3}-协议-[^\s/`\"'|()（）\[\]，,。；;：:<>]+)")
ARCHIVED_STEM_RE = re.compile(r"-\d{4}-\d{2}-\d{2}-v\d+(?:\.\d+)?$")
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


def _parse_legacy_bullet(body: str) -> tuple[str, str, str, str]:
    """把旧式变更记录列表项拆成 (版本, 日期, 改了什么, 为什么)。"""
    text = body.strip()
    version = ""
    day = ""

    dm = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if dm:
        day = dm.group(1)
        text = (text[:dm.start()] + " " + text[dm.end():]).strip()

    vm = re.search(r"(?<![A-Za-z0-9])(v\d+(?:\.\d+)?)(?![A-Za-z0-9.])", text)
    if vm:
        version = vm.group(1)
        text = (text[:vm.start()] + " " + text[vm.end():]).strip()

    # 去掉版本/日期抽取后残留的加粗标记与包裹标点
    text = text.replace("**", "").strip()
    text = re.sub(r"^[\s:：\-—·，,、()（）\[\]]+", "", text)
    text = re.sub(r"[\s()（）\[\]]+$", "", text)

    why = "—"
    wm = re.search(r"[。；;\s]*(?:为什么|原因)\s*[:：]\s*(.+)$", text)
    if wm:
        why = _clean_cell(wm.group(1).strip().rstrip("。")) or "—"
        text = text[:wm.start()].strip()

    change = _clean_cell(text.strip().strip(":：-—·，,、。").strip()) or "—"
    return version or "—", day or "—", change, why


def parse_legacy_changelog(
    lines: list[str],
    header_version: str = "",
    header_date: str = "",
) -> tuple[int, int, list[tuple[str, str, str, str]]]:
    """解析「## 变更记录」下的旧式列表项，返回 (起始行, 结束行不含, 行列表)。"""
    hi = _changelog_heading(lines)
    if hi is None:
        raise SystemExit("找不到「## 变更记录」小节。")

    end_sec = hi + 1
    while end_sec < len(lines) and not lines[end_sec].startswith("## "):
        end_sec += 1

    first_bullet: int | None = None
    last_bullet: int | None = None
    rows: list[tuple[str, str, str, str]] = []
    for i in range(hi + 1, end_sec):
        m = re.match(r"^\s*[-*]\s+(.*)$", lines[i])
        if m:
            if first_bullet is None:
                first_bullet = i
            last_bullet = i
            rows.append(_parse_legacy_bullet(m.group(1)))

    if first_bullet is None or last_bullet is None or not rows:
        raise SystemExit("「## 变更记录」下没有找到可转换的列表项。")

    # 若最后一行缺版本或日期，用文件头元数据补全以便直接通过 check
    lv, ld, lc, lw = rows[-1]
    if (not lv or lv == "—") and header_version and VERSION_RE.fullmatch(header_version.strip()):
        lv = header_version.strip()
    if (not ld or ld == "—") and header_date and DATE_RE.fullmatch(header_date.strip()):
        ld = header_date.strip()
    rows[-1] = (lv, ld, lc, lw)

    return first_bullet, last_bullet + 1, rows


def migrate_changelog_text(text: str) -> tuple[str, list[tuple[str, str, str, str]], bool]:
    """把旧式列表变更记录转为四列表格，返回 (新文本, 转换行, 是否实际转换)。"""
    lines = text.splitlines()
    hi = _changelog_heading(lines)
    if hi is None:
        raise SystemExit("找不到「## 变更记录」小节。")
    if changelog_table(lines) is not None:
        return _endswith_nl("\n".join(lines)), [], False

    meta = read_meta(text)
    start, stop, rows = parse_legacy_changelog(
        lines,
        header_version=meta.get("版本", ""),
        header_date=meta.get("日期", ""),
    )
    table_lines = [
        "| 版本 | 日期 | 改了什么 | 为什么 |",
        "| --- | --- | --- | --- |",
        *(f"| {v} | {d} | {c} | {w} |" for v, d, c, w in rows),
    ]
    new_lines = lines[:start] + table_lines + lines[stop:]
    return _endswith_nl("\n".join(new_lines)), rows, True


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
    if not PROTOCOL_NAME_RE.match(name):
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

    if getattr(args, "order", None):
        order_val = _clean_cell(str(args.order))
        if order_val:
            text = text.replace(f"| 版本 | {version} |\n", f"| 版本 | {version} |\n| 序号 | {order_val} |\n", 1)

    if args.dry_run:
        print(f"[dry-run] 会新建：{target}")
        return 0

    protocol_dir.mkdir(parents=True, exist_ok=False)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"已新建：{target}")
    print(f"  版本 {version} · {day} · 现行版")
    series_doc = find_series_doc(folder) if args.category else None
    if series_doc is not None:
        print(f"  提示：所在系列已有说明文档「{series_doc.name}」，定稿后请同步更新其第 3 节目录表与变更记录。")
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
# 系列（Series）发现、排序与校验
# --------------------------------------------------------------------------
def protocol_files(root: Path) -> list[Path]:
    return sorted(
        p for p in root.rglob("*.md")
        if PROTOCOL_NAME_RE.match(p.stem) and ARCHIVE_DIR not in p.parts
    )


def _parse_order_num(val: str) -> tuple[int, ...] | None:
    s = (val or "").strip().lstrip("#").strip()
    if not s or not re.fullmatch(r"\d+(?:\.\d+)*", s):
        return None
    return tuple(int(part) for part in s.split("."))


def _protocol_sort_key(
    p: Path,
    fields: dict[str, str],
    series_order: dict[str, tuple[int, str]],
) -> tuple:
    """多模式排序：说明文档目录表顺序 > 元数据「序号」 > 文件名前缀/子编号 > 文件名。"""
    if p.stem in series_order:
        return (0, series_order[p.stem][0], 0, (), p.stem)
    meta_num = _parse_order_num(fields.get("序号", ""))
    if meta_num is not None:
        return (1, 0, 0, meta_num, p.stem)
    m = PROTOCOL_NAME_RE.match(p.stem)
    if m:
        prefix_num = int(m.group(1))
        sub_num = int(m.group(2)) if m.group(2) is not None else 999999
        return (2, prefix_num, sub_num, (), p.stem)
    return (3, 999999, 999999, (), p.stem)


def find_series_doc(series_dir: Path) -> Path | None:
    if not series_dir.is_dir():
        return None
    docs = sorted(
        p for p in series_dir.glob(f"{SERIES_PREFIX}*.md")
        if p.is_file()
    )
    return docs[0] if docs else None


def _clean_ref_stem(raw: str) -> str | None:
    stem = raw.strip().rstrip("/")
    if stem.endswith(".md"):
        stem = stem[:-3]
    if not stem or not PROTOCOL_NAME_RE.match(stem):
        return None
    if ARCHIVED_STEM_RE.search(stem):
        return None
    if any(tok in stem for tok in ("<", ">", "…", "...")):
        return None
    return stem


def _is_placeholder_ref(stem: str) -> bool:
    return bool(re.search(r"主题[A-Z0-9]$", stem)) or stem.endswith(("-主题", "-示例"))


def parse_series_doc(doc_path: Path, standards_root: Path) -> dict:
    """解析系列说明文档（00-说明-*.md），提取元信息与目录表中的 Protocol 顺序。"""
    text = doc_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    meta = read_meta(text)
    title = doc_path.stem
    for line in lines:
        if line.startswith("# "):
            title = line[2:].strip()
            break

    ordered_refs: list[dict] = []
    table_refs: list[str] = []
    seen_stems: set[str] = set()
    ref_stems: set[str] = set()

    # 1. 解析 Markdown 表格（优先用于确定顺序与阶段标签）
    i = 0
    while i < len(lines):
        if not lines[i].lstrip().startswith("|"):
            i += 1
            continue
        block_start = i
        while i < len(lines) and lines[i].lstrip().startswith("|"):
            i += 1
        block = lines[block_start:i]
        if len(block) < 2:
            continue
        header = _cells(block[0])
        stage_idx = next((idx for idx, h in enumerate(header) if "阶段" in h or "主题" in h), None)
        num_idx = next((idx for idx, h in enumerate(header) if "序号" in h or h == "#"), None)
        for row_line in block[1:]:
            if _is_sep(row_line):
                continue
            cells = _cells(row_line)
            stage_label = cells[stage_idx].strip() if stage_idx is not None and stage_idx < len(cells) else ""
            row_num_str = cells[num_idx].strip() if num_idx is not None and num_idx < len(cells) else ""
            for cell in cells:
                for m in PROTOCOL_REF_RE.finditer(cell):
                    stem = _clean_ref_stem(m.group(1))
                    if not stem or _is_placeholder_ref(stem):
                        continue
                    ref_stems.add(stem)
                    if stem not in seen_stems:
                        seen_stems.add(stem)
                        table_refs.append(stem)
                        ordered_refs.append(
                            {
                                "stem": stem,
                                "order_num": row_num_str or str(len(ordered_refs) + 1),
                                "stage": stage_label if stage_label not in ("—", "-", "待补") else "",
                            }
                        )

    # 2. 解析非表格正文中的反引号引用（兼容早期列表式系列说明）
    in_code = False
    for line in lines:
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or s.startswith("|"):
            continue
        for bt in re.findall(r"`([^`]+)`", line):
            for m in PROTOCOL_REF_RE.finditer(bt):
                stem = _clean_ref_stem(m.group(1))
                if not stem or _is_placeholder_ref(stem):
                    continue
                if "示例" in stem:
                    continue
                ref_stems.add(stem)
                if stem not in seen_stems:
                    seen_stems.add(stem)
                    table_refs.append(stem)
                    ordered_refs.append(
                        {
                            "stem": stem,
                            "order_num": str(len(ordered_refs) + 1),
                            "stage": "",
                        }
                    )

    one_line = (meta.get("一句话定位") or meta.get("一句话标准") or "—").replace("**", "").strip()
    return {
        "path": doc_path,
        "rel": _display(doc_path, standards_root),
        "title": title,
        "meta": meta,
        "version": meta.get("版本", "—"),
        "date": meta.get("日期", "—"),
        "scope": meta.get("适用范围", "—"),
        "one_line": one_line,
        "ordered_refs": ordered_refs,
        "table_refs": table_refs,
        "referenced_stems": ref_stems,
    }


def _order_badge_for(p: Path, fields: dict[str, str], series_order: dict[str, tuple[int, str]], idx: int, in_series: bool) -> str:
    if p.stem in series_order:
        return f"#{idx + 1}"
    meta_num = (fields.get("序号") or "").strip()
    if meta_num and _parse_order_num(meta_num) is not None:
        return meta_num if meta_num.startswith("#") else f"#{meta_num}"
    m = PROTOCOL_NAME_RE.match(p.stem)
    if m and m.group(2) is not None:
        return m.group(2)
    if in_series:
        return f"#{idx + 1}"
    return ""


def discover_series(standards_dir: Path) -> dict:
    """发现组内标准目录下的所有系列（Series）与独立标准，并完成排序与一致性检查。"""
    if not standards_dir.exists():
        return {"series": [], "standalone": []}

    root_resolved = standards_dir.resolve()
    all_protos = protocol_files(standards_dir)

    standalone_raw: list[tuple[Path, dict[str, str]]] = []
    for p in all_protos:
        if p.parent.parent.resolve() == root_resolved:
            fields = read_meta(p.read_text(encoding="utf-8"))
            standalone_raw.append((p, fields))
    standalone_raw.sort(key=lambda item: _protocol_sort_key(item[0], item[1], {}))
    standalone = [
        {
            "path": p,
            "fields": fields,
            "order_index": i + 1,
            "order_label": _order_badge_for(p, fields, {}, i, False),
            "stage": "",
        }
        for i, (p, fields) in enumerate(standalone_raw)
    ]

    series_list: list[dict] = []
    for d in sorted(standards_dir.iterdir()):
        if not d.is_dir():
            continue
        if d.name == ARCHIVE_DIR or d.name.startswith((".", "_")):
            continue
        if PROTOCOL_NAME_RE.match(d.name):
            continue

        doc_path = find_series_doc(d)
        protos = protocol_files(d)
        if doc_path is None and not protos:
            continue

        doc_info = parse_series_doc(doc_path, standards_dir) if doc_path else None
        series_order: dict[str, tuple[int, str]] = {}
        if doc_info:
            for idx, ref in enumerate(doc_info["ordered_refs"]):
                series_order[ref["stem"]] = (idx, ref["stage"])

        proto_meta = [(p, read_meta(p.read_text(encoding="utf-8"))) for p in protos]
        proto_meta.sort(key=lambda item: _protocol_sort_key(item[0], item[1], series_order))

        actual_stems = {p.stem for p, _ in proto_meta}
        errors: list[str] = []
        warnings: list[str] = []
        ghosts: list[str] = []
        unlisted: list[str] = []

        if doc_info:
            for ref in doc_info["table_refs"]:
                if ref not in actual_stems:
                    ghosts.append(ref)
                    errors.append(f"系列「{d.name}」的说明文档引用了不存在的 Protocol：{ref}")
            for p, _ in proto_meta:
                if p.stem not in doc_info["referenced_stems"]:
                    unlisted.append(p.stem)
                    warnings.append(f"系列「{d.name}」的说明文档（{doc_info['path'].name}）尚未登记：{p.stem}")
        elif len(proto_meta) >= 2:
            warnings.append(
                f"系列「{d.name}」包含 {len(proto_meta)} 份 Protocol，建议新建系列说明文档（{SERIES_PREFIX}{d.name}.md）统一顺序与边界"
            )

        ordered_items = []
        for i, (p, fields) in enumerate(proto_meta):
            stage = series_order[p.stem][1] if p.stem in series_order else ""
            ordered_items.append(
                {
                    "path": p,
                    "fields": fields,
                    "order_index": i + 1,
                    "order_label": _order_badge_for(p, fields, series_order, i, True),
                    "stage": stage,
                }
            )

        series_list.append(
            {
                "name": d.name,
                "dir": d,
                "doc": doc_info,
                "protocols": ordered_items,
                "unlisted": unlisted,
                "ghosts": ghosts,
                "errors": errors,
                "warnings": warnings,
            }
        )

    return {"series": series_list, "standalone": standalone}


def check_one(p: Path, root: Path) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    text = p.read_text(encoding="utf-8")
    fields = read_meta(text)

    if not PROTOCOL_NAME_RE.match(p.stem):
        errors.append("文件名需符合「NN-协议-主题」格式（默认 02-协议-主题）")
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
    discovered = discover_series(standards_dir)
    problems: list[str] = []
    tips: list[str] = []
    items: list[dict] = []

    ordered_entries: list[tuple[str, Path]] = []
    for s in discovered["series"]:
        for entry in s["protocols"]:
            ordered_entries.append((s["name"], entry["path"]))
    for entry in discovered["standalone"]:
        ordered_entries.append(("", entry["path"]))

    for series_name, p in ordered_entries:
        rel = _display(p, standards_dir)
        errors, warnings, fields = check_one(p, standards_dir)
        for err in errors:
            problems.append(f"组内标准「{rel}」：{err}")
        for warn in warnings:
            tips.append(f"组内标准「{rel}」：{warn}")
        items.append(
            {
                "series": series_name,
                "path": rel,
                "version": fields.get("版本", ""),
                "date": fields.get("日期", ""),
                "status": fields.get("文件状态", ""),
            }
        )

    for s in discovered["series"]:
        problems.extend(s["errors"])
        tips.extend(s["warnings"])

    return problems, tips, items


def cmd_check(args) -> int:
    root, source, _ = find_standards(args.standards_dir, getattr(args, "config", None))
    check_all_series = False
    target_series_name: str | None = None

    if args.target:
        t = Path(args.target).expanduser()
        if not t.exists():
            t = root / args.target
        if t.is_dir():
            files = protocol_files(t)
            if t.resolve() == root.resolve():
                check_all_series = True
            elif t.resolve().parent == root.resolve() and not PROTOCOL_NAME_RE.match(t.name):
                target_series_name = t.name
        elif t.is_file():
            files = [t.resolve()]
        else:
            raise SystemExit(f"找不到：{args.target}")
        if not files and not target_series_name:
            print("没有找到任何 NN-协议-*.md。")
            return 1
    else:
        check_all_series = True
        files = protocol_files(root) if root.exists() else []
        if not files:
            discovered = discover_series(root) if root.exists() else {"series": []}
            if not discovered["series"]:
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

    if check_all_series or target_series_name:
        discovered = discover_series(root)
        for s in discovered["series"]:
            if target_series_name and s["name"] != target_series_name:
                continue
            if not s["errors"] and not s["warnings"]:
                continue
            tag = "FAIL" if s["errors"] else "INFO"
            print(f"{tag} [系列] {s['name']}（{len(s['protocols'])} 份）")
            for e in s["errors"]:
                print(f"       ERROR  {e}")
                bad += 1
            for w in s["warnings"]:
                print(f"       warn   {w}")

    print(f"\n{len(files)} 份 Protocol，{bad} 个错误。")
    return 1 if bad else 0


def cmd_list(args) -> int:
    root, source, _ = find_standards(args.standards_dir, getattr(args, "config", None))
    if not root.exists():
        return 0
    discovered = discover_series(root)
    if not discovered["series"] and not discovered["standalone"]:
        return 0

    if not discovered["series"]:
        for entry in discovered["standalone"]:
            p, fields = entry["path"], entry["fields"]
            print(f"{fields.get('版本', '?'):<5} {fields.get('日期', '?'):<10} {_display(p, root)}")
        return 0

    for s in discovered["series"]:
        doc_tag = f"说明 {s['doc']['version']}" if s["doc"] else "未建系列说明"
        print(f"## 系列：{s['name']}（{len(s['protocols'])} 份 · {doc_tag}）")
        for entry in s["protocols"]:
            p, fields = entry["path"], entry["fields"]
            order_tag = f"{entry['order_label']:<4}" if entry["order_label"] else ""
            print(f"{order_tag}{fields.get('版本', '?'):<5} {fields.get('日期', '?'):<10} {_display(p, root)}")
        print()

    if discovered["standalone"]:
        print(f"## 独立标准（{len(discovered['standalone'])} 份）")
        for entry in discovered["standalone"]:
            p, fields = entry["path"], entry["fields"]
            print(f"{fields.get('版本', '?'):<5} {fields.get('日期', '?'):<10} {_display(p, root)}")
    return 0


def cmd_series_new(args) -> int:
    standards, source, lab_root = find_standards(args.standards_dir, getattr(args, "config", None))
    series_name = _safe_name(args.name)
    if any(part in ("", ".", "..") for part in re.split(r"[\\/]+", series_name)):
        raise SystemExit("--name 不合法。")
    series_dir = standards / series_name
    existing_doc = find_series_doc(series_dir)
    if existing_doc is not None:
        raise SystemExit(f"该系列已存在说明文档：{existing_doc}")
    if not SERIES_TEMPLATE.exists():
        raise SystemExit(f"系列说明模板缺失：{SERIES_TEMPLATE}")

    day = args.date or date.today().isoformat()
    if not DATE_RE.fullmatch(day):
        raise SystemExit("--date 需要 YYYY-MM-DD 形式。")

    version = args.version or "v1"
    parse_version(version)
    title = (args.title or f"{series_name}系列说明").strip()
    target = series_dir / f"{SERIES_PREFIX}{series_name}.md"
    location = _location_for(series_dir, standards, lab_root)

    existing_protos = []
    if series_dir.is_dir():
        proto_meta = [(p, read_meta(p.read_text(encoding="utf-8"))) for p in protocol_files(series_dir)]
        proto_meta.sort(key=lambda item: _protocol_sort_key(item[0], item[1], {}))
        existing_protos = proto_meta

    if existing_protos:
        row_lines = []
        for idx, (p, fields) in enumerate(existing_protos, 1):
            pv = fields.get("版本", "v1")
            scope = fields.get("适用范围", "—")
            m = PROTOCOL_NAME_RE.match(p.stem)
            theme = m.group(3) if m else p.stem
            row_lines.append(f"| {idx} | {theme} | `{p.stem}` | {pv} | {_clean_cell(scope)} |")
        proto_rows = "\n".join(row_lines)
        change_text = args.change or f"初稿：建立系列说明并收录现有 {len(existing_protos)} 份 Protocol"
    else:
        proto_rows = "| 1 | 待补 | — | — | 待补 |"
        change_text = args.change or "初稿：建立系列说明骨架"

    text = SERIES_TEMPLATE.read_text(encoding="utf-8")
    mapping = {
        "{{TITLE}}": title,
        "{{ENGLISH_TITLE}}": args.english or "（英文标题待补）",
        "{{VERSION}}": version,
        "{{DATE}}": day,
        "{{STATUS}}": CURRENT,
        "{{LOCATION}}": location,
        "{{SCOPE}}": args.scope or f"{series_name}系列全部组内标准",
        "{{ONE_LINE}}": (args.one_line or f"待补：用一句话说明「{series_name}」系列解决什么问题。").replace("**", "").strip(),
        "{{USAGE}}": args.usage or "第一次使用本系列的同学，先看第 2 节顺序，再按第 3 节打开对应 Protocol。",
        "{{PURPOSE}}": f"待补：说明「{series_name}」系列覆盖的范围、适用对象与不适用场景。",
        "{{FLOW}}": "待补：按执行或阅读顺序写清各份 Protocol 的衔接关系。",
        "{{PROTOCOL_ROWS}}": proto_rows,
        "{{SERIES_NAME}}": series_name,
        "{{CHANGE}}": change_text,
        "{{WHY}}": args.why or "统一管理系列内 Protocol",
    }
    for key, value in mapping.items():
        text = text.replace(key, value)

    if args.dry_run:
        print(f"[dry-run] 会新建系列说明：{target}（收录 {len(existing_protos)} 份现有 Protocol）")
        return 0

    series_dir.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"已新建系列说明：{target}")
    print(f"  收录现有 Protocol：{len(existing_protos)} 份 · 版本 {version} · {day}")
    print("  下一步：补齐定位与执行顺序，然后跑 check 验证系列一致性。")
    return 0


def cmd_series_list(args) -> int:
    root, source, _ = find_standards(args.standards_dir, getattr(args, "config", None))
    if not root.exists():
        print("0 个系列，0 份独立标准。")
        return 0
    discovered = discover_series(root)
    if not discovered["series"]:
        print(f"0 个系列，{len(discovered['standalone'])} 份独立标准。")
        return 0
    for s in discovered["series"]:
        doc_status = f"{s['doc']['path'].name}（{s['doc']['version']}）" if s["doc"] else "未建说明"
        warn_tag = f"  [待同步 {len(s['unlisted'])}]" if s["unlisted"] else ""
        err_tag = f"  [幽灵引用 {len(s['ghosts'])}]" if s["ghosts"] else ""
        print(f"{s['name']}  {len(s['protocols'])} 份  {doc_status}{warn_tag}{err_tag}")
    if discovered["standalone"]:
        print(f"（独立标准）  {len(discovered['standalone'])} 份")
    return 0


def cmd_migrate(args) -> int:
    target = _resolve_protocol_path(args.file, args.standards_dir, getattr(args, "config", None))
    if ARCHIVE_DIR in target.parts:
        raise SystemExit("这是归档里的旧版本，不能改。请改现行版（上级目录里的同名 .md）。")

    text = target.read_text(encoding="utf-8")
    new_text, rows, changed = migrate_changelog_text(text)
    if not changed:
        print(f"已是四列表格，无需转换：{target}")
        return 0

    table_preview = "\n".join(
        [
            "| 版本 | 日期 | 改了什么 | 为什么 |",
            "| --- | --- | --- | --- |",
            *(f"| {v} | {d} | {c} | {w} |" for v, d, c, w in rows),
        ]
    )

    if not args.apply:
        print(f"[预览] 将转换 {target} 的变更记录（共 {len(rows)} 行），当前未改动文件：\n")
        print(table_preview)
        print("\n确认无误后加 --apply 执行写入。")
        return 0

    target.write_text(new_text, encoding="utf-8", newline="\n")
    print(f"已转换变更记录为四列表格：{target}（共 {len(rows)} 行）")
    print("  下一步：跑 check 验证：")
    print(f'    python "{Path(__file__).resolve()}" check "{target}"')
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
    p.add_argument("--category", default="", help="组内标准下的系列目录（可选）")
    p.add_argument("--order", default="", help="可选：系列内显式序号（写入元数据表，如 1 / 01 / 2.1）")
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

    p = sub.add_parser("migrate", parents=[shared], help="将旧式列表变更记录转为标准四列表格（默认只预览）")
    p.add_argument("file", help="现行版 .md 的路径，或相对组内标准目录的路径/文件名")
    p.add_argument("--apply", action="store_true", help="确认后写入文件")
    p.set_defaults(func=cmd_migrate)

    p = sub.add_parser("check", parents=[shared], help="体检 Protocol 元数据/模板/变更记录")
    p.add_argument("target", nargs="?", default=None)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("list", parents=[shared], help="按系列与独立标准列出所有 Protocol 的版本")
    p.set_defaults(func=cmd_list)

    ps = sub.add_parser("series", help="管理协议系列（Series）及 00-说明-*.md 总纲")
    ps_sub = ps.add_subparsers(dest="series_cmd", required=True)
    psn = ps_sub.add_parser("new", parents=[shared], help="新建系列说明文档（自动收录该目录下已有 Protocol）")
    psn.add_argument("--name", required=True, help="系列目录名，如 论文写作")
    psn.add_argument("--title", default="", help="系列标题（默认 <系列名>系列说明）")
    psn.add_argument("--english", default="")
    psn.add_argument("--scope", default="")
    psn.add_argument("--one-line", dest="one_line", default="")
    psn.add_argument("--usage", default="")
    psn.add_argument("--date", default=None)
    psn.add_argument("--version", default="v1")
    psn.add_argument("--change", default=None)
    psn.add_argument("--why", default=None)
    psn.add_argument("--dry-run", action="store_true")
    psn.set_defaults(func=cmd_series_new)

    psl = ps_sub.add_parser("list", parents=[shared], help="列出所有协议系列及其说明文档状态")
    psl.set_defaults(func=cmd_series_list)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
