#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分发前脱敏检查：用本实验室的数据文件当基线，反查技能目录有没有带出去。

思路比手写黑名单可靠：从 TEAM.md / ALUMNI.md / EQUIPMENT.md / 课题索引 里抽出
姓名、拼音、缩写、课题名、设备型号，再去技能目录里逐个搜。凡是数据里有的词，
出现在技能里就是可疑。

    python tests/desensitize.py --against D:\\lab\\people\\TEAM.md D:\\lab\\equipment\\EQUIPMENT.md
    python tests/desensitize.py --against <文件...> --skill <技能目录>

另外总会检查：绝对路径、邮箱、电话、密钥、URL 里的私有字段。
退出码 0 = 干净，1 = 命中。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

GENERIC_PATTERNS = [
    (r"[A-Za-z]:\\+[^\s|`\"',;]+", "Windows 绝对路径"),
    (r"/(?:home|Users)/[^\s|`\"',;]+", "POSIX 绝对路径"),
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "邮箱"),
    (r"(?<!\d)1[3-9]\d{9}(?!\d)", "手机号"),
    (r"sk-[A-Za-z0-9]{16,}", "疑似 API key"),
    (r"BEGIN [A-Z ]*PRIVATE KEY", "私钥"),
    (r"(?i)(api[_-]?key|password|token)\s*[:=]\s*\S+", "凭据字样"),
]

# 文档里的示例路径/邮箱不算泄露
PLACEHOLDER_RE = re.compile(
    r"^(?:[A-Za-z]:\\+(?:lab|path|your[-_]?lab|示例)[^|`]*"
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

TEXT_SUFFIXES = {".md", ".py", ".json", ".txt", ".yml", ".yaml", ".toml", ".cff"}


TOKEN_COLUMNS = ("姓名", "拼音", "缩写", "姓氏", "课题名", "名称", "型号", "负责人", "学生")


def tokens_from_data(paths: list[Path]) -> dict[str, str]:
    """从实验室数据文件里抽取敏感词。返回 {词: 来源说明}。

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
        text = path.read_text(encoding="utf-8")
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


def scan(skill: Path, tokens: dict[str, str], allow: set[str] | None = None) -> list[tuple[Path, int, str, str, str]]:
    hits = []
    for path in sorted(skill.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if "__pycache__" in path.parts:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(lines, 1):
            for token, origin in tokens.items():
                if token in SAMPLE_WHITELIST:
                    continue
                if token in line:
                    hits.append((path, lineno, token, origin, line.strip()))
            allow = allow or set()
            for pattern, label in GENERIC_PATTERNS:
                for match in re.finditer(pattern, line):
                    matched = match.group(0).strip()
                    if PLACEHOLDER_RE.match(matched) or matched in allow:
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
    ap.add_argument("--against", nargs="+", required=True, help="本实验室数据文件，作为基线")
    ap.add_argument("--skill", default=None, help="技能目录，默认本脚本的上级目录")
    ap.add_argument("--allow", action="append", default=[], help="显式允许的公开联系信息（如作者邮箱，可重复）")
    args = ap.parse_args()

    skill = Path(args.skill).resolve() if args.skill else Path(__file__).resolve().parent.parent
    tokens = tokens_from_data([Path(p) for p in args.against])
    print(f"基线词条：{len(tokens)} 个（来自 {len(args.against)} 个文件）")
    print(f"扫描目录：{skill}\n")

    hits = scan(skill, tokens, set(args.allow))
    if not hits:
        print("没有命中：技能目录里没有出现你数据里的词，也没有绝对路径 / 邮箱 / 密钥。")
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
