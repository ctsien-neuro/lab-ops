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
import subprocess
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


def sync_dist_branch(
    source_root: Path,
    staged_dir: Path,
    mapping: list[tuple[str, str]],
    version: str,
    branch_name: str,
    commit_scope: str = "skill",
    fallback_parent_ref: str | None = None,
    dry_run: bool = False,
) -> int:
    """将已通过体检的最小包写入本地 Git 分支（不动工作区与暂存区）。"""
    if not (source_root / ".git").exists():
        print(f"  [{commit_scope}-branch] 跳过：{source_root} 不是 git 仓库")
        return 1

    def git(args: list[str], env: dict[str, str] | None = None, input_bytes: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            ["git", *args],
            cwd=str(source_root),
            env=env,
            input=input_bytes,
            capture_output=True,
            check=False,
        )

    def rev_parse(ref: str) -> str | None:
        proc = git(["rev-parse", "--verify", "--quiet", ref])
        if proc.returncode != 0:
            return None
        val = proc.stdout.decode("utf-8", errors="replace").strip()
        return val or None

    main_sha = rev_parse("HEAD^{commit}")
    main_short = main_sha[:7] if main_sha else "unknown"
    ref_full = f"refs/heads/{branch_name}"
    existing_branch = rev_parse(ref_full)
    parent_sha = existing_branch or (rev_parse(fallback_parent_ref) if fallback_parent_ref else None)

    if dry_run:
        parent_desc = parent_sha[:7] if parent_sha else "orphan"
        print(f"  [dry-run] 将同步 {len(mapping)} 个文件到分支 {branch_name}（parent={parent_desc}）")
        return 0

    import os

    with tempfile.TemporaryDirectory(prefix=f"lab-ops-{commit_scope}-idx-") as idx_dir:
        idx_file = Path(idx_dir) / "index"
        env = dict(os.environ)
        env["GIT_INDEX_FILE"] = str(idx_file)

        for _src_rel, dst_rel in sorted(mapping, key=lambda item: item[1]):
            file_path = staged_dir / dst_rel
            hproc = git(["hash-object", "-w", "--", str(file_path)], env=env)
            if hproc.returncode != 0:
                print(f"  [{commit_scope}-branch] hash-object 失败：{dst_rel}: {hproc.stderr.decode('utf-8', 'replace').strip()}")
                return 1
            blob_sha = hproc.stdout.decode("utf-8", errors="replace").strip()
            uproc = git(["update-index", "--add", "--cacheinfo", f"100644,{blob_sha},{dst_rel}"], env=env)
            if uproc.returncode != 0:
                print(f"  [{commit_scope}-branch] update-index 失败：{dst_rel}: {uproc.stderr.decode('utf-8', 'replace').strip()}")
                return 1

        tproc = git(["write-tree"], env=env)
        if tproc.returncode != 0:
            print(f"  [{commit_scope}-branch] write-tree 失败：{tproc.stderr.decode('utf-8', 'replace').strip()}")
            return 1
        tree_sha = tproc.stdout.decode("utf-8", errors="replace").strip()

    if existing_branch:
        old_tree = rev_parse(f"{existing_branch}^{{tree}}")
        if old_tree == tree_sha:
            print(f"  分支未变化：{branch_name}（{existing_branch[:7]}，tree={tree_sha[:7]}）")
            return 0

    msg = f"chore({commit_scope}): sync {commit_scope}-dist snapshot for v{version} (from {main_short})\n"
    commit_cmd = ["commit-tree", tree_sha]
    if parent_sha:
        commit_cmd += ["-p", parent_sha]
    cproc = git(commit_cmd, input_bytes=msg.encode("utf-8"))
    if cproc.returncode != 0:
        print(f"  [{commit_scope}-branch] commit-tree 失败：{cproc.stderr.decode('utf-8', 'replace').strip()}")
        return 1
    new_sha = cproc.stdout.decode("utf-8", errors="replace").strip()

    rproc = git(["update-ref", ref_full, new_sha])
    if rproc.returncode != 0:
        print(f"  [{commit_scope}-branch] update-ref 失败：{rproc.stderr.decode('utf-8', 'replace').strip()}")
        return 1

    parent_desc = parent_sha[:7] if parent_sha else "orphan"
    print(f"  已同步分支：{branch_name} → {new_sha[:7]}（parent={parent_desc}，{len(mapping)} 个文件）")
    return 0


