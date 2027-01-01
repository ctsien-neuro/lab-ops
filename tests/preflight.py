#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分发前全身体检：白名单、防泄露、插件清单、许可、变体隔离、引用、编码、平台耦合、版本一致性。

    python tests/preflight.py --variant public
    python tests/preflight.py --variant public --target repo --against-dir D:\\lab
    python tests/preflight.py --variant public --target plugin-dist --root <staged>
    python tests/preflight.py --variant public --target skill-dist --root <staged>

核心原则：
- 始终执行通用隐私/路径/凭据扫描（不依赖是否传 --against）；传 --against / --against-dir 时叠加外部基线反查。
- 严格白名单校验（三种目标）：
  - --target repo       ：Plugin-First 公开源码仓（skills/lab-ops/ + Google 插件清单 + tests/ + docs/ + git 元文件）；
                          若本地目录（.agents/、dist/）或本机私有配置被 git 跟踪则直接阻塞。
  - --target plugin-dist：Google Antigravity 最小插件分发包（plugin.json + assets/logo.svg + rules/AGENTS.md +
                          skills/lab-ops/ + 基础文档与许可），严禁 tests/、docs/、.agents/、.git/。
  - --target skill-dist ：DSH / 通用 Agent Skills 最小技能分发包（扁平根：SKILL.md + references/ + scripts/ +
                          assets/ + 基础文档与许可），严禁 plugin.json、rules/、tests/、docs/、.agents/、.git/。

退出码 0 = 可以发，1 = 有阻塞项。
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import desensitize  # noqa: E402

DEFAULT_ROOT = TESTS_DIR.parent
SKILL_SUBDIR = "skills/lab-ops"

PUBLIC_ONLY_ABSENT = {
    "NOTICE.md",
    "BETA-TERMS.md",
    "DISTRIBUTION-BETA.md",
    "LICENSE-public.txt",
    "scripts/make_dist.py",
    f"{SKILL_SUBDIR}/scripts/make_dist.py",
}
BETA_ONLY_PRESENT = {
    "NOTICE.md",
    "BETA-TERMS.md",
    "DISTRIBUTION-BETA.md",
    "LICENSE-public.txt",
    f"{SKILL_SUBDIR}/scripts/make_dist.py",
}

# 技能本体核心文件（在仓库/插件包中位于 skills/lab-ops/ 下；在独立 skill 包中位于根目录）
SKILL_CORE_FILES = [
    "SKILL.md",
    "references/conventions.md",
    "references/equipment.md",
    "references/ideas.md",
    "references/people.md",
    "references/projects.md",
    "references/schedules.md",
    "references/group-protocol.md",
    "references/group-protocol-conventions.md",
    "references/group-protocol-authoring.md",
    "references/en/conventions.md",
    "references/en/equipment.md",
    "references/en/ideas.md",
    "references/en/people.md",
    "references/en/projects.md",
    "references/en/schedules.md",
    "references/en/group-protocol.md",
    "references/en/group-protocol-conventions.md",
    "references/en/group-protocol-authoring.md",
    "scripts/lab_common.py",
    "scripts/lab_check.py",
    "scripts/lab_init.py",
    "scripts/roster.py",
    "scripts/lab_equip.py",
    "scripts/lab_archive.py",
    "scripts/lab_guard.py",
    "scripts/lab_protocol.py",
    "assets/equipment-defaults.json",
    "assets/templates/TEAM.md",
    "assets/templates/ALUMNI.md",
    "assets/templates/IDEAS.md",
    "assets/templates/EQUIPMENT.md",
    "assets/templates/EQUIPMENT-example.md",
    "assets/templates/PROJECT_INDEX.md",
    "assets/templates/projects/_template/00-立项书.md",
    "assets/templates/projects/_template/01-档案.md",
    "assets/templates/projects/_template/02-协议-模板.md",
    "assets/templates/group-protocol.md",
    "assets/templates/group-protocol-series.md",
    "assets/templates/en/TEAM.md",
    "assets/templates/en/ALUMNI.md",
    "assets/templates/en/IDEAS.md",
    "assets/templates/en/EQUIPMENT.md",
    "assets/templates/en/EQUIPMENT-example.md",
    "assets/templates/en/PROJECT_INDEX.md",
    "assets/templates/en/projects/_template/00-proposal.md",
    "assets/templates/en/projects/_template/01-record.md",
    "assets/templates/en/projects/_template/02-protocol-template.md",
    "assets/templates/en/group-protocol.md",
    "assets/templates/en/group-protocol-series.md",
]

