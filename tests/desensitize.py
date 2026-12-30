#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分发前脱敏检查：通用隐私/路径/凭据扫描 + 本实验室外部数据基线反查。

支持两种用法：
1. 仅通用扫描（无需指定数据文件，每次体检都应跑）：
       python tests/desensitize.py
2. 叠加本实验室外部数据基线（最可靠，绝不把真实词条写死进仓库）：
       python tests/desensitize.py --against D:\\lab\\people\\TEAM.md D:\\lab\\equipment\\EQUIPMENT.md
       python tests/desensitize.py --against-dir D:\\lab

检查项：
- 通用规则：Windows/POSIX 绝对路径、真实用户名目录、邮箱、手机号、内网 IP、常见 API Key / Token、私钥、凭据字样
- 数据基线：从外部实验室数据文件抽取姓名、拼音、缩写、课题名、设备名与型号，反查目标目录是否泄露或引用

退出码 0 = 干净，1 = 命中。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

GENERIC_PATTERNS = [
    (r"(?<![A-Za-z0-9_/:])[A-Za-z]:\\+[^\s|`\"',;)>]+", "Windows 绝对路径"),
    (r"(?<![A-Za-z0-9_/:])[A-Za-z]:/[A-Za-z0-9_\u4e00-\u9fa5.-][^\s|`\"',;)>]*", "Windows 绝对路径"),
    (r"/(?:home|Users)/[^\s|`\"',;)>]+", "POSIX 用户目录路径"),
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "邮箱"),
    (r"(?<!\d)1[3-9]\d{9}(?!\d)", "手机号"),
    (
        r"(?<!\d)(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(?!\d)",
        "内网 IP 地址",
    ),
    (r"sk-[A-Za-z0-9]{16,}", "疑似 API key"),
    (r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}", "疑似 GitHub token"),
    (r"github_pat_[A-Za-z0-9_]{20,}", "疑似 GitHub PAT"),
    (r"AIza[0-9A-Za-z_-]{20,}", "疑似 Google API key"),
    (r"AKIA[0-9A-Z]{16}", "疑似 AWS Access Key"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "疑似 Slack token"),
    (r"BEGIN [A-Z ]*PRIVATE KEY", "私钥"),
    (r"(?i)(api[_-]?key|password|passwd|secret[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*['\"]?[^\s'\"`,;]{6,}", "凭据字样"),
]

# 文档里的示例路径/邮箱不算泄露
PLACEHOLDER_RE = re.compile(
    r"^(?:[A-Za-z]:(?:\\+|/)(?:lab|path|your[-_]?lab|示例)[^|`]*"
    r"|/path/to[^|`]*"
    r"|you@example\.com"
    r"|[\w.+-]+@example\.(?:com|org))$",
    re.IGNORECASE,
)

SAMPLE_WHITELIST = {
    "张三", "李四", "王五", "赵六", "小李", "小张", "张伟", "李敏",
    "硕博甲", "直博甲", "博后乙", "博士甲", "普通乙", "诱饵甲",
    "某装置", "测试用", "自定义课题", "痛觉敏化",
}

TEXT_SUFFIXES = {
    ".md", ".py", ".json", ".txt", ".yml", ".yaml", ".toml", ".cff",
    ".sh", ".ps1", ".bat", ".cmd", ".cfg", ".ini", ".csv", ".tsv",
    ".xml", ".html", ".css", ".js", ".ts", ".env",
}

DATA_DIR_SUFFIXES = {".md", ".txt", ".tsv", ".csv", ".json"}
DEFAULT_SKIP_DIRS = {".git", "__pycache__"}

TOKEN_COLUMNS = ("姓名", "拼音", "缩写", "姓氏", "课题名", "名称", "型号", "负责人", "学生")


def collect_data_files(files: list[Path], dirs: list[Path]) -> list[Path]:
    """合并显式文件与目录递归发现的外部实验室数据文件。"""
    collected: list[Path] = []
    seen: set[Path] = set()

    def push(path: Path) -> None:
        resolved = path.expanduser().resolve()
        if resolved not in seen:
            seen.add(resolved)
            collected.append(resolved)

    for f in files:
        push(f)
    for d in dirs:
        root = d.expanduser().resolve()
        if not root.exists():
            print(f"跳过（目录不存在）：{d}")
            continue
        if root.is_file():
            push(root)
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            if any(part in DEFAULT_SKIP_DIRS for part in p.parts):
                continue
            if p.suffix.lower() in DATA_DIR_SUFFIXES:
                push(p)
    return collected