def sync_skill_branch(
    source_root: Path,
    staged_dir: Path,
    mapping: list[tuple[str, str]],
    version: str,
    branch_name: str,
    dry_run: bool = False,
) -> int:
    return sync_dist_branch(
        source_root=source_root,
        staged_dir=staged_dir,
        mapping=mapping,
        version=version,
        branch_name=branch_name,
        commit_scope="skill",
        fallback_parent_ref="refs/tags/v1.3^{commit}",
        dry_run=dry_run,
    )


def target_spec(fmt: str, version: str) -> tuple[str, str, list[tuple[str, str]], str]:
    skill_mapped = [
        (f"{preflight.SKILL_SUBDIR}/{rel}", f"{preflight.SKILL_SUBDIR}/{rel}")
        for rel in preflight.SKILL_CORE_FILES
    ]
    shared_docs_mapped = [(rel, rel) for rel in preflight.SHARED_DOCS]
    shared_dash_mapped = [(rel, rel) for rel in preflight.SHARED_DASHBOARD_FILES]

    if fmt == "skill":
        return (
            "skill-dist",
            f"lab-ops-v{version}-skill.zip",
            [
                *((f"{preflight.SKILL_SUBDIR}/{rel}", rel) for rel in preflight.SKILL_CORE_FILES),
                *shared_docs_mapped,
            ],
            "DSH / 通用 Skill 最小包（skill-dist）",
        )
    if fmt == "codex-plugin":
        return (
            "codex-plugin-dist",
            f"lab-ops-v{version}-codex-plugin.zip",
            [
                *((f"platforms/codex/{rel}", rel) for rel in preflight.CODEX_ADAPTER_FILES),
                *shared_dash_mapped,
                *shared_docs_mapped,
                *skill_mapped,
            ],
            "OpenAI Codex 插件最小包（codex-plugin-dist）",
        )
    if fmt == "workbuddy-plugin":
        return (
            "workbuddy-plugin-dist",
            f"lab-ops-v{version}-workbuddy-plugin.zip",
            [
                *((f"platforms/workbuddy/{rel}", rel) for rel in preflight.WORKBUDDY_ADAPTER_FILES),
                *shared_dash_mapped,
                *shared_docs_mapped,
                *skill_mapped,
            ],
            "腾讯 WorkBuddy 插件最小包（workbuddy-plugin-dist）",
        )
    if fmt == "dsh-plugin":
        return (
            "dsh-plugin-dist",
            f"lab-ops-v{version}-dsh-plugin.zip",
            [
                *((f"platforms/dsh/{rel}", rel) for rel in preflight.DSH_ADAPTER_FILES),
                *shared_dash_mapped,
                *shared_docs_mapped,
                *skill_mapped,
            ],
            "DeepSeek Harness Cordis 插件最小包（dsh-plugin-dist）",
        )
    # google-plugin
    return (
        "plugin-dist",
        f"lab-ops-v{version}-google-plugin.zip",
        [(rel, rel) for rel in preflight.PLUGIN_DIST_FILES],
        "Google Antigravity 插件最小包（plugin-dist）",
    )