# 插件包与独立 Skill 包共用的顶层文档与开源许可
SHARED_DOCS = [
    "README.md",
    "README.zh-CN.md",
    "QUICKSTART.md",
    "QUICKSTART.zh-CN.md",
    "INSTALL.md",
    "INSTALL.zh-CN.md",
    "CHANGELOG.md",
    "CHANGELOG.zh-CN.md",
    "LICENSE",
    "CITATION.cff",
]

# 插件包与独立 Skill 包共用的引擎与资源文件
SHARED_DASHBOARD_FILES = [
    "assets/logo.svg",
    "mcp/lab_ops_mcp.py",
    "mcp/dashboard.html",
]

# Google Antigravity 插件专属元文件与只读离线看板（不进独立 skill-dist 包）
PLUGIN_META_FILES = [
    "plugin.json",
    "mcp_config.json",
    "rules/AGENTS.md",
    *SHARED_DASHBOARD_FILES,
]

# 跨平台薄适配层（在公开仓库中位于 platforms/<platform>/ 下；打包时铺平到对应插件根目录）
CODEX_ADAPTER_FILES = [
    ".codex-plugin/plugin.json",
    ".mcp.json",
    ".codexignore",
]
WORKBUDDY_ADAPTER_FILES = [
    ".codebuddy-plugin/plugin.json",
    ".mcp.json",
]
DSH_ADAPTER_FILES = [
    "package.json",
    "cordis.patch.yml",
    "lib/index.js",
    "lib/client.js",
]
REPO_REQUIRED_PLATFORM_FILES = [
    *(f"platforms/codex/{rel}" for rel in CODEX_ADAPTER_FILES),
    *(f"platforms/workbuddy/{rel}" for rel in WORKBUDDY_ADAPTER_FILES),
    *(f"platforms/dsh/{rel}" for rel in DSH_ADAPTER_FILES),
]

# 最小运行集白名单（Google 插件分发包）
PLUGIN_DIST_FILES = [
    *PLUGIN_META_FILES,
    *SHARED_DOCS,
    *(f"{SKILL_SUBDIR}/{rel}" for rel in SKILL_CORE_FILES),
]

# 最小运行集白名单（OpenAI Codex 插件分发包）
CODEX_PLUGIN_DIST_FILES = [
    *CODEX_ADAPTER_FILES,
    *SHARED_DASHBOARD_FILES,
    *SHARED_DOCS,
    *(f"{SKILL_SUBDIR}/{rel}" for rel in SKILL_CORE_FILES),
]

# 最小运行集白名单（腾讯 WorkBuddy / CodeBuddy 插件分发包）
WORKBUDDY_PLUGIN_DIST_FILES = [
    *WORKBUDDY_ADAPTER_FILES,
    *SHARED_DASHBOARD_FILES,
    *SHARED_DOCS,
    *(f"{SKILL_SUBDIR}/{rel}" for rel in SKILL_CORE_FILES),
]

# 最小运行集白名单（DeepSeek Harness Cordis 插件分发包）
DSH_PLUGIN_DIST_FILES = [
    *DSH_ADAPTER_FILES,
    *SHARED_DASHBOARD_FILES,
    *SHARED_DOCS,
    *(f"{SKILL_SUBDIR}/{rel}" for rel in SKILL_CORE_FILES),
]

# 最小运行集白名单（DSH / 通用独立 Skill 分发包，扁平结构）
SKILL_DIST_FILES = [
    *SKILL_CORE_FILES,
    *SHARED_DOCS,
]

# 仅在 GitHub 公开仓库中必需的测试与打包工具（绝不进分发包）
REPO_REQUIRED_TESTS = [
    "tests/smoke.py",
    "tests/preflight.py",
    "tests/desensitize.py",
    "tests/same_source.py",
    "tests/pack_dist.py",
]

