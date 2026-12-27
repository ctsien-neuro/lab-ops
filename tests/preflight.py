#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分发前全身体检：结构、许可、变体隔离、引用、编码、平台耦合、版本一致性。

    python tests/preflight.py --variant beta
    python tests/preflight.py --variant public --against <你的数据文件...>

--against 会给 desensitize.py 传参，顺带跑数据脱敏。
退出码 0 = 可以发，1 = 有阻塞项。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PUBLIC_ONLY_ABSENT = {
    "NOTICE.md",
    "BETA-TERMS.md",
    "DISTRIBUTION-BETA.md",
    "LICENSE-public.txt",
    "scripts/make_dist.py",
}
BETA_ONLY_PRESENT = set(PUBLIC_ONLY_ABSENT)

REQUIRED_COMMON = [
    "SKILL.md",
    "README.md",
    "QUICKSTART.md",
    "INSTALL.md",
    "CHANGELOG.md",
    "LICENSE",
    "CITATION.cff",
    "references/conventions.md",
    "references/equipment.md",
    "references/ideas.md",
    "references/people.md",
    "references/projects.md",
    "references/schedules.md",
    "references/group-protocol.md",
    "references/group-protocol-conventions.md",
    "references/group-protocol-authoring.md",
    "scripts/lab_common.py",
    "scripts/lab_check.py",
    "scripts/lab_init.py",
    "scripts/roster.py",
    "scripts/lab_equip.py",
    "scripts/lab_archive.py",
    "scripts/lab_guard.py",
    "scripts/lab_protocol.py",
    "tests/smoke.py",
    "tests/desensitize.py",
    "assets/equipment-defaults.json",
    "assets/templates/TEAM.md",
    "assets/templates/ALUMNI.md",
    "assets/templates/IDEAS.md",
    "assets/templates/EQUIPMENT.md",
    "assets/templates/PROJECT_INDEX.md",
    "assets/templates/projects/_template/00-立项书.md",
    "assets/templates/projects/_template/01-档案.md",
    "assets/templates/projects/_template/02-协议-模板.md",
    "assets/templates/group-protocol.md",
]

PLATFORM_BANNED = ["import dsh", "cordis", "schedule_create", "winreg", "msvcrt", "os.startfile"]

problems: list[str] = []


def fail(msg: str) -> None:
    problems.append(msg)


def rel_files() -> list[Path]:
    return [p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts]


def check_structure(variant: str) -> None:
    for item in REQUIRED_COMMON:
        if not (ROOT / item).exists():
            fail(f"缺文件：{item}")
    if variant == "beta":
        for item in sorted(BETA_ONLY_PRESENT):
            if not (ROOT / item).exists():
                fail(f"测试包缺测试期文件：{item}")
    if variant == "public":
        for item in sorted(PUBLIC_ONLY_ABSENT):
            if (ROOT / item).exists():
                fail(f"公开版不该含：{item}")


def check_forbidden() -> None:
    for path in rel_files():
        name = path.name
        rel = path.relative_to(ROOT).as_posix()
        if name == "lab.config.json":
            fail(f"本机配置被打进包：{rel}")
        if path.suffix == ".pyc" or "__pycache__" in path.parts:
            fail(f"编译缓存被打进包：{rel}")
        if ".bak-" in name:
            fail(f"备份文件被打进包：{rel}")
        if name in {".DS_Store", "Thumbs.db", "desktop.ini"}:
            fail(f"系统垃圾被打进包：{rel}")


def check_license(variant: str, allow_stamped: bool = False) -> None:
    head = (ROOT / "LICENSE").read_text(encoding="utf-8")[:400]
    if variant == "public":
        if "MIT License" not in head:
            fail("公开版 LICENSE 不是 MIT")
        if "内部评估" in head:
            fail("公开版 LICENSE 仍写着测试期条款")
    else:
        if "内部评估许可" not in head:
            fail("测试包 LICENSE 不是内部评估许可")
        pub = ROOT / "LICENSE-public.txt"
        if pub.exists() and "MIT License" not in pub.read_text(encoding="utf-8"):
            fail("LICENSE-public.txt 不是 MIT")
        notice = ROOT / "NOTICE.md"
        if not allow_stamped and notice.exists() and "{{TO}}" not in notice.read_text(encoding="utf-8"):
            fail("测试主包的 NOTICE 已盖章（{{TO}} 被替换），不能作为母版继续分发")


def check_placeholders(variant: str) -> None:
    allow = {"NOTICE.md", "LICENSE"} if variant == "beta" else set()
    for path in ROOT.glob("*.md"):
        if path.name in allow:
            continue
        text = path.read_text(encoding="utf-8")
        hits = re.findall(r"\{\{[A-Z_]+\}\}", text)
        if hits:
            fail(f"{path.name} 里有未替换占位符：{sorted(set(hits))}")


