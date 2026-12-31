#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lab Ops 本地只读可视化看板 MCP Server（纯 Python 3.8+ 标准库，零第三方依赖，零联网）。

遵循原则：
1. 纯只读投影（Read-Only Lens）：绝不修改、创建或删除任何实验室数据文件；Markdown 永远是唯一事实源。
2. 单一算法源：直接复用 skills/lab-ops/scripts/ 的配置解析与五模块（人·事·思·器·规）体检逻辑。
3. 离线 MCP App + 多宿主优雅降级：
   - 在支持 SEP-1865 (ui://) 的宿主（如 Google Antigravity）中提供侧边栏（aux_pane）、全页（global）与内联交互看板；
   - 在不支持 ui:// 的宿主（如 DSH / Codex CLI）中返回完整的五模块结构化只读 Markdown 摘要。
"""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from typing import Any

MCP_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = MCP_DIR.parent
SCRIPTS_DIR = PLUGIN_ROOT / "skills" / "lab-ops" / "scripts"
DASHBOARD_HTML = MCP_DIR / "dashboard.html"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import lab_check  # noqa: E402
import lab_common as common  # noqa: E402
import lab_equip  # noqa: E402
import lab_protocol  # noqa: E402

SERVER_NAME = "lab-ops-dashboard"
SERVER_VERSION = "2.0.0"
APP_URI = "ui://lab-ops/dashboard.html"
APP_MIME = "text/html;profile=mcp-app"
SUPPORTED_MCP_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}


def _rel_or_str(path: Path, base: Path) -> str:
    try:
        return str(path.resolve().relative_to(base.resolve()))
    except ValueError:
        return str(path)


def _to_file_uri(path: Path) -> str:
    try:
        return path.resolve().as_uri()
    except ValueError:
        return ""


def _resolve_config_arg(config_arg: str | None) -> str | None:
    if not config_arg or not config_arg.strip():
        return None
    p = Path(config_arg.strip()).expanduser()
    if p.is_dir():
        candidate = p / "lab.config.json"
        return str(candidate)
    return str(p)


def _classify_problem(msg: str) -> tuple[str, str]:
    """返回 (模块标识, 建议发回对话区的只读安全指令)。"""
    if msg.startswith("组内标准「"):
        return (
            "protocols",
            f"请先用 lab-ops 检查并修复这条组内标准问题（写前先跑 lab_guard.py 并经我确认）：{msg}",
        )
    if msg.startswith(("课题「", "目录 ")):
        return (
            "projects",
            f"请按 lab-ops 规则核查这条课题记录问题，给出修复方案并等我确认后再写回：{msg}",
        )
    if "灵感" in msg:
        return (
            "ideas",
            "请按 lab-ops 列出当前积压超过 90 天的待判灵感，逐条问我升格、合并还是弃。",
        )
    if msg.startswith(("定期动作到期：", "设备「")) or "倒挂" in msg:
        return (
            "equipment",
            f"请按 lab-ops 核对设备台账中的到期或异常项，逐台向我确认后再更新：{msg}",
        )
    if msg.startswith(("文件缺失：", "目录缺失：")) or "小节：" in msg:
        return (
            "structure",
            f"请帮我检查实验室记录结构问题，说明原因并在我确认后修复：{msg}",
        )
    return (
        "people",
        f"请按 lab-ops 人员与毕业转档规则核实这一项（不猜去向，确认后再转档）：{msg}",
    )


def _collect_people(cfg: dict, people_res: dict) -> dict:
    base_years = int(cfg["academic"]["duration_years"])
    current_rows = []
    for r in people_res["rows"]:
        left = r["left"]
        stored = r["stored"]
        computed = r["label"]
        mismatch = bool(stored and stored not in common.PLACEHOLDER and computed != "—" and stored != computed)
        if left is not None and left < 0:
            badge = "overdue"
        elif mismatch:
            badge = "mismatch"
        elif left is not None and 0 <= left <= 6:
            badge = "due_soon"
        else:
            badge = "ok"
        current_rows.append(
            {
                "name": r["name"],
                "role": r["role"],
                "abbr": r["abbr"],
                "enroll": r["enroll"],
                "stored_grade": stored,
                "computed_grade": computed,
                "expected_grad": r["grad"],
                "years": r["years"],
                "custom_years": r["years"] not in ("—", base_years),
                "months_left": left,
                "badge": badge,
            }
        )

    alumni_rows = []
    for row in people_res["alumni"]:
        dest = common.pick(row, "毕业去向", "去向") or "—"
        alumni_rows.append(
            {
                "name": common.pick(row, "姓名"),
                "role": common.pick(row, "身份") or "—",
                "grad": common.pick(row, "毕业年月", "毕业") or "—",
                "destination": dest,
                "project": common.pick(row, "课题", "论文") or "—",
                "pending_dest": dest in common.PLACEHOLDER,
            }
        )

    return {
        "school_year": f"{people_res['school_year']}-{people_res['school_year'] + 1}",
        "grade_counts": people_res["counts"],
        "collisions": people_res["collisions"],
        "current": current_rows,
        "alumni": alumni_rows,
    }


def _collect_projects(cfg: dict, today: date, stale_days: int) -> tuple[list[str], dict]:
    problems, _ = lab_check.check_projects(cfg, today, stale_days)
    index_path = cfg["paths"]["projects_index"]
    projects_root = cfg["paths"]["projects_root"]
    vocab_ok = lab_check.vocab_statuses(cfg, "project_status")

    active_raw = common.table_rows(index_path, ("课题名", "状态"), ("课题一览", "课题"))
    active_rows = []
    for row in active_raw:
        owner = common.pick(row, "负责人", "学生")
        name = common.pick(row, "课题名")
        dir_hint = common.pick(row, "目录")
        status = common.pick(row, "状态")
        summary = common.pick(row, "一句话摘要", "摘要")
        updated = common.pick(row, "最后更新")
        pdir = lab_check.project_dir(projects_root, owner, name, dir_hint)
        archive_md = pdir / "01-档案.md"
        age = lab_check.age_days(updated, today)
        is_stale = age is not None and age > stale_days
        bad_status = bool(status and status not in vocab_ok)
        active_rows.append(
            {
                "owner": owner,
                "name": name,
                "dir": dir_hint or _rel_or_str(pdir, projects_root),
                "status": status or "—",
                "summary": summary or "—",
                "updated": updated or "—",
                "age_days": age,
                "dir_exists": pdir.exists(),
                "archive_exists": archive_md.exists(),
                "stale": is_stale,
                "bad_status": bad_status,
                "file_uri": _to_file_uri(archive_md if archive_md.exists() else index_path),
            }
        )

    closed_raw = common.table_rows(index_path, ("课题名",), ("已结题",))
    closed_rows = []
    for row in closed_raw:
        closed_rows.append(
            {
                "owner": common.pick(row, "负责人", "学生") or "—",
                "name": common.pick(row, "课题名"),
                "closed_date": common.pick(row, "结题时间", "结题") or "—",
                "output": common.pick(row, "产出") or "—",
                "dir": common.pick(row, "目录") or "—",
            }
        )

    return problems, {"active": active_rows, "closed": closed_rows}


def _collect_ideas(cfg: dict, today: date) -> tuple[list[str], dict]:
    problems, summary = lab_check.check_ideas(cfg, today)
    rows_raw = common.table_rows(cfg["paths"]["ideas"], ("想法",), ("想法",))
    pending_word = cfg["vocab"]["idea"]["pending"]
    rows = []
    for row in rows_raw:
        day = common.pick(row, "日期")
        status = common.pick(row, "状态")
        age = lab_check.age_days(day, today)
        is_stale = bool(status == pending_word and age is not None and age > 90)
        rows.append(
            {
                "date": day or "—",
                "author": common.pick(row, "提出人") or "—",
                "idea": common.pick(row, "想法"),
                "source": common.pick(row, "触发来源", "来源") or "—",
                "status": status or "—",
                "age_days": age,
                "stale": is_stale,
            }
        )
    return problems, {"summary": summary, "rows": rows}


def _collect_equipment(cfg: dict, as_of: tuple[int, int], today: date) -> tuple[list[str], list[str], dict]:
    equip_problems, summary = lab_check.check_equipment(cfg, today)
    sanity_problems, equip_tips = lab_equip.audit(cfg, as_of)
    rows_raw = common.table_rows(cfg["paths"]["equipment"], ("名称",), ("台账",))
    retired_word = cfg["vocab"]["equipment"]["retired"]
    repair_word = cfg["vocab"]["equipment"]["repair"]

    rows = []
    for row in rows_raw:
        status = common.pick(row, "状态")
        next_actions = []
        any_due = False
        for col, val in row.items():
            if not col.startswith("下次"):
                continue
            target = common.parse_month(val)
            is_due = bool(
                status != retired_word
                and target is not None
                and (target[0], target[1]) <= (as_of[0], as_of[1])
            )
            if is_due:
                any_due = True
            if val and val not in common.PLACEHOLDER:
                next_actions.append({"column": col, "value": val, "due": is_due})
        rows.append(
            {
                "id": common.pick(row, "编号") or "—",
                "name": common.pick(row, "名称"),
                "category": common.pick(row, "类别") or "—",
                "model": common.pick(row, "型号") or "—",
                "location": common.pick(row, "位置") or "—",
                "owner": common.pick(row, "负责人") or "—",
                "status": status or "—",
                "purchased": common.pick(row, "购入") or "—",
                "warranty": common.pick(row, "保修") or "—",
                "notes": common.pick(row, "备注") or "—",
                "next_actions": next_actions,
                "has_due": any_due,
                "in_repair": status == repair_word,
                "retired": status == retired_word,
            }
        )
    return equip_problems + sanity_problems, equip_tips, {"summary": summary, "rows": rows}


def _protocol_warning_prompt(rel: str, warn: str) -> str:
    if "变更记录不是四列表格" in warn:
        return (
            f'请按 lab-ops 先跑 lab_guard.py，再用 lab_protocol.py migrate "{rel}" '
            "预览将旧式变更记录转为四列表格，经我确认后再加 --apply 执行。"
        )
    if "待补" in warn:
        return f"请读取组内标准「{rel}」中仍含「待补」的内容，向我逐项确认后再补全并跑 lab_protocol.py check。"
    return f"请检查组内标准「{rel}」的这项提示，经我确认后再完善：{warn}"


def _describe_protocol_warning(text: str, rel: str, warn: str) -> dict[str, Any]:
    """为单条组内标准提示生成明确的文件内指向、操作指引与快捷动作标签。"""
    lines = text.splitlines()
    is_legacy = "变更记录不是四列表格" in warn

    if is_legacy:
        hi = lab_protocol._changelog_heading(lines)
        line_hint = f"第 {hi + 1} 行，" if hi is not None else ""
        location = f"{rel} 末尾「## 变更记录」（{line_hint}当前为旧式列表）"
        how_to = "点击下方按钮让助手先预览再转为标准四列表格（lab_protocol.py migrate），或打开源文件手动改为 | 版本 | 日期 | 改了什么 | 为什么 | 表格。"
        action_label = "升级为四列表格"
    elif "待补" in warn:
        hits: list[str] = []
        current_sec = "文件头部"
        for idx, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("## "):
                current_sec = stripped.lstrip("#").strip()
            if "待补：" in line or "（待补）" in line:
                hits.append(f"第 {idx} 行（{current_sec}）")
        if hits:
            preview = "、".join(hits[:4]) + (" 等" if len(hits) > 4 else "")
            location = f"共 {len(hits)} 处「待补」：{preview}"
        else:
            location = f"{rel} 正文中的「待补」占位内容"
        how_to = "点击「打开源文件」直接替换这些占位内容，或点下方按钮让助手逐项与你确认后补全（若有意的待确认可保留）。"
        action_label = "补全待补项"
    elif "维护位置" in warn:
        location = f"{rel} 顶部元数据表「维护位置」一行"
        how_to = "打开源文件用反引号包住路径（如 `protocols/.../`），或让助手代为修正。"
        action_label = "修正维护位置"
    elif "没找到「" in warn:
        location = f"{rel} 正文一级小节（##）"
        how_to = "如需要可按固定模板补全该建议小节；若本篇有意精简也可直接忽略（不影响体检通过）。"
        action_label = "补全建议小节"
    else:
        location = rel
        how_to = "点击「打开源文件」查看，或交由助手核对后完善。"
        action_label = "处理提示"

    return {
        "text": warn,
        "location": location,
        "how_to": how_to,
        "prompt": _protocol_warning_prompt(rel, warn),
        "action_label": action_label,
        "is_legacy_changelog": is_legacy,
    }


def _build_protocol_row(
    entry: dict,
    gs_dir: Path,
    series_name: str,
    problems: list[dict[str, str]],
    tips: list[dict[str, Any]],
) -> dict:
    p: Path = entry["path"]
    rel = lab_protocol._display(p, gs_dir)
    file_uri = _to_file_uri(p)
    text = p.read_text(encoding="utf-8")
    errors, warnings, fields = lab_protocol.check_one(p, gs_dir)
    title = p.stem
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break
    for err in errors:
        msg = f"组内标准「{rel}」：{err}"
        _, prompt = _classify_problem(msg)
        problems.append(
            {
                "module": "protocols",
                "text": msg,
                "prompt": prompt,
                "file_uri": file_uri,
            }
        )
    warn_items = []
    for warn in warnings:
        info = _describe_protocol_warning(text, rel, warn)
        tips.append(
            {
                "module": "protocols",
                "text": f"组内标准「{rel}」：{warn}",
                "location": info["location"],
                "how_to": info["how_to"],
                "action_label": info["action_label"],
                "prompt": info["prompt"],
                "file_uri": file_uri,
            }
        )
        warn_items.append(info)
    return {
        "series": series_name,
        "order_index": entry["order_index"],
        "order_label": entry["order_label"],
        "stage": entry["stage"],
        "path": rel,
        "name": p.stem,
        "title": title,
        "version": fields.get("版本", "—"),
        "date": fields.get("日期", "—"),
        "status": fields.get("文件状态", "—"),
        "scope": fields.get("适用范围", "—"),
        "one_line": fields.get("一句话标准", "—").replace("**", ""),
        "errors": errors,
        "warnings": warnings,
        "warning_items": warn_items,
        "file_uri": file_uri,
    }


def _collect_protocols(cfg: dict) -> tuple[list[dict[str, str]], list[dict[str, str]], dict]:
    gs_dir: Path = cfg["paths"]["group_standards"]
    problems: list[dict[str, str]] = []
    tips: list[dict[str, str]] = []
    series_out: list[dict] = []
    standalone_out: list[dict] = []
    all_rows: list[dict] = []

    if gs_dir.exists():
        discovered = lab_protocol.discover_series(gs_dir)
        for s in discovered["series"]:
            s_name = s["name"]
            doc = s["doc"]
            doc_uri = _to_file_uri(doc["path"]) if doc else ""
            doc_name = doc["path"].name if doc else ""
            doc_rel = doc["rel"] if doc else ""

            s_rows = [
                _build_protocol_row(entry, gs_dir, s_name, problems, tips)
                for entry in s["protocols"]
            ]
            all_rows.extend(s_rows)

            for err in s["errors"]:
                problems.append(
                    {
                        "module": "protocols",
                        "text": err,
                        "prompt": (
                            f'请按 lab-ops 先跑 lab_guard.py，核对系列说明文档「{doc_rel}」中'
                            f"引用但目录里不存在的条目，经我确认后修正：{err}"
                        ),
                        "file_uri": doc_uri,
                    }
                )
            for warn in s["warnings"]:
                if not doc:
                    w_prompt = (
                        f'请按 lab-ops 先跑 lab_guard.py，再用 lab_protocol.py series new --name "{s_name}" '
                        f"为系列「{s_name}」生成系列说明文档（自动收录现有 Protocol 并统一顺序）。"
                    )
                    w_loc = f"系列目录 {s_name}/（当前含 {len(s_rows)} 份 Protocol，尚无 00-说明-*.md）"
                    w_how = "点击下方按钮让助手运行 lab_protocol.py series new 自动生成系列总纲并收录现有 Protocol。"
                    w_label = "生成系列说明"
                else:
                    w_prompt = (
                        f'请按 lab-ops 先跑 lab_guard.py，将新增的组内标准同步登记到系列说明文档'
                        f'「{doc_rel}」的目录表与变更记录中，确认后写入：{warn}'
                    )
                    w_loc = f"系列说明文档 {doc_rel} 第 3 节目录表"
                    w_how = "点击下方按钮让助手把新增 Protocol 同步登记到目录表与变更记录，或打开系列说明手动补一行。"
                    w_label = "同步系列说明"
                tips.append(
                    {
                        "module": "protocols",
                        "text": warn,
                        "location": w_loc,
                        "how_to": w_how,
                        "action_label": w_label,
                        "prompt": w_prompt,
                        "file_uri": doc_uri,
                    }
                )

            series_out.append(
                {
                    "name": s_name,
                    "title": doc["title"] if doc else s_name,
                    "has_doc": doc is not None,
                    "doc_name": doc_name,
                    "doc_path": doc_rel,
                    "doc_uri": doc_uri,
                    "version": doc["version"] if doc else "",
                    "date": doc["date"] if doc else "",
                    "scope": doc["scope"] if doc else "",
                    "one_line": doc["one_line"] if doc else "",
                    "unlisted": list(s["unlisted"]),
                    "ghosts": list(s["ghosts"]),
                    "errors": list(s["errors"]),
                    "warnings": list(s["warnings"]),
                    "rows": s_rows,
                }
            )

        for entry in discovered["standalone"]:
            row = _build_protocol_row(entry, gs_dir, "", problems, tips)
            standalone_out.append(row)
            all_rows.append(row)

    return problems, tips, {
        "dir": str(gs_dir),
        "exists": gs_dir.exists(),
        "series": series_out,
        "standalone": standalone_out,
        "rows": all_rows,
    }


def build_snapshot(
    config_arg: str | None = None,
    as_of_arg: str | None = None,
    stale_days: int = 120,
    initial_tab: str = "overview",
) -> dict[str, Any]:
    """构建完整只读快照（绝不写任何文件）。未找到配置时优雅返回引导状态。"""
    explicit = _resolve_config_arg(config_arg)
    with redirect_stdout(io.StringIO()):
        try:
            cfg = common.load_config(explicit)
        except SystemExit as exc:
            return {
                "configured": False,
                "initial_tab": initial_tab,
                "message": str(exc),
                "search_order": common.SEARCH_ORDER,
                "requested_config": config_arg or "",
            }

    today = date.today()
    parsed_as_of = common.parse_month(as_of_arg) if as_of_arg else None
    as_of = parsed_as_of if parsed_as_of else (today.year, today.month)
    effective_today = date(as_of[0], as_of[1], min(today.day, 28)) if parsed_as_of else today

    missing = [
        f"{key} → {path}"
        for key, path in cfg["paths"].items()
        if key not in ("projects_root", "group_standards") and not path.exists()
    ]
    structure_problems = [f"文件缺失：{m}" for m in missing]
    if cfg.get("group_standards_explicit") and not cfg["paths"]["group_standards"].exists():
        structure_problems.append(f"目录缺失：group_standards → {cfg['paths']['group_standards']}")

    expected_sections = {
        "team": ("名单",),
        "alumni": ("名录",),
        "ideas": ("想法",),
        "equipment": ("台账",),
        "projects_index": ("课题一览", "课题"),
    }
    for key, sections in expected_sections.items():
        target = cfg["paths"][key]
        if target.exists() and not common.has_section(target, sections):
            structure_problems.append(
                f"{target.name} 缺「## {sections[0]}」小节：表格定位会退回全文扫描，可能读到别的表"
            )

    people_raw = common.check_people(cfg, as_of)
    people = _collect_people(cfg, people_raw)
    proj_problems, projects = _collect_projects(cfg, effective_today, stale_days)
    idea_problems, ideas = _collect_ideas(cfg, effective_today)
    equip_problems, equip_tips, equipment = _collect_equipment(cfg, as_of, effective_today)
    proto_problems, proto_tips, protocols = _collect_protocols(cfg)

    file_uri_by_mod = {
        "people": _to_file_uri(cfg["paths"]["team"]),
        "projects": _to_file_uri(cfg["paths"]["projects_index"]),
        "ideas": _to_file_uri(cfg["paths"]["ideas"]),
        "equipment": _to_file_uri(cfg["paths"]["equipment"]),
        "structure": _to_file_uri(cfg["config_file"]),
    }

    raw_problems: list[Any] = (
        structure_problems
        + people_raw["problems"]
        + proj_problems
        + idea_problems
        + equip_problems
        + proto_problems
    )
    dedup_problems = []
    seen_problems = set()
    for p in raw_problems:
        if isinstance(p, dict):
            text = p["text"]
            if text in seen_problems:
                continue
            seen_problems.add(text)
            dedup_problems.append(
                {
                    "module": p["module"],
                    "text": text,
                    "prompt": p["prompt"],
                    "file_uri": p.get("file_uri") or file_uri_by_mod.get(p["module"], ""),
                }
            )
        else:
            if p in seen_problems:
                continue
            seen_problems.add(p)
            mod, prompt = _classify_problem(p)
            dedup_problems.append(
                {
                    "module": mod,
                    "text": p,
                    "prompt": prompt,
                    "file_uri": file_uri_by_mod.get(mod, ""),
                }
            )

    equip_uri = _to_file_uri(cfg["paths"]["equipment"])
    wrapped_equip_tips = [
        {
            "module": "equipment",
            "text": tip,
            "location": "设备主台账 equipment/EQUIPMENT.md",
            "how_to": "点击「打开源文件」核对对应设备的上次/下次日期，或点下方按钮让助手帮你核查；若周期属有意设定可直接保留。",
            "action_label": "核对设备周期",
            "prompt": f"请按 lab-ops 核对这条设备周期提示（如有依据可保留原值）：{tip}",
            "file_uri": equip_uri,
        }
        for tip in equip_tips
    ]
    all_tips = []
    seen_tips = set()
    for tip_item in wrapped_equip_tips + proto_tips:
        t_text = tip_item["text"]
        if t_text in seen_tips:
            continue
        seen_tips.add(t_text)
        all_tips.append(tip_item)
    mode = cfg["collaboration"]["mode"]

    return {
        "configured": True,
        "initial_tab": initial_tab,
        "meta": {
            "config_file": str(cfg["config_file"]),
            "config_source": cfg["source"],
            "root": str(cfg["root"]),
            "as_of": f"{as_of[0]}-{as_of[1]:02d}",
            "school_year": people["school_year"],
            "collaboration_mode": mode,
            "collaboration_desc": common.COLLAB_MODES.get(mode, "未知"),
            "files": {
                "team": _to_file_uri(cfg["paths"]["team"]),
                "alumni": _to_file_uri(cfg["paths"]["alumni"]),
                "projects_index": _to_file_uri(cfg["paths"]["projects_index"]),
                "ideas": _to_file_uri(cfg["paths"]["ideas"]),
                "equipment": _to_file_uri(cfg["paths"]["equipment"]),
            },
        },
        "counts": {
            "students": len(people["current"]),
            "alumni": len(people["alumni"]),
            "projects": len(projects["active"]),
            "projects_closed": len(projects["closed"]),
            "ideas_total": ideas["summary"]["total"],
            "ideas_pending": ideas["summary"]["pending"],
            "ideas_stale": ideas["summary"]["stale"],
            "equipment_total": equipment["summary"]["total"],
            "equipment_due": equipment["summary"]["due"],
            "equipment_repair": len(equipment["summary"]["in_repair"]),
            "protocols": len(protocols["rows"]),
            "protocol_series": len(protocols["series"]),
            "protocol_standalone": len(protocols["standalone"]),
            "problems": len(dedup_problems),
            "tips": len(all_tips),
        },
        "problems": dedup_problems,
        "tips": all_tips,
        "people": people,
        "projects": projects,
        "ideas": ideas,
        "equipment": equipment,
        "protocols": protocols,
    }


def format_markdown_summary(snap: dict[str, Any]) -> str:
    """在不支持 ui:// 的宿主（DSH / Codex CLI 等）中优雅降级为结构化只读 Markdown。"""
    if not snap.get("configured"):
        return (
            "# Lab Ops 看板（未找到实验室配置）\n\n"
            f"{snap.get('message', '')}\n"
        )
    meta = snap["meta"]
    c = snap["counts"]
    series_tail = f"（{c['protocol_series']} 个系列）" if c.get("protocol_series", 0) > 0 else ""
    lines = [
        f"# Lab Ops 实验室只读快照（口径 {meta['as_of']} · 学年 {meta['school_year']}）",
        "",
        f"- **根目录**：`{meta['root']}`（配置来源：{meta['config_source']}）",
        f"- **协作模式**：`{meta['collaboration_mode']}`（{meta['collaboration_desc']}）",
        (
            f"- **五套记录**：在校 **{c['students']}** 人 · 已毕业 **{c['alumni']}** 人 · "
            f"在研课题 **{c['projects']}** 个（已结题 {c['projects_closed']}） · "
            f"灵感 **{c['ideas_total']}** 条（待判 {c['ideas_pending']}） · "
            f"设备 **{c['equipment_total']}** 台（到期 {c['equipment_due']}） · "
            f"组内标准 **{c['protocols']}** 份{series_tail}"
        ),
        "",
    ]
    if snap["problems"]:
        lines.append(f"## 需要处理（{len(snap['problems'])} 项）")
        lines.append("")
        for item in snap["problems"]:
            lines.append(f"- [{item['module']}] {item['text']}")
        lines.append("")
    else:
        lines.append("体检结果：五套记录全部自洽，当前没有待处理阻塞项。\n")

    if snap["tips"]:
        lines.append(f"## 仅供参考（{len(snap['tips'])} 项）")
        lines.append("")
        for tip in snap["tips"]:
            if isinstance(tip, dict):
                lines.append(f"- [{tip['module']}] {tip['text']}")
            else:
                lines.append(f"- {tip}")
        lines.append("")
    return "\n".join(lines).strip()


# --------------------------------------------------------------------------
# MCP JSON-RPC 2.0 Stdio Server
# --------------------------------------------------------------------------
TOOLS = [
    {
        "name": "open_dashboard",
        "title": "Lab Ops",
        "description": (
            "Open the read-only Lab Ops Dashboard showing all five plain-Markdown record books "
            "(people, projects, ideas, equipment, and group Protocols) and health-check alerts. "
            "Strictly read-only; never modifies files."
        ),
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "config_path": {
                    "type": "string",
                    "description": "Optional path to lab.config.json or the lab root directory.",
                },
                "as_of": {
                    "type": "string",
                    "description": "Optional YYYY-MM reference month for grade and due-date calculation.",
                },
                "tab": {
                    "type": "string",
                    "enum": ["overview", "people", "projects", "ideas", "equipment", "protocols"],
                    "description": "Optional initial tab to focus in the dashboard.",
                },
            },
            "additionalProperties": False,
        },
        "_meta": {
            "ui": {
                "resourceUri": APP_URI,
                "visibility": ["model", "app"],
            },
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "aux_pane", "title": "Lab Ops"},
                    {"type": "global", "title": "Lab Ops"},
                ]
            },
        },
    },
    {
        "name": "refresh_dashboard",
        "title": "Refresh Lab Ops Snapshot",
        "description": "App-only read-only snapshot refresh for the Lab Ops Dashboard.",
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "properties": {
                "config_path": {"type": "string"},
                "as_of": {"type": "string"},
                "tab": {"type": "string"},
            },
            "additionalProperties": False,
        },
        "_meta": {
            "ui": {
                "visibility": ["app"],
            }
        },
    },
]