def tokens_from_data(paths: list[Path]) -> dict[str, str]:
    """从外部实验室数据文件里抽取敏感词。返回 {词: 来源说明}。

    只从「姓名 / 拼音 / 缩写 / 课题名 / 名称 / 型号」这些列取，
    避免把状态词、日期也当成敏感词，否则满屏误报。
    """
    tokens: dict[str, str] = {}

    def add(value: str, origin: str) -> None:
        value = value.strip()
        if len(value) < 2 or value in {"—", "-", "（暂无）"}:
            return
        tokens.setdefault(value, origin)
        if re.fullmatch(r"[A-Za-z][A-Za-z .]{2,30}", value):
            for part in value.split():
                if len(part) >= 3:
                    tokens.setdefault(part, origin)

    for path in paths:
        if not path.exists():
            print(f"跳过（不存在）：{path}")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        block: list[list[str]] = []
        for line in text.splitlines() + [""]:
            if line.strip().startswith("|"):
                block.append([c.strip() for c in line.strip().strip("|").split("|")])
                continue
            if block:
                header = block[0]
                wanted = [i for i, h in enumerate(header) if any(k in h for k in TOKEN_COLUMNS)]
                for row in block[2:]:
                    for i in wanted:
                        if i >= len(row):
                            continue
                        value = row[i]
                        add(value, f"{path.name} 的「{header[i]}」列")
                        # 课题名 / 型号常是长句，拆出有辨识度的片段
                        if any(k in header[i] for k in ("课题名", "名称", "型号")):
                            for part in re.split(r"[\s，。、；：（）()\[\]·\-/]+", value):
                                if len(part) >= 4:
                                    tokens.setdefault(part, f"{path.name} 的「{header[i]}」列片段")
                block = []
    return tokens


def scan(
    skill: Path,
    tokens: dict[str, str],
    allow: set[str] | None = None,
    file_allow: dict[str, set[str]] | None = None,
    skip_dirs: set[str] | None = None,
) -> list[tuple[Path, int, str, str, str]]:
    hits = []
    global_allow = allow or set()
    scoped_allow = file_allow or {}
    ignored_dirs = DEFAULT_SKIP_DIRS | (skip_dirs or set())

    for path in sorted(skill.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(skill)
        if any(part in ignored_dirs for part in rel.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != ".env":
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        rel_posix = rel.as_posix()
        allowed_here = global_allow | scoped_allow.get(rel_posix, set())
        for lineno, line in enumerate(lines, 1):
            for token, origin in tokens.items():
                if token in SAMPLE_WHITELIST or token in allowed_here:
                    continue
                if token in line:
                    hits.append((path, lineno, token, origin, line.strip()))
            for pattern, label in GENERIC_PATTERNS:
                for match in re.finditer(pattern, line):
                    matched = match.group(0).strip()
                    if PLACEHOLDER_RE.match(matched) or matched in allowed_here:
                        continue
                    hits.append((path, lineno, label, "通用规则", line.strip()))
                    break
    # 同一行同一原因只报一次
    seen = set()
    unique = []
    for hit in hits:
        key = (hit[0], hit[1], hit[2])
        if key in seen:
            continue
        seen.add(key)
        unique.append(hit)
    return unique


def main() -> int:
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--against", nargs="*", default=[], help="本实验室外部数据文件，作为基线（可省略以仅跑通用扫描）")
    ap.add_argument("--against-dir", nargs="*", default=[], help="本实验室外部数据目录，递归抽取基线词条")
    ap.add_argument("--skill", default=None, help="目标目录，默认本脚本的上级目录")
    ap.add_argument("--allow", action="append", default=[], help="显式允许的公开联系信息（如作者邮箱，可重复）")
    ap.add_argument("--skip-dir", action="append", default=[], help="额外跳过的顶层/子目录名（可重复）")
    args = ap.parse_args()

    skill = Path(args.skill).resolve() if args.skill else Path(__file__).resolve().parent.parent
    data_files = collect_data_files([Path(p) for p in args.against], [Path(p) for p in args.against_dir])
    tokens = tokens_from_data(data_files) if data_files else {}

    if data_files:
        print(f"基线词条：{len(tokens)} 个（来自 {len(data_files)} 个外部文件）")
    else:
        print("基线词条：0 个（仅通用隐私/路径/凭据扫描）")
    print(f"扫描目录：{skill}\n")

    hits = scan(skill, tokens, set(args.allow), skip_dirs=set(args.skip_dir))
    if not hits:
        if data_files:
            print("没有命中：目标目录未出现外部基线词条，也没有绝对路径 / 邮箱 / 手机号 / 内网 IP / 密钥。")
        else:
            print("没有命中：目标目录没有绝对路径 / 邮箱 / 手机号 / 内网 IP / 密钥。")
        return 0

    print(f"命中 {len(hits)} 处：\n")
    for path, lineno, token, origin, line in hits:
        rel = path.relative_to(skill)
        print(f"  {rel}:{lineno}  「{token}」← {origin}")
        print(f"      {line[:140]}")
    return 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass
    raise SystemExit(main())