# 仅在公开源码仓中允许、绝不进最小分发包的附加文件
REPO_ONLY_ALLOWED = {
    ".gitignore",
    ".gitattributes",
    "SECURITY.md",
    "platforms/codex/SECURITY.md",
    "platforms/codex/assets/logo.svg",
    *REPO_REQUIRED_TESTS,
    *REPO_REQUIRED_PLATFORM_FILES,
    "docs/social-preview-1280x640.png",
    "docs/brand/lab-ops-logo-horizontal-dark.svg",
    "docs/brand/lab-ops-logo-horizontal-light.svg",
    "docs/brand/lab-ops-mark-512.png",
    "docs/showcase/codex/en/01-health-check.png",
    "docs/showcase/codex/en/02-people-and-graduation.png",
    "docs/showcase/codex/en/03-project-board.png",
    "docs/showcase/codex/en/04-idea-inbox.png",
    "docs/showcase/codex/en/05-equipment-due.png",
    "docs/showcase/codex/en/06-group-protocol.png",
    "docs/showcase/codex/zh/01-health-check.png",
    "docs/showcase/codex/zh/02-people-and-graduation.png",
    "docs/showcase/codex/zh/03-project-board.png",
    "docs/showcase/codex/zh/04-idea-inbox.png",
    "docs/showcase/codex/zh/05-equipment-due.png",
    "docs/showcase/codex/zh/06-group-protocol.png",
    "docs/showcase/dashboard/zh/01-overview.png",
    "docs/showcase/dashboard/zh/02-protocol-series.png",
    "docs/showcase/dashboard/en/01-overview.png",
    "docs/showcase/dashboard/en/02-protocol-series.png",
}

# 仅在 repo 模式下允许以“未被 git 跟踪”状态存在的本机开发目录；dist 模式下严禁出现
LOCAL_UNTRACKED_DIRS = {".agents", ".agent", "dist"}

# 公开联系邮箱仅允许出现在这些声明文件中
PUBLIC_CONTACT_FILES = {"CITATION.cff", "README.md", "README.zh-CN.md"}

# 禁止混入仓库或分发包的常见私有文档/归档/密钥后缀
FORBIDDEN_SUFFIXES = {
    ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".pdf",
    ".zip", ".tar", ".gz", ".7z", ".rar",
    ".sqlite", ".db", ".pem", ".key", ".p12", ".pfx",
}

# Google Antigravity plugin.json 官方允许的顶层字段集合
PLUGIN_JSON_ALLOWED_KEYS = {
    "name",
    "displayName",
    "version",
    "description",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
}

LOGO_ALLOWED_SUFFIXES = {".png", ".svg", ".jpg", ".jpeg", ".webp"}
PLATFORM_BANNED = ["import dsh", "cordis", "schedule_create", "winreg", "msvcrt", "os.startfile"]


def rel_files(root: Path, skip_top_dirs: set[str] | None = None) -> list[Path]:
    ignored = {".git", "__pycache__"} | (skip_top_dirs or set())
    result: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part in ignored for part in rel.parts):
            continue
        result.append(p)
    return result


def citation_emails(root: Path) -> set[str]:
    cff = root / "CITATION.cff"
    if not cff.exists():
        return set()
    text = cff.read_text(encoding="utf-8")
    return set(re.findall(r"^\s*email:\s*([\w.+-]+@[\w-]+\.[\w.]+)\s*$", text, re.M))


def citation_version(root: Path) -> str | None:
    cff = root / "CITATION.cff"
    if not cff.exists():
        return None
    m = re.search(r"^version:\s*([^\s#]+)", cff.read_text(encoding="utf-8"), re.M)
    return m.group(1).strip().strip("\"'") if m else None


