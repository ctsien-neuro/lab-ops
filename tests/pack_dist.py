#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""严格白名单双目标打包脚本：只打包最小运行集，并在打包前做双重体检。

    python tests/pack_dist.py --out dist                           # 同时打出 skill.zip 与 google-plugin.zip
    python tests/pack_dist.py --format skill --out dist            # 只打 DSH / 通用独立 Skill 包
    python tests/pack_dist.py --format google-plugin --out dist    # 只打 Google Antigravity 插件包
    python tests/pack_dist.py --out dist --against-dir D:\\lab     # 叠加本实验室外部基线反查
    python tests/pack_dist.py --dry-run

流程（所检即所发）：
1. 先对源码仓跑 preflight（--variant public --target repo）
2. 按选定目标的严格白名单复制到临时暂存目录：
   - skill         -> lab-ops-v<ver>-skill.zip（扁平 Skill 根目录，解压到 ~/.dsh/skills/lab-ops/ 即用）
   - google-plugin -> lab-ops-v<ver>-google-plugin.zip（Google Antigravity 插件根目录，含 plugin.json + skills/lab-ops/）
3. 对每个暂存包再跑对应的 preflight（skill-dist / plugin-dist），确认零多余文件、零隐私泄露
4. 生成 zip 并输出精确文件数与 SHA-256

退出码 0 = 打包成功，1 = 体检未通过或失败。
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import preflight  # noqa: E402

REPO_ROOT = TESTS_DIR.parent


def detect_version(root: Path) -> str:
    cff = root / "CITATION.cff"
    if cff.exists():
        m = re.search(r"^version:\s*([^\s#]+)", cff.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip().strip("\"'")
    changelog = root / "CHANGELOG.md"
    if changelog.exists():
        m = re.search(r"^##\s+v([0-9][^\s（(]*)", changelog.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip()
    return "0.0"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_target(
    source_root: Path,
    fmt: str,
    version: str,
    out_dir: Path,
    args: argparse.Namespace,
) -> int:
    if fmt == "skill":
        target_mode = "skill-dist"
        zip_name = f"lab-ops-v{version}-skill.zip"
        # (source_rel, staged_rel)
        mapping = [
            *((f"{preflight.SKILL_SUBDIR}/{rel}", rel) for rel in preflight.SKILL_CORE_FILES),
            *((rel, rel) for rel in preflight.SHARED_DOCS),
        ]
        label = "DSH / 通用 Skill 最小包（skill-dist）"
    else:
        target_mode = "plugin-dist"
        zip_name = f"lab-ops-v{version}-google-plugin.zip"
        mapping = [(rel, rel) for rel in preflight.PLUGIN_DIST_FILES]
        label = "Google Antigravity 插件最小包（plugin-dist）"

    with tempfile.TemporaryDirectory(prefix=f"lab-ops-{fmt}-") as tmpdir:
        staged = Path(tmpdir) / "lab-ops"
        staged.mkdir(parents=True, exist_ok=True)

        for src_rel, dst_rel in mapping:
            src = source_root / src_rel
            dst = staged / dst_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        rc_dist, dist_problems, dist_notes = preflight.run_preflight(
            root=staged,
            variant="public",
            target=target_mode,
            against=args.against,
            against_dirs=args.against_dir,
            allow_contact=args.allow_contact,
            strict_contact=args.strict_contact,
        )
        print(f"\n## 分发暂存包体检：{label}")
        for note in dist_notes:
            print(f"  {note}")
        if rc_dist != 0:
            print(f"\n阻塞（{len(dist_problems)} 条），已中止打包 {fmt}：")
            for p in dist_problems:
                print(f"  - {p}")
            return 1

        zip_path = out_dir / zip_name
        if args.dry_run:
            print(f"  [dry-run] 校验通过，将打包 {len(mapping)} 个白名单文件到：{zip_path}")
            return 0

        out_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for _src_rel, dst_rel in sorted(mapping, key=lambda item: item[1]):
                zf.write(staged / dst_rel, arcname=f"lab-ops/{dst_rel}")

        digest = sha256_file(zip_path)
        print(f"  打包完成：{zip_path}")
        print(f"  包含文件：{len(mapping)} 个（不含 tests/、docs/、.agents/、.git/）")
        print(f"  SHA-256：{digest}")
        return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--source", default=None, help="源码仓库目录（默认当前仓库根目录）")
    ap.add_argument(
        "--format",
        choices=["all", "skill", "google-plugin"],
        default="all",
        help="打包目标：all=同时打出 skill 与 google-plugin 两份最小包",
    )
    ap.add_argument("--out", default="dist", help="输出目录（默认 dist，已被 .gitignore 忽略）")
    ap.add_argument("--version", default=None, help="覆盖版本号（默认从 CITATION.cff 自动读取）")
    ap.add_argument("--against", nargs="*", default=[], help="本实验室外部数据文件，作为脱敏基线")
    ap.add_argument("--against-dir", nargs="*", default=[], help="本实验室外部数据目录，递归作为脱敏基线")
    ap.add_argument("--allow-contact", action="append", default=[], help="显式放行的公开联系信息")
    ap.add_argument("--strict-contact", action="store_true", help="不自动放行 CITATION.cff 中的邮箱")
    ap.add_argument("--dry-run", action="store_true", help="只做双重体检与预览清单，不写出 zip")
    args = ap.parse_args()

    source_root = Path(args.source).expanduser().resolve() if args.source else REPO_ROOT
    version = args.version or detect_version(source_root)
    print(f"# 最小运行集白名单打包（v{version} / {args.format}）\n")

    # 1. 源码仓体检
    rc_repo, repo_problems, repo_notes = preflight.run_preflight(
        root=source_root,
        variant="public",
        target="repo",
        against=args.against,
        against_dirs=args.against_dir,
        allow_contact=args.allow_contact,
        strict_contact=args.strict_contact,
    )
    print("## 源码仓体检（repo）")
    for note in repo_notes:
        print(f"  {note}")
    if rc_repo != 0:
        print(f"\n阻塞（{len(repo_problems)} 条），已中止打包：")
        for p in repo_problems:
            print(f"  - {p}")
        return 1

    out_dir = Path(args.out).expanduser()
    if not out_dir.is_absolute():
        out_dir = (REPO_ROOT / out_dir).resolve()

    formats = ["skill", "google-plugin"] if args.format == "all" else [args.format]
    for fmt in formats:
        rc = build_target(source_root, fmt, version, out_dir, args)
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