def check_crossrefs() -> None:
    pattern = re.compile(r"(references/[\w\u4e00-\u9fa5.-]+|scripts/[\w\u4e00-\u9fa5-]+\.py|tests/[\w\u4e00-\u9fa5-]+\.py|assets/[\w\u4e00-\u9fa5/._-]+)")
    for name in ("SKILL.md", "README.md", "QUICKSTART.md", "INSTALL.md"):
        path = ROOT / name
        if not path.exists():
            continue
        for ref in set(pattern.findall(path.read_text(encoding="utf-8"))):
            ref = ref.rstrip("。，)）")
            if not (ROOT / ref).exists():
                fail(f"{name} 引用了不存在的文件：{ref}")


def check_encoding() -> None:
    for path in rel_files():
        if path.suffix.lower() not in {".md", ".py", ".json", ".txt"}:
            continue
        raw = path.read_bytes()
        rel = path.relative_to(ROOT).as_posix()
        if raw.startswith(b"\xef\xbb\xbf"):
            fail(f"含 BOM（别的平台可能解析失败）：{rel}")
        if b"\r\n" in raw:
            fail(f"含 CRLF 换行：{rel}")


def check_platform_and_io() -> None:
    for path in (ROOT / "scripts").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        for token in PLATFORM_BANNED:
            if token in text:
                fail(f"{path.name} 含平台耦合代码：{token}")
        if re.search(r"\.read_text\(\s*\)", text) or re.search(r"write_text\([^)]*\)\s*$", text, re.M):
            if ".read_text()" in text:
                fail(f"{path.name} 有未指定编码的 read_text()")


def check_docs_consistency(variant: str) -> None:
    """README 里写的东西必须和包里实际的一致——这是最容易漂的地方。"""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    # 许可描述：测试包必须承认有测试期许可，公开版必须提 MIT
    if variant == "beta" and "内部评估许可" not in readme:
        fail("README 没提到测试期许可，和 LICENSE 会对不上")
    if variant == "public" and "MIT" not in readme:
        fail("README 没提到 MIT 许可")

    # 测试条数：README 声称的条数必须等于 smoke.py 里实际的 case 数
    m = re.search(r"smoke\.py[（(](\d+)\s*(?:条|cases|tests)", readme)
    if m:
        actual = len(re.findall(r"^\s+case\(", (ROOT / "tests" / "smoke.py").read_text(encoding="utf-8"), re.M))
        if int(m.group(1)) != actual:
            fail(f"README 写 smoke {m.group(1)} 条，实际 {actual} 条")

    # 脚本清单：README 里的短名要能对上实际文件（init -> lab_init.py）
    # 公开版故意剥掉 make_dist.py，所以对公开版允许它出现在 README 里
    allowed_absent = {"make_dist"} if variant == "public" else set()
    for name in re.findall(r"scripts/\s+([a-z_ /]+)", readme):
        for part in name.replace("/", " ").split():
            if not part or part in allowed_absent:
                continue
            candidates = [f"{part}.py", f"lab_{part}.py", f"make_{part}.py"]
            if not any((ROOT / "scripts" / c).exists() for c in candidates):
                fail(f"README 的脚本清单提到不存在的脚本：{part}")


def check_version() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if not re.search(r"^## v\d", changelog, re.M):
        fail("CHANGELOG.md 里没有版本标题（## v1.0 …）")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--variant", choices=["beta", "public"], required=True)
    ap.add_argument("--against", nargs="*", default=None, help="本实验室数据文件，交给 desensitize.py")
    ap.add_argument("--allow-stamped", action="store_true", help="校验已发出的副本时加这个；母版打包不要加")
    ap.add_argument("--allow-contact", action="append", default=[], help="公开联系信息（如作者邮箱），传给脱敏检查放行")
    args = ap.parse_args()

    print(f"# 分发前体检（{args.variant}）\n目录：{ROOT}\n")
    check_structure(args.variant)
    check_forbidden()
    check_license(args.variant, args.allow_stamped)
    check_placeholders(args.variant)
    check_crossrefs()
    check_encoding()
    check_platform_and_io()
    check_version()
    check_docs_consistency(args.variant)

    if args.against:
        script = ROOT / "tests" / "desensitize.py"
        cmd = [sys.executable, str(script), "--skill", str(ROOT), "--against", *args.against]
        for value in args.allow_contact:
            cmd += ["--allow", value]
        proc = subprocess.run(
            cmd,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        tail = (proc.stdout or "").strip().splitlines()[-1:] or [""]
        print(f"脱敏（数据基线）：{tail[0]}")
        if proc.returncode != 0:
            fail("脱敏检查未通过")

    files = len(rel_files())
    print(f"文件数：{files}")
    if problems:
        print(f"\n## 阻塞项 {len(problems)} 条\n")
        for p in problems:
            print(f"- {p}")
        return 1
    print("\n全部通过：结构、许可、隔离、引用、编码、平台、版本都干净。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