def git_tracked_files(root: Path) -> set[str] | None:
    if not (root / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=str(root),
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    raw = proc.stdout.decode("utf-8", errors="replace")
    return {item for item in raw.split("\x00") if item}


def _check_version_match(label: str, ver: object, cver: str | None, fail) -> None:
    if ver and cver:
        if not isinstance(ver, str):
            fail(f"{label} 的 version 必须是字符串")
        elif ver != cver and not ver.startswith(cver + "."):
            fail(f"{label} 版本（{ver}）与 CITATION.cff（{cver}）不一致")


def _check_dot_mcp_json(mcp_path: Path, label: str, asset_root: Path, root_token: str | None, fail) -> None:
    if not mcp_path.exists():
        return
    try:
        mcp_cfg = json.loads(mcp_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"{label} 解析失败：{exc}")
        return
    servers = mcp_cfg.get("mcpServers") if isinstance(mcp_cfg, dict) else None
    if not isinstance(servers, dict) or not servers:
        fail(f"{label} 缺少有效的 mcpServers 定义")
        return
    for srv_name, srv in servers.items():
        if not isinstance(srv, dict):
            fail(f"{label} 的 {srv_name} 定义不是对象")
            continue
        if "url" in srv or "serverUrl" in srv:
            fail(f"{label} 的 {srv_name} 不允许配置远程联网 URL（必须纯本地运行）")
        for arg in srv.get("args") or []:
            if not isinstance(arg, str):
                continue
            if root_token and f"{root_token}/" in arg:
                rel_target = arg.split(f"{root_token}/", 1)[1]
                if not (asset_root / rel_target).exists():
                    fail(f"{label} 引用了不存在的插件内文件：{rel_target}")
            elif arg.endswith(".py") and not arg.startswith("${"):
                if not (asset_root / arg).exists():
                    fail(f"{label} 引用了不存在的插件内文件：{arg}")


def _check_codex_manifest(base: Path, asset_root: Path, cver: str | None, fail) -> None:
    mpath = base / ".codex-plugin" / "plugin.json"
    if not mpath.exists():
        return
    try:
        data = json.loads(mpath.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"Codex plugin.json 解析失败：{exc}")
        return
    if not isinstance(data, dict):
        fail("Codex plugin.json 顶层必须是 JSON 对象")
        return
    _check_version_match("Codex plugin.json", data.get("version"), cver, fail)
    if data.get("mcpServers") != "./.mcp.json":
        fail(f"Codex plugin.json 的 mcpServers 应为 './.mcp.json'：{data.get('mcpServers')!r}")
    _check_dot_mcp_json(base / ".mcp.json", "Codex .mcp.json", asset_root, None, fail)


def _check_workbuddy_manifest(base: Path, asset_root: Path, cver: str | None, fail) -> None:
    mpath = base / ".codebuddy-plugin" / "plugin.json"
    if not mpath.exists():
        return
    try:
        data = json.loads(mpath.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"WorkBuddy plugin.json 解析失败：{exc}")
        return
    if not isinstance(data, dict):
        fail("WorkBuddy plugin.json 顶层必须是 JSON 对象")
        return
    _check_version_match("WorkBuddy plugin.json", data.get("version"), cver, fail)
    if data.get("mcpServers") != "./.mcp.json":
        fail(f"WorkBuddy plugin.json 的 mcpServers 应为 './.mcp.json'：{data.get('mcpServers')!r}")
    _check_dot_mcp_json(base / ".mcp.json", "WorkBuddy .mcp.json", asset_root, "${CODEBUDDY_PLUGIN_ROOT}", fail)


def _check_dsh_manifest(base: Path, cver: str | None, fail) -> None:
    pkg_path = base / "package.json"
    if not pkg_path.exists():
        return
    try:
        data = json.loads(pkg_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"DSH package.json 解析失败：{exc}")
        return
    if not isinstance(data, dict):
        fail("DSH package.json 顶层必须是 JSON 对象")
        return
    _check_version_match("DSH package.json", data.get("version"), cver, fail)
    if data.get("dependencies"):
        fail(f"DSH package.json 不应包含运行时 dependencies（须零依赖）：{list(data['dependencies'].keys())}")
    dsh_meta = data.get("dsh")
    patch_rel = ((dsh_meta or {}).get("bundle") or {}).get("patch") if isinstance(dsh_meta, dict) else None
    if not isinstance(patch_rel, str) or not (base / patch_rel.lstrip("./")).exists():
        fail(f"DSH package.json 的 dsh.bundle.patch 指向不存在的文件：{patch_rel!r}")
    for rel in ("lib/index.js", "lib/client.js"):
        if not (base / rel).exists():
            fail(f"DSH 插件缺少入口文件：{rel}")


def _check_offline_dashboard(root: Path, fail) -> None:
    dash_html = root / "mcp" / "dashboard.html"
    if dash_html.exists():
        html_text = dash_html.read_text(encoding="utf-8")
        ext_urls = re.findall(r"https?://[^\s\"'<>]+", html_text)
        if ext_urls:
            fail(f"mcp/dashboard.html 必须 100% 离线自包含，禁止包含外链 URL：{ext_urls[:3]}")


def _check_plugin_manifest(root: Path, fail) -> None:
    manifest_path = root / "plugin.json"
    if not manifest_path.exists():
        return
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"plugin.json 解析失败：{exc}")
        return
    if not isinstance(data, dict):
        fail("plugin.json 顶层必须是 JSON 对象")
        return

    unknown = sorted(set(data.keys()) - PLUGIN_JSON_ALLOWED_KEYS)
    if unknown:
        fail(f"plugin.json 含未支持的顶层字段（加载器会静默丢弃）：{unknown}")

    name = data.get("name", "")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        fail(f"plugin.json 的 name 必须为小写 kebab-case：{name!r}")

    desc = data.get("description", "")
    if not isinstance(desc, str) or not desc.strip():
        fail("plugin.json 缺少非空 description")

    logo = data.get("logo")
    if logo is not None:
        if not isinstance(logo, str) or logo.startswith(("http://", "https://", "/")) or "\\" in logo:
            fail(f"plugin.json 的 logo 必须为相对 POSIX 路径：{logo!r}")
        else:
            logo_path = root / logo
            if not logo_path.exists():
                fail(f"plugin.json 的 logo 指向不存在的文件：{logo}")
            elif logo_path.suffix.lower() not in LOGO_ALLOWED_SUFFIXES:
                fail(f"plugin.json 的 logo 后缀不受支持：{logo}")

    prompts = data.get("suggestedPrompts")
    if prompts is not None:
        if not isinstance(prompts, list) or len(prompts) > 3 or any(not isinstance(p, str) or not p.strip() for p in prompts):
            fail("plugin.json 的 suggestedPrompts 必须是 1-3 条非空字符串列表")

    _check_version_match("plugin.json", data.get("version"), citation_version(root), fail)

    rules_file = root / "rules" / "AGENTS.md"
    if rules_file.exists():
        text = rules_file.read_text(encoding="utf-8")
        if text.lstrip().startswith("---"):
            fail("rules/AGENTS.md 不应包含 YAML frontmatter（应为纯 Markdown）")

    _check_dot_mcp_json(root / "mcp_config.json", "mcp_config.json", root, "${PLUGIN_ROOT}", fail)
    _check_offline_dashboard(root, fail)