def build_target(
    source_root: Path,
    fmt: str,
    version: str,
    out_dir: Path,
    args: argparse.Namespace,
) -> int:
    target_mode, zip_name, mapping, label = target_spec(fmt, version)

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
            if fmt == "skill" and args.sync_skill_branch:
                return sync_skill_branch(
                    source_root=source_root,
                    staged_dir=staged,
                    mapping=mapping,
                    version=version,
                    branch_name=args.skill_branch_name,
                    dry_run=True,
                )
            if fmt == "dsh-plugin" and args.sync_dsh_branch:
                return sync_dist_branch(
                    source_root=source_root,
                    staged_dir=staged,
                    mapping=mapping,
                    version=version,
                    branch_name=args.dsh_branch_name,
                    commit_scope="dsh-plugin",
                    dry_run=True,
                )
            return 0

        out_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for _src_rel, dst_rel in sorted(mapping, key=lambda item: item[1]):
                zf.write(staged / dst_rel, arcname=f"lab-ops/{dst_rel}")

        digest = sha256_file(zip_path)
        print(f"  打包完成：{zip_path}")
        print(f"  包含文件：{len(mapping)} 个（不含 tests/、docs/、.agents/、.git/）")
        print(f"  SHA-256：{digest}")

        if fmt == "skill" and args.sync_skill_branch:
            return sync_skill_branch(
                source_root=source_root,
                staged_dir=staged,
                mapping=mapping,
                version=version,
                branch_name=args.skill_branch_name,
                dry_run=False,
            )
        if fmt == "dsh-plugin" and args.sync_dsh_branch:
            return sync_dist_branch(
                source_root=source_root,
                staged_dir=staged,
                mapping=mapping,
                version=version,
                branch_name=args.dsh_branch_name,
                commit_scope="dsh-plugin",
                dry_run=False,
            )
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
        choices=["all", "skill", "google-plugin", "codex-plugin", "workbuddy-plugin", "dsh-plugin"],
        default="all",
        help="打包目标：all=同时打出 skill 与四平台（google/codex/workbuddy/dsh）共五份最小包",
    )
    ap.add_argument("--out", default="dist", help="输出目录（默认 dist，已被 .gitignore 忽略）")
    ap.add_argument("--version", default=None, help="覆盖版本号（默认从 CITATION.cff 自动读取）")
    ap.add_argument("--against", nargs="*", default=[], help="本实验室外部数据文件，作为脱敏基线")
    ap.add_argument("--against-dir", nargs="*", default=[], help="本实验室外部数据目录，递归作为脱敏基线")
    ap.add_argument("--allow-contact", action="append", default=[], help="显式放行的公开联系信息")
    ap.add_argument("--strict-contact", action="store_true", help="不自动放行 CITATION.cff 中的邮箱")
    ap.add_argument("--dry-run", action="store_true", help="只做双重体检与预览清单，不写出 zip")
    ap.add_argument(
        "--sync-skill-branch",
        action="store_true",
        help="打包 skill 成功后，将已通过体检的扁平 skill-dist 同步到本地 Git 分支（默认 skill）",
    )
    ap.add_argument(
        "--skill-branch-name",
        default="skill",
        help="配合 --sync-skill-branch 使用的目标分支名（默认 skill）",
    )
    ap.add_argument(
        "--sync-dsh-branch",
        action="store_true",
        help="打包 dsh-plugin 成功后，将已通过体检的 DSH 插件包同步到本地 Git 分支（默认 dsh-plugin）",
    )
    ap.add_argument(
        "--dsh-branch-name",
        default="dsh-plugin",
        help="配合 --sync-dsh-branch 使用的目标分支名（默认 dsh-plugin）",
    )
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

    all_formats = ["skill", "google-plugin", "codex-plugin", "workbuddy-plugin", "dsh-plugin"]
    formats = all_formats if args.format == "all" else [args.format]
    if args.sync_skill_branch and "skill" not in formats:
        print("阻塞：--sync-skill-branch 需要包含 skill 目标（请使用 --format skill 或 --format all）")
        return 1
    if args.sync_dsh_branch and "dsh-plugin" not in formats:
        print("阻塞：--sync-dsh-branch 需要包含 dsh-plugin 目标（请使用 --format dsh-plugin 或 --format all）")
        return 1

    for fmt in formats:
        rc = build_target(source_root, fmt, version, out_dir, args)
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