def _handle_request(msg: dict[str, Any]) -> dict[str, Any] | None:
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    # Notifications (no id) require no response
    if req_id is None:
        return None

    if method == "initialize":
        client_ver = str(params.get("protocolVersion") or "2025-03-26")
        negotiated = client_ver if client_ver in SUPPORTED_MCP_VERSIONS else "2025-03-26"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": negotiated,
                "capabilities": {
                    "tools": {},
                    "resources": {},
                },
                "serverInfo": {
                    "name": SERVER_NAME,
                    "version": SERVER_VERSION,
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [
                    {
                        "uri": APP_URI,
                        "name": "Lab Ops Dashboard",
                        "description": "Offline read-only five-module dashboard for Lab Ops.",
                        "mimeType": APP_MIME,
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            },
        }

    if method == "resources/templates/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resourceTemplates": []}}

    if method == "resources/read":
        uri = params.get("uri")
        if uri != APP_URI:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
            }
        html = DASHBOARD_HTML.read_text(encoding="utf-8") if DASHBOARD_HTML.exists() else "<html><body>Missing dashboard.html</body></html>"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "contents": [
                    {
                        "uri": APP_URI,
                        "mimeType": APP_MIME,
                        "text": html,
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if name not in {"open_dashboard", "refresh_dashboard"}:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            }
        tab = str(arguments.get("tab") or "overview")
        if tab not in {"overview", "people", "projects", "ideas", "equipment", "protocols"}:
            tab = "overview"
        snap = build_snapshot(
            config_arg=arguments.get("config_path"),
            as_of_arg=arguments.get("as_of"),
            initial_tab=tab,
        )
        summary_md = format_markdown_summary(snap)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": summary_md}],
                "structuredContent": snap,
                "isError": False,
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> int:
    """支持标准 MCP 按行 JSON-RPC（默认）与 Content-Length 帧头双兼容读取。"""
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer

    def send(payload: dict[str, Any], framed: bool) -> None:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if framed:
            header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
            stdout.write(header + raw)
        else:
            stdout.write(raw + b"\n")
        stdout.flush()

    while True:
        line = stdin.readline()
        if not line:
            break
        stripped = line.strip()
        if not stripped:
            continue

        framed = False
        if stripped.lower().startswith(b"content-length:"):
            framed = True
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = stdin.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = stdin.read(length)
            if not body:
                break
        else:
            body = stripped

        try:
            decoded = json.loads(body.decode("utf-8"))
        except Exception as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            send(err, framed)
            continue

        if isinstance(decoded, list):
            responses = []
            for item in decoded:
                if isinstance(item, dict):
                    resp = _handle_request(item)
                    if resp is not None:
                        responses.append(resp)
            if responses:
                raw_batch = json.dumps(responses, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                if framed:
                    stdout.write(f"Content-Length: {len(raw_batch)}\r\n\r\n".encode("ascii") + raw_batch)
                else:
                    stdout.write(raw_batch + b"\n")
                stdout.flush()
        elif isinstance(decoded, dict):
            resp = _handle_request(decoded)
            if resp is not None:
                send(resp, framed)

    return 0


if __name__ == "__main__":
    raise SystemExit(serve_stdio())