def run_preflight(
    root: Path,
    variant: str,
    target: str = "repo",
    against: list[str] | None = None,
    against_dirs: list[str] | None = None,
    allow_stamped: bool = False,
    allow_contact: list[str] | None = None,
    strict_contact: bool = False,
) -> tuple[int, list[str], list[str]]:
    problems: list[str] = []
    notes: list[str] = []

    def fail(msg: str) -> None:
        problems.append(msg)

    is_skill_dist = target == "skill-dist"
    is_plugin_layout = target in {
        "repo",
        "plugin-dist",
        "codex-plugin-dist",
        "workbuddy-plugin-dist",
        "dsh-plugin-dist",
    }
    skill_root = root if is_skill_dist else (root / SKILL_SUBDIR)

    if target == "repo":
        required = list(PLUGIN_DIST_FILES) + list(REPO_REQUIRED_TESTS) + list(REPO_REQUIRED_PLATFORM_FILES)
        allowed = set(PLUGIN_DIST_FILES) | set(REPO_ONLY_ALLOWED)
    elif target == "plugin-dist":
        required = list(PLUGIN_DIST_FILES)
        allowed = set(PLUGIN_DIST_FILES)
    elif target == "codex-plugin-dist":
        required = list(CODEX_PLUGIN_DIST_FILES)
        allowed = set(CODEX_PLUGIN_DIST_FILES)
    elif target == "workbuddy-plugin-dist":
        required = list(WORKBUDDY_PLUGIN_DIST_FILES)
        allowed = set(WORKBUDDY_PLUGIN_DIST_FILES)
    elif target == "dsh-plugin-dist":
        required = list(DSH_PLUGIN_DIST_FILES)
        allowed = set(DSH_PLUGIN_DIST_FILES)
    else:  # skill-dist
        required = list(SKILL_DIST_FILES)
        allowed = set(SKILL_DIST_FILES)

    for item in required:
        if not (root / item).exists():
            fail(f"缺文件：{item}")

    if variant == "beta":
        beta_set = (
            {p.replace(f"{SKILL_SUBDIR}/", "") for p in BETA_ONLY_PRESENT}
            if is_skill_dist
            else BETA_ONLY_PRESENT
        )
        allowed |= beta_set
        for item in sorted(beta_set):
            if not (root / item).exists():
                fail(f"测试包缺测试期文件：{item}")
    else:
        for item in sorted(PUBLIC_ONLY_ABSENT):
            if (root / item).exists():
                fail(f"公开版不该含：{item}")

    if target != "repo" and (root / ".git").exists():
        fail("分发包内含 .git 目录")

    # 插件部分不考虑 Claude：严禁混入 .claude-plugin
    if (root / ".claude-plugin").exists():
        fail("不该包含 .claude-plugin 目录（插件侧仅面向 Google / DSH）")

    # repo 模式下检查是否有本地规则、本机配置或构建产物被误 git add
    tracked = git_tracked_files(root) if target == "repo" else None
    if tracked is not None:
        for rel in sorted(tracked):
            parts = Path(rel).parts
            name = Path(rel).name
            if parts and parts[0] in LOCAL_UNTRACKED_DIRS:
                fail(f"本地专用目录被 git 跟踪（严禁提交）：{rel}")
            if name == "lab.config.json" or name == ".env" or name.startswith(".env.") or ".local." in name:
                fail(f"本机私有配置被 git 跟踪（严禁提交）：{rel}")
            if ".bak-" in name or ".lab-ops-smoke" in parts:
                fail(f"备份或测试临时文件被 git 跟踪：{rel}")

    skip_top = LOCAL_UNTRACKED_DIRS if target == "repo" else set()
    files = rel_files(root, skip_top_dirs=skip_top)

    # 严格白名单校验
    for path in files:
        rel = path.relative_to(root).as_posix()
        name = path.name
        if name == "lab.config.json":
            fail(f"本机配置被打进目录：{rel}")
        if name == ".env" or name.startswith(".env.") or ".local." in name:
            fail(f"私有环境或本地配置文件混入：{rel}")
        if path.suffix == ".pyc" or "__pycache__" in path.parts:
            fail(f"编译缓存混入：{rel}")
        if ".bak-" in name:
            fail(f"备份文件混入：{rel}")
        if name in {".DS_Store", "Thumbs.db", "desktop.ini"}:
            fail(f"系统垃圾混入：{rel}")
        if path.suffix.lower() in FORBIDDEN_SUFFIXES:
            fail(f"禁止的文档/压缩包/密钥后缀文件混入：{rel}")
        if rel not in allowed:
            scope = {
                "repo": "仓库",
                "plugin-dist": "Google 插件分发包",
                "codex-plugin-dist": "Codex 插件分发包",
                "workbuddy-plugin-dist": "WorkBuddy 插件分发包",
                "dsh-plugin-dist": "DSH 插件分发包",
                "skill-dist": "Skill 分发包",
            }[target]
            fail(f"{scope}白名单外未登记文件：{rel}")

    # 插件清单校验（按目标类型）
    cver = citation_version(root)
    if target in {"repo", "plugin-dist"}:
        _check_plugin_manifest(root, fail)
    if target == "repo":
        _check_codex_manifest(root / "platforms" / "codex", root, cver, fail)
        _check_workbuddy_manifest(root / "platforms" / "workbuddy", root, cver, fail)
        _check_dsh_manifest(root / "platforms" / "dsh", cver, fail)
    elif target == "codex-plugin-dist":
        _check_codex_manifest(root, root, cver, fail)
        _check_offline_dashboard(root, fail)
    elif target == "workbuddy-plugin-dist":
        _check_workbuddy_manifest(root, root, cver, fail)
        _check_offline_dashboard(root, fail)
    elif target == "dsh-plugin-dist":
        _check_dsh_manifest(root, cver, fail)
        _check_offline_dashboard(root, fail)

    # 许可检查
    lic = root / "LICENSE"
    if lic.exists():
        head = lic.read_text(encoding="utf-8")[:400]
        if variant == "public":
            if "MIT License" not in head:
                fail("公开版 LICENSE 不是 MIT")
            if "内部评估" in head:
                fail("公开版 LICENSE 仍写着测试期条款")
        else:
            if "内部评估许可" not in head:
                fail("测试包 LICENSE 不是内部评估许可")
            pub = root / "LICENSE-public.txt"
            if pub.exists() and "MIT License" not in pub.read_text(encoding="utf-8"):
                fail("LICENSE-public.txt 不是 MIT")
            notice = root / "NOTICE.md"
            if not allow_stamped and notice.exists() and "{{TO}}" not in notice.read_text(encoding="utf-8"):
                fail("测试主包的 NOTICE 已盖章（{{TO}} 被替换），不能作为母版继续分发")

    # 占位符检查
    allow_ph = {"NOTICE.md", "LICENSE"} if variant == "beta" else set()
    for path in list(root.glob("*.md")) + ([skill_root / "SKILL.md"] if (skill_root / "SKILL.md").exists() else []):
        if path.name in allow_ph:
            continue
        text = path.read_text(encoding="utf-8")
        hits = re.findall(r"\{\{[A-Z_]+\}\}", text)
        if hits:
            fail(f"{path.relative_to(root).as_posix()} 里有未替换占位符：{sorted(set(hits))}")

    # 交叉引用检查
    ref_pattern = re.compile(
        r"(references/[\w\u4e00-\u9fa5.-]+|scripts/[\w\u4e00-\u9fa5-]+\.py"
        r"|tests/[\w\u4e00-\u9fa5-]+\.py|assets/[\w\u4e00-\u9fa5/._-]+)"
    )
    doc_paths = [
        root / name
        for name in (
            "README.md",
            "README.zh-CN.md",
            "QUICKSTART.md",
            "QUICKSTART.zh-CN.md",
            "INSTALL.md",
            "INSTALL.zh-CN.md",
        )
    ]
    doc_paths.append(skill_root / "SKILL.md")
    seen_docs: set[Path] = set()
    for path in doc_paths:
        if not path.exists() or path in seen_docs:
            continue
        seen_docs.add(path)
        for ref in set(ref_pattern.findall(path.read_text(encoding="utf-8"))):
            ref = ref.rstrip("。，)）")
            if target != "repo" and ref.startswith("tests/"):
                continue
            if is_skill_dist and ref == "assets/logo.svg":
                continue
            candidates = [root / ref, skill_root / ref]
            if not any(c.exists() for c in candidates):
                fail(f"{path.relative_to(root).as_posix()} 引用了不存在的文件：{ref}")

    # 编码与换行检查
    for path in files:
        if path.suffix.lower() not in {".md", ".py", ".json", ".txt", ".cff", ".svg", ".html", ".js", ".yml"}:
            continue
        raw = path.read_bytes()
        rel = path.relative_to(root).as_posix()
        if raw.startswith(b"\xef\xbb\xbf"):
            fail(f"含 BOM（别的平台可能解析失败）：{rel}")
        if b"\r\n" in raw:
            fail(f"含 CRLF 换行：{rel}")

    # 平台耦合与 I/O 编码检查（覆盖 skills/lab-ops/scripts 与 mcp/）
    scripts_dir = skill_root / "scripts"
    py_dirs = [scripts_dir] + ([root / "mcp"] if is_plugin_layout else [])
    for py_dir in py_dirs:
        if py_dir.exists():
            for path in py_dir.glob("*.py"):
                text = path.read_text(encoding="utf-8")
                for token in PLATFORM_BANNED:
                    if token in text:
                        fail(f"{path.name} 含平台耦合代码：{token}")
                if ".read_text()" in text:
                    fail(f"{path.name} 有未指定编码的 read_text()")

    # 版本与 README 一致性检查
    changelog = root / "CHANGELOG.md"
    if changelog.exists() and not re.search(r"^## v\d", changelog.read_text(encoding="utf-8"), re.M):
        fail("CHANGELOG.md 里没有版本标题（## v1.0 …）")

    readme_path = root / "README.md"
    if readme_path.exists():
        readme = readme_path.read_text(encoding="utf-8")
        if variant == "beta" and "内部评估许可" not in readme:
            fail("README 没提到测试期许可，和 LICENSE 会对不上")
        if variant == "public" and "MIT" not in readme:
            fail("README 没提到 MIT 许可")

        if target == "repo" and (root / "tests" / "smoke.py").exists():
            m = re.search(r"smoke\.py[（(](\d+)\s*(?:条|cases|tests)", readme)
            if m:
                actual = len(
                    re.findall(r"^\s+case\(", (root / "tests" / "smoke.py").read_text(encoding="utf-8"), re.M)
                )
                if int(m.group(1)) != actual:
                    fail(f"README 写 smoke {m.group(1)} 条，实际 {actual} 条")

        allowed_absent = {"make_dist"} if variant == "public" else set()
        for name in re.findall(r"scripts/\s+([a-z_ /]+)", readme):
            for part in name.replace("/", " ").split():
                if not part or part in allowed_absent:
                    continue
                candidates = [f"{part}.py", f"lab_{part}.py", f"make_{part}.py"]
                if not any((scripts_dir / c).exists() for c in candidates):
                    fail(f"README 的脚本清单提到不存在的脚本：{part}")

    # 始终执行的隐私与脱敏扫描（通用规则 + 可选外部基线）
    data_files = desensitize.collect_data_files(
        [Path(p) for p in (against or [])],
        [Path(p) for p in (against_dirs or [])],
    )
    tokens = desensitize.tokens_from_data(data_files) if data_files else {}

    global_allow = set(allow_contact or [])
    file_allow: dict[str, set[str]] = {}
    if not strict_contact:
        pub_emails = citation_emails(root)
        if pub_emails:
            for rel_doc in PUBLIC_CONTACT_FILES:
                file_allow[rel_doc] = set(pub_emails)
            notes.append(
                f"公开联系邮箱（来自 CITATION.cff，仅在 CITATION.cff / README*.md 放行）：{', '.join(sorted(pub_emails))}"
            )

    privacy_hits = desensitize.scan(
        root,
        tokens,
        allow=global_allow,
        file_allow=file_allow,
        skip_dirs=skip_top,
    )
    if data_files:
        notes.append(f"脱敏扫描：通用规则 + 外部基线（{len(tokens)} 词 / {len(data_files)} 文件）")
    else:
        notes.append("脱敏扫描：通用隐私/路径/凭据规则（未指定 --against 外部基线）")

    for path, lineno, token, origin, _line in privacy_hits:
        rel = path.relative_to(root).as_posix()
        fail(f"疑似私有信息泄露：{rel}:{lineno} 「{token}」（{origin}）")

    notes.append(f"文件数：{len(files)}")
    return (1 if problems else 0), problems, notes


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--variant", choices=["beta", "public"], required=True)
    ap.add_argument(
        "--target",
        choices=[
            "repo",
            "plugin-dist",
            "codex-plugin-dist",
            "workbuddy-plugin-dist",
            "dsh-plugin-dist",
            "skill-dist",
        ],
        default="repo",
        help="repo=公开源码仓，plugin-dist=Google 插件，codex/workbuddy/dsh-plugin-dist=三平台插件，skill-dist=独立 Skill",
    )
    ap.add_argument("--root", default=None, help="待检查目录，默认本仓库根目录")
    ap.add_argument("--against", nargs="*", default=[], help="本实验室外部数据文件，交给 desensitize.py")
    ap.add_argument("--against-dir", nargs="*", default=[], help="本实验室外部数据目录，递归交给 desensitize.py")
    ap.add_argument("--allow-stamped", action="store_true", help="校验已发出的副本时加这个；母版打包不要加")
    ap.add_argument("--allow-contact", action="append", default=[], help="显式放行的公开联系信息（可重复）")
    ap.add_argument("--strict-contact", action="store_true", help="不自动放行 CITATION.cff 中的邮箱，全部须显式 --allow-contact")
    args = ap.parse_args()

    root = Path(args.root).expanduser().resolve() if args.root else DEFAULT_ROOT
    print(f"# 分发前体检（{args.variant} / {args.target}）\n目录：{root}\n")

    rc, problems, notes = run_preflight(
        root=root,
        variant=args.variant,
        target=args.target,
        against=args.against,
        against_dirs=args.against_dir,
        allow_stamped=args.allow_stamped,
        allow_contact=args.allow_contact,
        strict_contact=args.strict_contact,
    )
    for note in notes:
        print(note)

    if problems:
        print(f"\n## 阻塞项 {len(problems)} 条\n")
        for p in problems:
            print(f"- {p}")
        return 1
    print("\n全部通过：白名单、脱敏、插件清单、许可、隔离、引用、编码、平台、版本都干净。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
