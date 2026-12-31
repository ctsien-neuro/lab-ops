#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""冒烟测试：改完脚本先跑这个，别靠印象。

    python tests/smoke.py

覆盖：初始化、配置发现（向上查找 / LAB_CONFIG / DSH_HOME 的优先级）、
节内表格定位、设备台账的倒挂与可疑周期、缺小节报警；
以及 group-protocol 模块（固定模板 / 新建 / 改版归档 / check）。
全部通过退出码 0，否则 1。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "lab-ops"
SCRIPTS = SKILL / "scripts"
PY = sys.executable

EXPECTED_FILES = [
    "lab.config.json",
    "people/TEAM.md",
    "people/ALUMNI.md",
    "ideas/IDEAS.md",
    "equipment/EQUIPMENT.md",
    "projects/INDEX.md",
    "projects/_template/00-立项书.md",
    "projects/_template/01-档案.md",
    "projects/_template/02-协议-模板.md",
]

RESULTS: list[tuple[str, bool, str]] = []


def run(script: str, *args: str, cwd: Path | None = None, env: dict | None = None):
    clean = {k: v for k, v in os.environ.items() if k not in ("LAB_CONFIG", "DSH_HOME")}
    if env:
        clean.update(env)
    proc = subprocess.run(
        [PY, str(SCRIPTS / script), *args],
        cwd=str(cwd) if cwd else None,
        env=clean,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def run_test_tool(script: str, *args: str, cwd: Path | None = None):
    """调用 tests/ 目录下的校验与打包工具。"""
    proc = subprocess.run(
        [PY, str(REPO / "tests" / script), *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def run_protocol(*args: str) -> tuple[int, str]:
    """调用 lab_protocol.py（group-protocol 模块的脚本）。"""
    return run("lab_protocol.py", *args)


def case(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    mark = "PASS" if ok else "FAIL"
    print(f"{mark}  {name}")
    if not ok and detail:
        print("      " + detail.strip().replace("\n", "\n      ")[:600])


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def equipment_table(rows: str) -> str:
    return (
        "# 仪器与设备台账\n\n最后更新：2026-01-01\n\n## 台账\n\n"
        "| 编号 | 名称 | 类别 | 型号 / 配置 | 位置 | 负责人 | 状态 | 购入 | 保修至 | 上次校准 | 下次校准 | 备注 |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        f"{rows}\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument(
        "--workdir",
        default=None,
        help="测试用的临时根目录；默认在当前目录下建 .lab-ops-smoke（不用系统 temp，沙箱常不可写）",
    )
    ap.add_argument("--keep", action="store_true", help="保留测试产物，方便排查")
    args = ap.parse_args()

    tmp = Path(args.workdir) if args.workdir else Path.cwd() / ".lab-ops-smoke"
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    print(f"测试工作区：{tmp}\n")
    try:
        base = tmp / "base"
        rc, out = run("lab_init.py", "--root", str(base))
        missing = [p for p in EXPECTED_FILES if not (base / p).exists()]
        base_cfg_raw = json.loads((base / "lab.config.json").read_text(encoding="utf-8")) if (base / "lab.config.json").exists() else {}
        protocols_ready = (base / "protocols").is_dir() and base_cfg_raw.get("paths", {}).get("group_standards") == "protocols"
        case("init 建出全部文件与组内标准目录", rc == 0 and not missing and protocols_ready, f"rc={rc} 缺：{missing} protocols={protocols_ready}")
        case("init 打印注册方式", "LAB_CONFIG" in out, out[-300:])

        rc, out = run("lab_check.py", cwd=base)
        case("空库体检通过且含组内标准统计", rc == 0 and "没有发现问题" in out and "组内标准 0 份" in out, f"rc={rc}\n{out[-400:]}")
        case("配置来源显示为向上查找", "向上查找" in out, out[:300])

        # 配置优先级：DSH_HOME 里有另一份配置，但当前目录是实验室根 → 用实验室那份
        decoy = tmp / "decoy"
        write(decoy / "lab.config.json", (base / "lab.config.json").read_text(encoding="utf-8"))
        rc, out = run("lab_check.py", cwd=base, env={"DSH_HOME": str(decoy)})
        case("cwd 向上查找优先于 $DSH_HOME", f"向上查找自 {base}" in out, out[:400])

        rc, out = run("lab_check.py", cwd=base, env={"LAB_CONFIG": str(decoy / "lab.config.json")})
        case("$LAB_CONFIG 优先于 cwd", "$LAB_CONFIG" in out, out[:400])

        # 表格定位：文件前部塞一张字段齐全的诱饵表
        decoy_lab = tmp / "decoy_lab"
        shutil.copytree(base, decoy_lab)
        team = decoy_lab / "people/TEAM.md"
        team.write_text(
            "## 概览\n\n| 姓名 | 入学 | 年级 | 预计毕业 |\n| --- | --- | --- | --- |\n"
            "| 诱饵甲 | 2024-09 | 研三 | 2027-06 |\n\n" + team.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        rc, out = run("roster.py", "--config", str(decoy_lab / "lab.config.json"))
        case("节内定位挡住诱饵表", "在校 0 人" in out, out[:400])

        # 设备：日期倒挂算问题
        bad = tmp / "bad"
        shutil.copytree(base, bad)
        write(
            bad / "equipment/EQUIPMENT.md",
            equipment_table(
                "| EQ-1 | 超低温冰箱 | 冷链 | X | 样本室 | 李 | 在用 | 2019-11 | — | 2027-05 | 2026-06 | 倒挂 |"
            ),
        )
        rc, out = run("lab_check.py", cwd=bad)
        case("设备日期倒挂被抓到", rc == 1 and "倒挂" in out, f"rc={rc}\n{out[-400:]}")

        # 设备：写错年份只算提示，不改退出码
        far = tmp / "far"
        shutil.copytree(base, far)
        write(
            far / "equipment/EQUIPMENT.md",
            equipment_table("| EQ-2 | 某装置 | 其他 | X | 角落 | 刘 | 在用 | 2025-01 | — | — | 2035-01 | 写错 |"),
        )
        rc, out = run("lab_check.py", cwd=far)
        case("离谱日期只提示不改退出码", rc == 0 and "仅供参考" in out, f"rc={rc}\n{out[-400:]}")

        # 缺小节 → 结构报警
        nohead = tmp / "nohead"
        shutil.copytree(base, nohead)
        (nohead / "people/TEAM.md").write_text("# 随便什么\n\n没有名单小节。\n", encoding="utf-8")
        rc, out = run("lab_check.py", cwd=nohead)
        case("缺「## 名单」小节会报警", rc == 1 and "缺「## 名单」小节" in out, f"rc={rc}\n{out[-400:]}")

        # 回归：H1 标题以「课题」开头时，不能把「## 课题一览」的表格切走
        h1 = tmp / "h1"
        shutil.copytree(base, h1)
        (h1 / "projects/张三/痛觉敏化").mkdir(parents=True)
        write(h1 / "projects/张三/痛觉敏化/01-档案.md", "# 档案\n")
        write(
            h1 / "projects/INDEX.md",
            "# 课题索引\n\n## 说明\n\n没什么。\n\n## 课题一览\n\n"
            "| 学生 | 课题名 | 目录 | 状态 | 一句话摘要 | 最后更新 |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| 张三 | 痛觉敏化 | 张三/痛觉敏化 | 构思 | 测试用 | 2026-12-01 |\n",
        )
        rc, out = run("lab_check.py", cwd=h1)
        case("H1 以「课题」开头不影响读表", "课题 1 个" in out and "没有这一行" not in out, f"rc={rc}\n{out[-400:]}")

        # 学制覆盖：硕博连读 5 年，不能被当成超期或算错毕业
        five = tmp / "five"
        shutil.copytree(base, five)
        write(
            five / "people/TEAM.md",
            "# 实验室成员名单\n\n名单更新：2026-12-08\n\n## 名单\n\n"
            "| 姓名 | 拼音 | 缩写 | 姓氏 | 入学 | 学制 | 年级（2026-12） | 预计毕业 |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| 硕博甲 | Shuo Bojia | SBJ | 硕 | 2024-09 | 5 | 研三 | 2029-06 |\n"
            "| 普通乙 | Pu Tongyi | PTY | 普 | 2024-09 | — | 研三 | 2027-06 |\n",
        )
        rc, out = run("lab_check.py", cwd=five)
        rc2, out2 = run("roster.py", "--config", str(five / "lab.config.json"))
        case(
            "学制列覆盖默认年数",
            rc == 0 and "超过" not in out and rc2 == 0 and "（5 年）" in out2,
            f"check rc={rc} roster rc={rc2}\n{out[-300:]}\n{out2[-400:]}",
        )

        # 结题归档：预览不动文件，--apply 才移动并改索引
        arch = tmp / "arch"
        shutil.copytree(base, arch)
        pdir = arch / "projects/张三/痛觉敏化"
        write(pdir / "01-档案.md", "# 档案\n")
        write(
            arch / "projects/INDEX.md",
            "# 课题索引\n\n最后更新：2026-12-01\n\n## 课题一览\n\n"
            "| 学生 | 课题名 | 目录 | 状态 | 一句话摘要 | 最后更新 |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| 张三 | 痛觉敏化 | 张三/痛觉敏化 | 实验 | 测试用 | 2026-12-01 |\n\n"
            "## 已结题\n\n| 学生 | 课题名 | 结题时间 | 产出 | 目录 |\n"
            "| --- | --- | --- | --- | --- |\n| — | （暂无） | — | — | — |\n",
        )
        cfgp = str(arch / "lab.config.json")
        rc, out = run("lab_archive.py", "--project", "张三/痛觉敏化", "--date", "2027-06", "--config", cfgp)
        case("结题预览不动文件", rc == 0 and pdir.exists() and "预览" in out, f"rc={rc}\n{out[-400:]}")

        rc, out = run(
            "lab_archive.py", "--project", "张三/痛觉敏化", "--date", "2027-06",
            "--output", "论文一篇", "--apply", "--config", cfgp,
        )
        moved = arch / "projects/_archive/张三-痛觉敏化"
        idx_text = (arch / "projects/INDEX.md").read_text(encoding="utf-8")
        backups = list((arch / "projects").glob("INDEX.md.bak-*"))
        case(
            "结题归档：移动目录并改索引",
            rc == 0 and moved.exists() and not pdir.exists()
            and "_archive/张三-痛觉敏化" in idx_text and "2027-06" in idx_text
            and "| 张三 | 痛觉敏化 | 张三/痛觉敏化 |" not in idx_text
            and len(backups) == 1,
            f"rc={rc} 移动到={moved.exists()} 原目录={pdir.exists()} 备份={len(backups)}\n{idx_text[-500:]}",
        )

        # 身份区分：博士按博一计、博士后不排年级也不推毕业
        roles = tmp / "roles"
        shutil.copytree(base, roles)
        write(
            roles / "people/TEAM.md",
            "# 实验室成员名单\n\n名单更新：2026-12-08\n\n## 名单\n\n"
            "| 姓名 | 拼音 | 缩写 | 姓氏 | 身份 | 入学 | 学制 | 年级（2026-12） | 预计毕业 |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| 博士甲 | Bo Shi | BS | 博 | 博士 | 2025-09 | — | 博二 | 2029-06 |\n"
            "| 博后乙 | Bo Hou | BH | 侯 | 博士后 | 2025-09 | — | — | — |\n",
        )
        rc, out = run("roster.py", "--config", str(roles / "lab.config.json"))
        rc2, out2 = run("lab_check.py", cwd=roles)
        case(
            "博士按身份计年级、博士后不排年级",
            rc == 0 and "博二" in out and "博后乙 | 博士后" in out.replace("  ", " ")
            and "超过" not in out2 and rc2 == 0,
            f"roster rc={rc} check rc={rc2}\n{out[-500:]}\n{out2[-300:]}",
        )
        # 自定义：身份与状态词表都能改，不用动代码
        custom = tmp / "custom"
        shutil.copytree(base, custom)
        custom_cfg = custom / "lab.config.json"
        data = json.loads(custom_cfg.read_text(encoding="utf-8"))
        data["roles"]["直博"] = {"prefix": "博", "years": 5, "student": True}
        data["vocabularies"]["project_status"] = ["立案", "推进", "收尾"]
        custom_cfg.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        write(
            custom / "people/TEAM.md",
            "# 实验室成员名单\n\n名单更新：2026-12-08\n\n## 名单\n\n"
            "| 姓名 | 拼音 | 缩写 | 姓氏 | 身份 | 入学 | 学制 | 年级（2026-12） | 预计毕业 |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| 直博甲 | Zhi Bojia | ZBJ | 直 | 直博 | 2022-09 | — | 博五 | 2027-06 |\n",
        )
        write(custom / "projects/李四/自定义课题/01-档案.md", "# 档案\n")
        write(
            custom / "projects/INDEX.md",
            "# 课题索引\n\n最后更新：2026-12-01\n\n## 课题一览\n\n"
            "| 学生 | 课题名 | 目录 | 状态 | 一句话摘要 | 最后更新 |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| 李四 | 自定义课题 | 李四/自定义课题 | 推进 | 测试 | 2026-12-01 |\n",
        )
        rc, out = run("lab_check.py", cwd=custom)
        rc2, out2 = run("roster.py", "--config", str(custom_cfg))
        case(
            "自定义身份与状态词表生效",
            rc == 0 and "博五" in out2 and "不在约定取值内" not in out,
            f"check rc={rc} roster rc={rc2}\n{out[-400:]}\n{out2[-400:]}",
        )

        # 升级检查：数据文件少了模板里的列要能报出来
        old = tmp / "old"
        shutil.copytree(base, old)
        team_old = old / "people/TEAM.md"
        text = team_old.read_text(encoding="utf-8")
        text = text.replace("| 姓名 | 拼音 | 缩写 | 姓氏 | 身份 | 入学 | 学制 | 年级", "| 姓名 | 拼音 | 缩写 | 姓氏 | 入学 | 年级")
        text = text.replace("| --- | --- | --- | --- | --- | --- | --- | --- | --- |", "| --- | --- | --- | --- | --- | --- | --- | --- |")
        text = text.replace("| — | — | — | — | — | — | — | — | — |", "| — | — | — | — | — | — | — |")
        team_old.write_text(text, encoding="utf-8")
        rc, out = run("lab_check.py", "--upgrade", cwd=old)
        case(
            "升级检查能列出缺列",
            rc == 0 and "身份" in out and "学制" in out and "缺列" in out,
            f"rc={rc}\n{out[-400:]}",
        )

        # 批量打包：只对含 make_dist.py 的包有意义（公开版没有这个脚本）
        if (SCRIPTS / "make_dist.py").exists():
            # 批量打包：一份名单出多份，台账逐行追加
            batch_dir = tmp / "batch"
            batch_dir.mkdir(parents=True, exist_ok=True)
            (batch_dir / "名单.tsv").write_text(
                "# 内测名单\n张三（某大学）\n王五（某医院）\tB-005\n", encoding="utf-8"
            )
            rc, out = run(
                "make_dist.py", "--batch", str(batch_dir / "名单.tsv"), "--owner", "测试PI",
                "--out", str(batch_dir / "dist"), "--ledger", str(batch_dir / "dist" / "l.tsv"),
            )
            z1 = (batch_dir / "dist" / "lab-ops-v1.0-B-001.zip").exists()
            z2 = (batch_dir / "dist" / "lab-ops-v1.0-B-005.zip").exists()
            led = batch_dir / "dist" / "l.tsv"
            rows_ok = led.exists() and len(led.read_text(encoding="utf-8").strip().splitlines()) == 3
            case("批量打包：名单出多份 + 台账逐行", rc == 0 and z1 and z2 and rows_ok, f"rc={rc} B-001={z1} B-005={z2}\n{out[-400:]}")
        else:
            print("SKIP  批量打包（公开版不含 make_dist.py）")

        # 增量打包：只对含 make_dist.py 的包有意义（公开版没有这个脚本）
        if (SCRIPTS / "make_dist.py").exists():
            # 增量打包：加人只补新的，已发过的不重发
            inc = tmp / "inc"
            inc.mkdir(parents=True, exist_ok=True)
            lst = inc / "r.tsv"
            lst.write_text("# 名单\n甲老师\n乙老师\n", encoding="utf-8")
            rc1, _ = run("make_dist.py", "--batch", str(lst), "--owner", "测试PI",
                         "--out", str(inc / "d"), "--ledger", str(inc / "d" / "l.tsv"))
            first = (inc / "d" / "lab-ops-v1.0-B-002.zip").exists()
            lst.write_text("# 名单\n甲老师\n乙老师\n丙老师\n", encoding="utf-8")
            rc2, out2 = run("make_dist.py", "--batch", str(lst), "--owner", "测试PI",
                            "--out", str(inc / "d"), "--ledger", str(inc / "d" / "l.tsv"))
            new3 = (inc / "d" / "lab-ops-v1.0-B-003.zip").exists()
            led = inc / "d" / "l.tsv"
            rows = len(led.read_text(encoding="utf-8").strip().splitlines()) if led.exists() else 0
            no_dup = "B-001" not in out2.split("本次新生成")[-1]
            case("增量打包：加人只补新编号", rc1 == 0 and rc2 == 0 and first and new3 and rows == 4 and no_dup,
                 f"rc={rc1}/{rc2} B-002={first} B-003={new3} 台账行={rows}\n{out2[-400:]}")
        else:
            print("SKIP  增量打包（公开版不含 make_dist.py）")

        guard = tmp / "guard"
        shutil.copytree(base, guard)
        cfg_path = guard / "lab.config.json"
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        data["collaboration"] = {"mode": "pi-only"}
        cfg_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        rc_closed, out_closed = run(
            "lab_guard.py", "--path", "projects/张三/痛觉敏化/00-立项书.md", "--config", str(cfg_path)
        )
        rc_open, out_open = run(
            "lab_guard.py", "--path", "projects/张三/痛觉敏化/00-立项书.md", "--config", str(base / "lab.config.json")
        )
        case(
            "守卫按协作模式判断",
            rc_closed == 1 and "需要 PI 确认" in out_closed and rc_open == 0,
            f"pi-only rc={rc_closed}\n{out_closed}\nopen rc={rc_open}",
        )

        # 分发打包：只对「未盖章的主包」有意义——公开版没有脚本，已发出的副本不能再打
        master_notice = SCRIPTS.parent / "NOTICE.md"
        can_package = (
            (SCRIPTS / "make_dist.py").exists()
            and master_notice.exists()
            and "{{TO}}" in master_notice.read_text(encoding="utf-8")
        )
        if not can_package:
            print("SKIP  分发打包（公开版不含 make_dist.py，或这份副本已盖过章）")
        else:
            dist = tmp / "dist"
            ledger = dist / "ledger.tsv"
            rc, out = run(
                "make_dist.py", "--to", "测试实验室", "--id", "B-TEST",
                "--owner", "测试PI", "--out", str(dist), "--ledger", str(ledger),
            )
            zip_path = dist / "lab-ops-v1.0-B-TEST.zip"
            detail = f"rc={rc}\n{out[-500:]}"
            ok = rc == 0 and zip_path.exists()
            if ok:
                with zipfile.ZipFile(zip_path) as zf:
                    names = zf.namelist()
                    notice = zf.read("NOTICE.md").decode("utf-8")
                    lic = zf.read("LICENSE").decode("utf-8")
                ok = (
                    "测试实验室" in notice
                    and "B-TEST" in notice
                    and "测试PI" in lic
                    and "{{" not in notice
                    and not any(n.endswith("lab.config.json") or n.endswith(".pyc") for n in names)
                    and ledger.exists()
                    and "B-TEST" in ledger.read_text(encoding="utf-8")
                )
                detail = f"条目数={len(names)} 通知含接收方={'测试实验室' in notice}\n{out[-300:]}"
            case("分发打包：盖章到人且不含本机配置", ok, detail)
        # ---------------- 第五模块「规」（组内标准 Protocol，与人·事·思·器完全并列） ----------------
        # A. 走 lab.config.json（--config / cwd）直接新建并由 lab_check.py 统一体检
        p5 = tmp / "pillar5"
        shutil.copytree(base, p5)
        rc_empty, out_empty = run_protocol("check", "--config", str(p5 / "lab.config.json"))
        case("空组内标准目录 check 通过", rc_empty == 0 and "0 份 Protocol，0 个错误" in out_empty, out_empty)

        rc_new5, out_new5 = run_protocol(
            "new",
            "--config", str(p5 / "lab.config.json"),
            "--category", "通用规范",
            "--name", "02-协议-命名与归档",
            "--title", "命名与归档 Protocol",
            "--date", "2026-12-26",
        )
        p5_md = p5 / "protocols" / "通用规范" / "02-协议-命名与归档" / "02-协议-命名与归档.md"
        rc_chk5, out_chk5 = run("lab_check.py", "--json", cwd=p5)
        chk5_data = json.loads(out_chk5) if rc_chk5 == 0 else {}
        case(
            "组内标准通过 lab.config.json 新建并接入 lab_check",
            rc_new5 == 0
            and p5_md.exists()
            and "`protocols/通用规范/02-协议-命名与归档/`" in p5_md.read_text(encoding="utf-8")
            and rc_chk5 == 0
            and chk5_data.get("counts", {}).get("protocols") == 1,
            f"new={rc_new5} check={rc_chk5}\n{out_new5[-300:]}\n{out_chk5[-400:]}",
        )

        # 破坏组内标准元数据 → lab_check.py 全库体检直接退出码 1 报警
        write(p5 / "protocols" / "02-协议-坏标准" / "02-协议-坏标准.md", "# 坏标准\n\n缺元数据表\n")
        rc_bad5, out_bad5 = run("lab_check.py", cwd=p5)
        case(
            "lab_check 能抓到损坏的组内标准 Protocol",
            rc_bad5 == 1 and "组内标准「02-协议-坏标准/02-协议-坏标准.md」" in out_bad5,
            f"rc={rc_bad5}\n{out_bad5[-400:]}",
        )

        # B. 旧版 lab.config.json 未填 group_standards 时自动兼容已有的 实验资源/组内标准，且 file 模式区分组内标准与课题协议
        legacy = tmp / "legacy_gs"
        shutil.copytree(base, legacy)
        shutil.rmtree(legacy / "protocols", ignore_errors=True)
        (legacy / "实验资源" / "组内标准").mkdir(parents=True, exist_ok=True)
        lcfg_path = legacy / "lab.config.json"
        ldata = json.loads(lcfg_path.read_text(encoding="utf-8"))
        ldata["paths"].pop("group_standards", None)
        ldata["collaboration"] = {"mode": "file"}
        lcfg_path.write_text(json.dumps(ldata, ensure_ascii=False, indent=2), encoding="utf-8")
        rc_lnew, _ = run_protocol(
            "new", "--config", str(lcfg_path), "--name", "02-协议-旧目录兼容", "--title", "旧目录兼容 Protocol"
        )
        legacy_md = legacy / "实验资源" / "组内标准" / "02-协议-旧目录兼容" / "02-协议-旧目录兼容.md"
        rc_g_std, out_g_std = run("lab_guard.py", "--path", str(legacy_md), "--config", str(lcfg_path))
        rc_g_prj, out_g_prj = run(
            "lab_guard.py", "--path", "projects/张三/痛觉敏化/02-协议-染色.md", "--config", str(lcfg_path)
        )
        case(
            "旧配置自动兼容 实验资源/组内标准 且 file 模式守卫区分两类协议",
            rc_lnew == 0
            and legacy_md.exists()
            and rc_g_std == 1
            and "组内标准 Protocol" in out_g_std
            and rc_g_prj == 0
            and "课题内「02-协议」" in out_g_prj,
            f"lnew={rc_lnew} g_std={rc_g_std} g_prj={rc_g_prj}\n{out_g_std}\n{out_g_prj}",
        )

        # C. 显式 --standards-dir 生命周期：新建 / 改版归档 / check / list
        std = tmp / "protocol" / "实验资源" / "组内标准"
        std.mkdir(parents=True, exist_ok=True)
        # 1. new：固定模板、目录/文件名同名、v1、loc 正确
        rc, out = run_protocol("new", "--standards-dir", str(std), "--category", "测试分类",
                      "--name", "02-协议-测试写作", "--title", "测试写作 Protocol",
                      "--date", "2026-12-23", "--change", "初稿：测试结构", "--why", "冒烟测试")
        f = std / "测试分类" / "02-协议-测试写作" / "02-协议-测试写作.md"
        text = f.read_text(encoding="utf-8") if f.exists() else ""
        case("new 生成文件", rc == 0 and f.exists(), out)
        case("new 无 {{}} 残留", "{{" not in text and "}}" not in text)
        case("new 头部字段齐全",
             all(k in text for k in ("| 版本 | v1 |", "| 日期 | 2026-12-23 |", "| 文件状态 | 现行版 |",
                                     "| 维护位置 | `实验资源/组内标准/测试分类/02-协议-测试写作/` |")),
             text[:500])
        case("new 末尾有变更记录 v1 行",
             "## 变更记录" in text and "| v1 | 2026-12-23 | 初稿：测试结构 | 冒烟测试 |" in text)

        # 2. check 通过
        rc, out = run_protocol("check", "--standards-dir", str(std))
        case("check 通过", rc == 0 and "0 个错误" in out, out)

        # 3. 放两个假的旧导出，minor 改版会移进 归档
        f.with_suffix(".docx").write_bytes(b"fake docx")
        f.with_suffix(".pdf").write_bytes(b"fake pdf")
        rc, out = run_protocol("revise", str(f), "--level", "minor", "--change", "补充细节",
                      "--why", "组会讨论", "--date", "2026-12-24")
        arc = f.parent / "归档" / "02-协议-测试写作-2026-12-23-v1.md"
        newtext = f.read_text(encoding="utf-8")
        case("revise minor 成功", rc == 0 and arc.exists(), out)
        case("旧版归档存在且标已归档",
             arc.exists() and "| 版本 | v1 |" in arc.read_text(encoding="utf-8")
             and "| 文件状态 | 已归档 |" in arc.read_text(encoding="utf-8"))
        case("现行版变 v1.1 且日期更新",
             "| 版本 | v1.1 |" in newtext and "| 日期 | 2026-12-24 |" in newtext)
        case("变更记录追加 v1.1 行",
             "| v1.1 | 2026-12-24 | 补充细节 | 组会讨论 |" in newtext)
        case("旧 docx/pdf 移入归档",
             (arc.parent / "02-协议-测试写作-2026-12-23-v1.docx").exists()
             and not f.with_suffix(".docx").exists()
             and not f.with_suffix(".pdf").exists())

        # 4. check 通过
        rc, out = run_protocol("check", "--standards-dir", str(std))
        case("改版后 check 通过", rc == 0 and "0 个错误" in out, out)

        # 5. major
        rc, out = run_protocol("revise", str(f), "--level", "major", "--change", "重写流程",
                      "--why", "适用面变了", "--date", "2026-12-25")
        arc2 = f.parent / "归档" / "02-协议-测试写作-2026-12-24-v1.1.md"
        newtext = f.read_text(encoding="utf-8")
        case("revise major 成功并归档 v1.1", rc == 0 and arc2.exists(), out)
        case("现行版变 v2.0", "| 版本 | v2.0 |" in newtext and "| 日期 | 2026-12-25 |" in newtext)
        case("归档的旧版仍是 v1.1",
             arc2.exists() and "| 版本 | v1.1 |" in arc2.read_text(encoding="utf-8"))

        # 6. 重复 new 被拒
        rc, out = run_protocol("new", "--standards-dir", str(std), "--name", "02-协议-测试写作",
                      "--title", "测试写作 Protocol")
        case("重复 new 被拒", rc != 0 and "已存在" in out, out)

        # 7. check 能抓到坏文件
        bad = std / "02-协议-坏例子"
        bad.mkdir()
        (bad / "02-协议-坏例子.md").write_text("# 坏例子\n\n没有元数据表\n", encoding="utf-8")
        rc, out = run_protocol("check", "--standards-dir", str(std))
        case("check 能抓到坏文件", rc == 1 and "缺字段" in out, out)

        # 8. list 正常
        rc, out = run_protocol("list", "--standards-dir", str(std))
        case("list 正常", rc == 0 and "v2.0" in out, out)

        # ---------------- 防泄露与最小运行集白名单分发 ----------------
        # 1. desensitize：外部目录基线 + 通用路径/内网 IP/邮箱扫描
        ext_lab = tmp / "ext_lab"
        fake_member = "虚构" + "测员甲"
        fake_win_path = "C:" + "\\" + "Users" + "\\" + "fakeuser" + "\\" + "secret.md"
        fake_lan_ip = ".".join(["192", "168", "99", "42"])
        fake_email = "leak" + "@" + "private-lab.invalid"
        write(
            ext_lab / "people/TEAM.md",
            f"# 成员\n\n## 名单\n\n| 姓名 | 拼音 | 缩写 |\n| --- | --- | --- |\n| {fake_member} | Xu Gou | XG |\n",
        )
        dirty_skill = tmp / "dirty_skill"
        write(
            dirty_skill / "notes.md",
            f"引用了 {fake_member}，路径 {fake_win_path}，内网 {fake_lan_ip}，邮箱 {fake_email}\n",
        )
        rc, out = run_test_tool(
            "desensitize.py", "--skill", str(dirty_skill), "--against-dir", str(ext_lab)
        )
        case(
            "desensitize 抓到外部基线词与隐私路径/IP/邮箱",
            rc == 1
            and fake_member in out
            and "Windows 绝对路径" in out
            and "内网 IP 地址" in out
            and "邮箱" in out,
            out[-500:],
        )

        # 2. pack_dist：按白名单同时打出 skill.zip（DSH/通用）与 google-plugin.zip（Google）
        clean_repo = tmp / "clean_repo"
        shutil.copytree(
            REPO,
            clean_repo,
            ignore=shutil.ignore_patterns(".git", ".lab-ops-smoke", ".agents", ".agent", "dist", "__pycache__"),
        )
        dist_out = tmp / "dist_out"
        rc, out = run_test_tool("pack_dist.py", "--source", str(clean_repo), "--format", "all", "--out", str(dist_out))
        skill_zips = list(dist_out.glob("lab-ops-v*-skill.zip"))
        plugin_zips = list(dist_out.glob("lab-ops-v*-google-plugin.zip"))
        skill_names: list[str] = []
        plugin_names: list[str] = []
        if skill_zips:
            with zipfile.ZipFile(skill_zips[0]) as zf:
                skill_names = zf.namelist()
        if plugin_zips:
            with zipfile.ZipFile(plugin_zips[0]) as zf:
                plugin_names = zf.namelist()
        skill_clean = (
            "lab-ops/SKILL.md" in skill_names
            and "lab-ops/plugin.json" not in skill_names
            and "lab-ops/mcp_config.json" not in skill_names
            and not any(
                n.startswith(("lab-ops/tests/", "lab-ops/docs/", "lab-ops/.agents/", "lab-ops/.git/", "lab-ops/mcp/"))
                for n in skill_names
            )
        )
        plugin_clean = (
            "lab-ops/plugin.json" in plugin_names
            and "lab-ops/mcp_config.json" in plugin_names
            and "lab-ops/mcp/lab_ops_mcp.py" in plugin_names
            and "lab-ops/mcp/dashboard.html" in plugin_names
            and "lab-ops/assets/logo.svg" in plugin_names
            and "lab-ops/rules/AGENTS.md" in plugin_names
            and "lab-ops/skills/lab-ops/SKILL.md" in plugin_names
            and not any(
                n.startswith(
                    ("lab-ops/tests/", "lab-ops/docs/", "lab-ops/.agents/", "lab-ops/.git/", "lab-ops/.claude-plugin/")
                )
                for n in plugin_names
            )
        )
        case(
            "pack_dist 同时打出 skill 与 google-plugin 最小运行集",
            rc == 0 and len(skill_zips) == 1 and len(plugin_zips) == 1 and skill_clean and plugin_clean,
            f"rc={rc} skill={len(skill_zips)}({len(skill_names)}) plugin={len(plugin_zips)}({len(plugin_names)})\n{out[-500:]}",
        )

        # 3. preflight plugin-dist：白名单外文件（如草稿、本地规则）必须阻塞
        unpacked_plugin = tmp / "unpacked_plugin"
        if plugin_zips:
            with zipfile.ZipFile(plugin_zips[0]) as zf:
                zf.extractall(unpacked_plugin)
        staged_plugin = unpacked_plugin / "lab-ops"
        write(staged_plugin / "scratch-note.md", "# 临时笔记\n")
        write(staged_plugin / ".agents/rules/local.md", "# 本地规则\n")
        rc, out = run_test_tool(
            "preflight.py", "--variant", "public", "--target", "plugin-dist", "--root", str(staged_plugin)
        )
        case(
            "preflight plugin-dist 拦截白名单外文件与本地规则",
            rc == 1 and "scratch-note.md" in out and ".agents/rules/local.md" in out,
            out[-500:],
        )

        # 4. preflight skill-dist：非声明文件里出现未放行邮箱必须阻塞
        unpacked_skill = tmp / "unpacked_skill"
        if skill_zips:
            with zipfile.ZipFile(skill_zips[0]) as zf:
                zf.extractall(unpacked_skill)
        staged_skill = unpacked_skill / "lab-ops"
        guard_copy = staged_skill / "scripts/lab_guard.py"
        if guard_copy.exists():
            guard_copy.write_text(
                guard_copy.read_text(encoding="utf-8") + f"\n# contact: {fake_email}\n",
                encoding="utf-8",
            )
            rc, out = run_test_tool(
                "preflight.py", "--variant", "public", "--target", "skill-dist", "--root", str(staged_skill)
            )
        else:
            rc, out = 0, "guard_copy missing"
        case(
            "preflight skill-dist 拦截脚本中泄露的邮箱",
            rc == 1 and "疑似私有信息泄露" in out and "scripts/lab_guard.py" in out,
            out[-500:],
        )

        # 5. preflight plugin-dist：plugin.json 含未支持顶层字段必须阻塞
        (staged_plugin / "scratch-note.md").unlink(missing_ok=True)
        shutil.rmtree(staged_plugin / ".agents", ignore_errors=True)
        pjson = staged_plugin / "plugin.json"
        if pjson.exists():
            pdata = json.loads(pjson.read_text(encoding="utf-8"))
            pdata["unexpectedField"] = True
            pjson.write_text(json.dumps(pdata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            rc, out = run_test_tool(
                "preflight.py", "--variant", "public", "--target", "plugin-dist", "--root", str(staged_plugin)
            )
        else:
            rc, out = 0, "plugin.json missing"
        case(
            "preflight plugin-dist 拦截 plugin.json 未知顶层字段",
            rc == 1 and "unexpectedField" in out,
            out[-500:],
        )

        # ---------------- V2.0 本地只读 MCP Server 与离线看板协议 ----------------
        mcp_script = REPO / "mcp" / "lab_ops_mcp.py"
        mcp_lab = tmp / "mcp_lab"
        shutil.copytree(base, mcp_lab)
        run_protocol(
            "new",
            "--config", str(mcp_lab / "lab.config.json"),
            "--name", "02-协议-看板测试",
            "--title", "看板测试 Protocol",
            "--date", "2026-12-28",
        )
        empty_cwd = tmp / "no_cfg_dir"
        empty_cwd.mkdir(parents=True, exist_ok=True)

        rpc_lines = [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "ui://lab-ops/dashboard.html"}}),
            json.dumps({
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "open_dashboard", "arguments": {"config_path": str(mcp_lab)}},
            }),
            json.dumps({
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "open_dashboard", "arguments": {}},
            }),
        ]
        clean_env = {k: v for k, v in os.environ.items() if k not in ("LAB_CONFIG", "DSH_HOME")}
        clean_env["DSH_HOME"] = str(empty_cwd)
        mcp_proc = subprocess.run(
            [PY, str(mcp_script)],
            input="\n".join(rpc_lines) + "\n",
            cwd=str(empty_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        rpc_resps = {
            obj["id"]: obj
            for line in (mcp_proc.stdout or "").splitlines()
            if line.strip()
            for obj in [json.loads(line)]
            if isinstance(obj, dict) and "id" in obj
        }

        # 1. initialize + tools/list
        init_ok = rpc_resps.get(1, {}).get("result", {}).get("serverInfo", {}).get("name") == "lab-ops-dashboard"
        tools_list = rpc_resps.get(2, {}).get("result", {}).get("tools", [])
        open_tool = next((t for t in tools_list if t.get("name") == "open_dashboard"), {})
        eps = open_tool.get("_meta", {}).get("com.google.antigravity/ui", {}).get("entrypoints", [])
        ep_types = {e.get("type") for e in eps if isinstance(e, dict)}
        case(
            "MCP 暴露只读 open_dashboard 及侧边栏/全页入口",
            mcp_proc.returncode == 0
            and init_ok
            and open_tool.get("annotations", {}).get("readOnlyHint") is True
            and open_tool.get("_meta", {}).get("ui", {}).get("resourceUri") == "ui://lab-ops/dashboard.html"
            and {"aux_pane", "global"} <= ep_types,
            f"rc={mcp_proc.returncode} ep={ep_types}",
        )

        # 2. resources/read 返回离线单文件 HTML
        res_contents = rpc_resps.get(3, {}).get("result", {}).get("contents", [])
        html_doc = res_contents[0].get("text", "") if res_contents else ""
        http_scheme = "http" + "://"
        https_scheme = "https" + "://"
        case(
            "MCP resources/read 返回离线单文件看板（零外链）",
            bool(res_contents)
            and res_contents[0].get("mimeType") == "text/html;profile=mcp-app"
            and "ui/initialize" in html_doc
            and http_scheme not in html_doc
            and https_scheme not in html_doc,
            f"len={len(html_doc)}",
        )

        # 3. tools/call open_dashboard 返回五套记录快照 + Markdown 优雅降级摘要
        call_res = rpc_resps.get(4, {}).get("result", {})
        sc = call_res.get("structuredContent", {})
        md_fallback = (call_res.get("content") or [{}])[0].get("text", "")
        case(
            "MCP open_dashboard 聚合五模块只读快照与非 UI 降级摘要",
            sc.get("configured") is True
            and sc.get("counts", {}).get("protocols") == 1
            and all(k in sc for k in ("people", "projects", "ideas", "equipment", "protocols"))
            and "组内标准 **1** 份" in md_fallback,
            md_fallback[:400],
        )

        # 4. 无配置时优雅返回引导状态 + preflight 拦截看板外链 CDN
        unconf_sc = rpc_resps.get(5, {}).get("result", {}).get("structuredContent", {})
        if pjson.exists():
            pdata.pop("unexpectedField", None)
            pjson.write_text(json.dumps(pdata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        dash_copy = staged_plugin / "mcp" / "dashboard.html"
        rc_cdn = 0
        out_cdn = ""
        if dash_copy.exists():
            fake_cdn = https_scheme + "cdn.example.invalid/sdk.js"
            dash_copy.write_text(dash_copy.read_text(encoding="utf-8") + f"\n<!-- {fake_cdn} -->\n", encoding="utf-8")
            rc_cdn, out_cdn = run_test_tool(
                "preflight.py", "--variant", "public", "--target", "plugin-dist", "--root", str(staged_plugin)
            )
        case(
            "MCP 无配置优雅引导且 preflight 拦截看板外链 URL",
            unconf_sc.get("configured") is False and rc_cdn == 1 and "离线自包含" in out_cdn,
            f"unconf={unconf_sc.get('configured')} rc_cdn={rc_cdn}\n{out_cdn[-400:]}",
        )

        # 5. lab_protocol migrate：预览不改文件，--apply 转成四列表格且 check 零警告
        mig_std = tmp / "migrate_std"
        mig_dir = mig_std / "示例分类" / "02-协议-旧式变更示例"
        mig_file = mig_dir / "02-协议-旧式变更示例.md"
        legacy_proto_text = (
            "# 旧式变更示例 Protocol\n\n"
            "**Legacy Changelog Example Protocol**\n\n"
            "| 字段 | 内容 |\n"
            "| --- | --- |\n"
            "| 版本 | v1.1 |\n"
            "| 日期 | 2026-12-20 |\n"
            "| 文件状态 | 现行版 |\n"
            "| 维护位置 | `protocols/示例分类/02-协议-旧式变更示例/` |\n"
            "| 适用范围 | 演示测试 |\n"
            "| 关联示例 | 无 |\n"
            "| 一句话标准 | **示例标准。** |\n\n"
            "> 使用方式：仅供测试。\n\n"
            "## 1. 目的与适用范围\n\n示例内容。\n\n"
            "## 4. 标准流程\n\n示例步骤。\n\n"
            "## 6. 质量检查清单\n\n- [ ] 检查项。\n\n"
            "## 7. 常见错误\n\n示例错误。\n\n"
            "## 变更记录\n\n"
            "- **2026-12-10** v1：初稿。为什么：首次整理\n"
            "- **2026-12-20** v1.1：补充判据。原因：复盘讨论\n"
        )
        write(mig_file, legacy_proto_text)
        rc_prev, out_prev = run_protocol("migrate", "--standards-dir", str(mig_std), str(mig_file))
        unchanged = mig_file.read_text(encoding="utf-8") == legacy_proto_text
        rc_app, out_app = run_protocol("migrate", "--standards-dir", str(mig_std), str(mig_file), "--apply")
        migrated_text = mig_file.read_text(encoding="utf-8")
        rc_mchk, out_mchk = run_protocol("check", "--standards-dir", str(mig_std), str(mig_file))
        case(
            "lab_protocol migrate 预览不改文件，--apply 转成四列表格且 check 零警告",
            rc_prev == 0
            and unchanged
            and "预览" in out_prev
            and rc_app == 0
            and "| 版本 | 日期 | 改了什么 | 为什么 |" in migrated_text
            and "| v1 | 2026-12-10 | 初稿 | 首次整理 |" in migrated_text
            and "| v1.1 | 2026-12-20 | 补充判据 | 复盘讨论 |" in migrated_text
            and rc_mchk == 0
            and "旧式写法" not in out_mchk,
            f"prev={rc_prev} unchanged={unchanged} app={rc_app} chk={rc_mchk}\n{out_prev}\n{out_mchk}",
        )

        # 6. MCP open_dashboard 返回结构化 tips（含 module/prompt/file_uri）
        tips_lab = tmp / "tips_lab"
        shutil.copytree(base, tips_lab)
        tips_proto = tips_lab / "protocols" / "示例分类" / "02-协议-旧式变更示例" / "02-协议-旧式变更示例.md"
        write(tips_proto, legacy_proto_text)
        tips_rpc = [
            json.dumps({
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "open_dashboard", "arguments": {"config_path": str(tips_lab)}},
            })
        ]
        tips_proc = subprocess.run(
            [PY, str(mcp_script)],
            input="\n".join(tips_rpc) + "\n",
            cwd=str(empty_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        tips_resp = json.loads((tips_proc.stdout or "{}").splitlines()[0]) if (tips_proc.stdout or "").strip() else {}
        tips_res = tips_resp.get("result", {})
        tips_sc = tips_res.get("structuredContent", {})
        tips_list = tips_sc.get("tips", [])
        tips_md = (tips_res.get("content") or [{}])[0].get("text", "")
        legacy_tip = next((t for t in tips_list if isinstance(t, dict) and "旧式写法" in t.get("text", "")), None)
        tips_proto_rows = tips_sc.get("protocols", {}).get("rows", [])
        first_warn_item = (tips_proto_rows[0].get("warning_items") or [{}])[0] if tips_proto_rows else {}
        case(
            "MCP open_dashboard 返回结构化 tips（含 module/prompt/file_uri）",
            tips_proc.returncode == 0
            and legacy_tip is not None
            and legacy_tip.get("module") == "protocols"
            and "migrate" in legacy_tip.get("prompt", "")
            and bool(legacy_tip.get("location"))
            and bool(legacy_tip.get("how_to"))
            and str(legacy_tip.get("file_uri", "")).startswith("file://")
            and bool(first_warn_item.get("location"))
            and bool(first_warn_item.get("how_to"))
            and "- [protocols]" in tips_md,
            f"rc={tips_proc.returncode} tip={legacy_tip}\nwarn_item={first_warn_item}\n{tips_md[:400]}",
        )

        # 7. 协议系列：series new 自动收录现有 Protocol，check 检测未登记(warn)与幽灵引用(ERROR)
        ser_std = tmp / "series_std"
        ser_std.mkdir(parents=True, exist_ok=True)
        run_protocol("new", "--standards-dir", str(ser_std), "--category", "论文写作",
                     "--name", "02-协议-摘要写作", "--title", "摘要写作 Protocol", "--date", "2026-12-10")
        run_protocol("new", "--standards-dir", str(ser_std), "--category", "论文写作",
                     "--name", "02-协议-引言框架", "--title", "引言框架 Protocol", "--date", "2026-12-11")
        rc_snew, out_snew = run_protocol(
            "series", "new", "--standards-dir", str(ser_std),
            "--name", "论文写作", "--title", "论文写作系列总纲",
            "--one-line", "从构思到投稿的通用写作规范", "--date", "2026-12-12",
        )
        ser_doc = ser_std / "论文写作" / "00-说明-论文写作.md"
        doc_text = ser_doc.read_text(encoding="utf-8") if ser_doc.exists() else ""
        # 新增一份未登记 Protocol → warn (rc 0)
        run_protocol("new", "--standards-dir", str(ser_std), "--category", "论文写作",
                     "--name", "02-协议-投稿返修", "--title", "投稿返修 Protocol", "--date", "2026-12-13")
        rc_sunlist, out_sunlist = run_protocol("check", "--standards-dir", str(ser_std))
        # 追加一行不存在的幽灵引用 → ERROR (rc 1)
        ser_doc.write_text(
            doc_text.replace(
                "| 2 |",
                "| 9 | 幽灵项 | `02-协议-并不存在` | v1 | — |\n| 2 |",
                1,
            ),
            encoding="utf-8",
        )
        rc_sghost, out_sghost = run_protocol("check", "--standards-dir", str(ser_std))
        case(
            "series new 生成系列说明并自动收录已有 Protocol，check 检测未登记与幽灵引用",
            rc_snew == 0
            and ser_doc.exists()
            and "02-协议-摘要写作" in doc_text
            and "02-协议-引言框架" in doc_text
            and rc_sunlist == 0
            and "尚未登记：02-协议-投稿返修" in out_sunlist
            and rc_sghost == 1
            and "02-协议-并不存在" in out_sghost,
            f"snew={rc_snew} unlist={rc_sunlist} ghost={rc_sghost}\n{out_sunlist}\n{out_sghost}",
        )

        # 8. 系列内按说明表、文件内序号与编号前缀排序，且 ≥2 份缺说明文档仅非阻塞提示
        ord_std = tmp / "order_std"
        ord_std.mkdir(parents=True, exist_ok=True)
        run_protocol("new", "--standards-dir", str(ord_std), "--category", "数据规范",
                     "--name", "02-协议-02-归档规则", "--title", "归档规则 Protocol", "--date", "2026-12-10")
        run_protocol("new", "--standards-dir", str(ord_std), "--category", "数据规范",
                     "--name", "02-协议-01-命名规则", "--title", "命名规则 Protocol", "--date", "2026-12-10")
        run_protocol("new", "--standards-dir", str(ord_std), "--category", "数据规范",
                     "--name", "02-协议-总览索引", "--title", "总览索引 Protocol", "--order", "0", "--date", "2026-12-10")
        rc_ochk, out_ochk = run_protocol("check", "--standards-dir", str(ord_std))
        rc_olist, out_olist = run_protocol("list", "--standards-dir", str(ord_std))
        pos_meta = out_olist.find("02-协议-总览索引")
        pos_01 = out_olist.find("02-协议-01-命名规则")
        pos_02 = out_olist.find("02-协议-02-归档规则")
        case(
            "系列内按说明表、文件内序号与编号前缀排序，且 ≥2 份缺说明文档仅非阻塞提示",
            rc_ochk == 0
            and "建议新建系列说明文档" in out_ochk
            and rc_olist == 0
            and 0 <= pos_meta < pos_01 < pos_02,
            f"ochk={rc_ochk} pos=({pos_meta},{pos_01},{pos_02})\n{out_ochk}\n{out_olist}",
        )

        # 9. MCP open_dashboard 按系列聚合组内标准并输出系列元数据与排序
        ser_lab = tmp / "ser_lab"
        shutil.copytree(base, ser_lab)
        ser_cfg = str(ser_lab / "lab.config.json")
        run_protocol("new", "--config", ser_cfg, "--category", "论文写作",
                     "--name", "02-协议-初稿结构", "--title", "初稿结构 Protocol", "--date", "2026-12-10")
        run_protocol("new", "--config", ser_cfg, "--category", "论文写作",
                     "--name", "02-协议-摘要定稿", "--title", "摘要定稿 Protocol", "--date", "2026-12-11")
        run_protocol("series", "new", "--config", ser_cfg, "--name", "论文写作",
                     "--title", "论文写作系列", "--one-line", "统一论文撰写流程", "--date", "2026-12-12")
        run_protocol("new", "--config", ser_cfg, "--name", "02-协议-独立示例",
                     "--title", "独立示例 Protocol", "--date", "2026-12-12")
        ser_rpc = [
            json.dumps({
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "open_dashboard", "arguments": {"config_path": str(ser_lab)}},
            })
        ]
        ser_proc = subprocess.run(
            [PY, str(mcp_script)],
            input="\n".join(ser_rpc) + "\n",
            cwd=str(empty_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        ser_resp = json.loads((ser_proc.stdout or "{}").splitlines()[0]) if (ser_proc.stdout or "").strip() else {}
        ser_sc = ser_resp.get("result", {}).get("structuredContent", {})
        ser_proto = ser_sc.get("protocols", {})
        ser_items = ser_proto.get("series", [])
        ser_md = (ser_resp.get("result", {}).get("content") or [{}])[0].get("text", "")
        case(
            "MCP open_dashboard 按系列聚合组内标准并输出系列元数据与排序",
            ser_proc.returncode == 0
            and ser_sc.get("counts", {}).get("protocol_series") == 1
            and ser_sc.get("counts", {}).get("protocol_standalone") == 1
            and len(ser_items) == 1
            and ser_items[0].get("has_doc") is True
            and ser_items[0].get("name") == "论文写作"
            and len(ser_items[0].get("rows", [])) == 2
            and ser_items[0]["rows"][0].get("order_label") == "#1"
            and "1 个系列" in ser_md,
            f"counts={ser_sc.get('counts')} series={len(ser_items)}\n{ser_md[:400]}",
        )

        # 10. pack_dist --sync-skill-branch 在隔离 git 仓同步扁平 skill 分支并通过 skill-dist 体检
        import stat
        import tempfile as _tf

        def _force_rm(func, path, _exc):
            try:
                os.chmod(path, stat.S_IWRITE)
                func(path)
            except OSError:
                pass

        with _tf.TemporaryDirectory(prefix="lab-ops-sb-smoke-") as _sb_root:
            sb_base = Path(_sb_root)
            sb_repo = sb_base / "skill_branch_repo"
            sb_out = sb_base / "skill_branch_out"
            sb_extract = sb_base / "skill_branch_extract"
            shutil.copytree(
                REPO,
                sb_repo,
                ignore=shutil.ignore_patterns(".git", ".agents", ".agent", "dist", ".lab-ops-smoke*", "__pycache__", "*.pyc"),
            )
            git_init_ok = subprocess.run(["git", "init", "-b", "main"], cwd=str(sb_repo), capture_output=True).returncode == 0
            if not git_init_ok:
                subprocess.run(["git", "init"], cwd=str(sb_repo), capture_output=True, check=False)
            subprocess.run(["git", "config", "user.name", "Smoke Test"], cwd=str(sb_repo), capture_output=True, check=False)
            smoke_git_email = "smoke" + "@" + "example.invalid"
            subprocess.run(["git", "config", "user.email", smoke_git_email], cwd=str(sb_repo), capture_output=True, check=False)
            subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=str(sb_repo), capture_output=True, check=False)
            subprocess.run(["git", "add", "."], cwd=str(sb_repo), capture_output=True, check=False)
            sb_commit = subprocess.run(["git", "commit", "-m", "init"], cwd=str(sb_repo), capture_output=True)
            sb_pack = subprocess.run(
                [PY, str(REPO / "tests" / "pack_dist.py"), "--source", str(sb_repo),
                 "--format", "skill", "--out", str(sb_out), "--sync-skill-branch"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            sb_ls = subprocess.run(
                ["git", "-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", "skill"],
                cwd=str(sb_repo),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            sb_files = {line.strip() for line in (sb_ls.stdout or "").splitlines() if line.strip()}
            sb_extract.mkdir(parents=True, exist_ok=True)
            sb_tar = sb_base / "skill_branch.tar"
            sb_arch = subprocess.run(
                ["git", "archive", "--format=tar", "-o", str(sb_tar), "skill"],
                cwd=str(sb_repo),
                capture_output=True,
            )
            if sb_arch.returncode == 0 and sb_tar.exists():
                import tarfile
                with tarfile.open(sb_tar, "r") as tf:
                    tf.extractall(sb_extract)
            sb_pref = subprocess.run(
                [PY, str(REPO / "tests" / "preflight.py"), "--variant", "public",
                 "--target", "skill-dist", "--root", str(sb_extract)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            sys.path.insert(0, str(REPO / "tests"))
            import preflight as _preflight_mod
            sb_expected = set(_preflight_mod.SKILL_DIST_FILES)
            shutil.rmtree(sb_repo / ".git", onerror=_force_rm)
            case(
                "pack_dist --sync-skill-branch 同步精确扁平 skill 分支并通过 skill-dist 体检",
                sb_commit.returncode == 0
                and sb_pack.returncode == 0
                and sb_ls.returncode == 0
                and sb_files == sb_expected
                and sb_arch.returncode == 0
                and sb_pref.returncode == 0,
                f"commit={sb_commit.returncode} pack={sb_pack.returncode} ls={sb_ls.returncode} "
                f"diff={sorted(sb_files ^ sb_expected)} pref={sb_pref.returncode}\n"
                f"{sb_pack.stdout}\n{sb_pref.stdout}",
            )

        # ---------------- L3 Bilingual / English full lifecycle ----------------
        en_lab = tmp / "en_lab"
        rc_en_init, out_en_init = run("lab_init.py", "--root", str(en_lab), "--lang", "en", "--collab", "file")
        en_cfg = str(en_lab / "lab.config.json")
        rc_en_chk0, out_en_chk0 = run("lab_check.py", "--config", en_cfg)
        en_cfg_json = json.loads((en_lab / "lab.config.json").read_text(encoding="utf-8")) if (en_lab / "lab.config.json").exists() else {}
        case(
            "English lab_init --lang en builds skeleton and passes lab_check",
            rc_en_init == 0
            and en_cfg_json.get("language") == "en"
            and (en_lab / "projects" / "_template" / "00-proposal.md").exists()
            and (en_lab / "protocols").is_dir()
            and rc_en_chk0 == 0
            and "No issues found." in out_en_chk0
            and "Group Protocols 0" in out_en_chk0,
            f"init={rc_en_init} chk={rc_en_chk0}\n{out_en_init}\n{out_en_chk0}",
        )

        # Populate English members, project, equipment due, then check/audit/guard/archive
        write(
            en_lab / "people" / "TEAM.md",
            "# Lab Member Roster\n\nLast Updated: 2026-12-31\n\n## Roster\n\n"
            "| Name | Romanized | Initials | Surname | Role | Enrolled | Program | Year (2026-12) | Expected Grad |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| Alice Carter | Alice Carter | AC | Carter | Master's | 2026-09 | — | M1 | 2029-06 |\n"
            "| Bob Lin | Bob Lin | BL | Lin | PhD | 2025-09 | — | PhD 2 | 2029-06 |\n"
            "\n## Change Log\n\n- 2026-12-31 Added demo members.\n",
        )
        run("lab_init.py", "--new-project", "alice/sleep-spindles", "--config", en_cfg)
        write(
            en_lab / "projects" / "INDEX.md",
            "# Project Index\n\nLast Updated: 2026-12-31\n\n## Active Projects\n\n"
            "| Lead | Project | Folder | Status | Summary | Last Updated |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| alice | Sleep Spindles | alice/sleep-spindles | Experiments | Closed-loop demo | 2026-12-20 |\n"
            "\n## Completed Projects\n\n"
            "| Lead | Project | Completed | Outputs | Folder |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| — | (None) | — | — | — |\n"
            "\n## Change Log\n\n- 2026-12-31 Updated index.\n",
        )
        write(
            en_lab / "equipment" / "EQUIPMENT.md",
            "# Equipment Ledger\n\nLast Updated: 2026-12-31\n\n## Ledger\n\n"
            "| ID | Name | Category | Model / Config | Location | Owner | Status | Purchased | Warranty Until | Asset ID | Next Calibration | Last Calibration | Notes |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| EQ-01 | Confocal Microscope | Imaging | Demo | Rm 101 | Alice | In Use | 2023-01 | 2026-01 | A1 | 2026-11 | 2025-11 | — |\n"
            "\n## Change Log\n\n- 2026-12-31 Added confocal.\n",
        )
        rc_en_rost, out_en_rost = run("roster.py", "--config", en_cfg, "--as-of", "2026-12")
        rc_en_chk1, out_en_chk1 = run("lab_check.py", "--config", en_cfg, "--as-of", "2026-12")
        rc_en_eq, out_en_eq = run("lab_equip.py", "--name", "Confocal Microscope", "--lang", "en", "--base", "2026-03")
        rc_en_g_prop, _ = run("lab_guard.py", "--config", en_cfg, "--path", "projects/alice/sleep-spindles/00-proposal.md")
        rc_en_g_rec, _ = run("lab_guard.py", "--config", en_cfg, "--path", "projects/alice/sleep-spindles/01-record.md")
        rc_en_g_gp, _ = run("lab_guard.py", "--config", en_cfg, "--path", "protocols/02-protocol-demo/02-protocol-demo.md")
        rc_en_arch, out_en_arch = run(
            "lab_archive.py", "--config", en_cfg, "--project", "alice/sleep-spindles",
            "--date", "2026-12", "--output", "1 preprint", "--apply",
        )
        case(
            "English roster/check/equip/guard/archive full workflow",
            rc_en_rost == 0 and "M1" in out_en_rost and "PhD 2" in out_en_rost
            and rc_en_chk1 == 1 and "Periodic actions due:" in out_en_chk1
            and rc_en_eq == 0 and "Next Calibration" in out_en_eq and "2027-03" in out_en_eq
            and rc_en_g_prop == 1 and rc_en_g_rec == 0 and rc_en_g_gp == 1
            and rc_en_arch == 0 and "Archived and index updated." in out_en_arch
            and (en_lab / "projects" / "_archive" / "alice-sleep-spindles").is_dir(),
            f"rost={rc_en_rost} chk={rc_en_chk1} eq={rc_en_eq} g=({rc_en_g_prop},{rc_en_g_rec},{rc_en_g_gp}) arch={rc_en_arch}\n"
            f"{out_en_rost}\n{out_en_chk1}\n{out_en_eq}\n{out_en_arch}",
        )

        # English lab_protocol lifecycle: new, revise, series new, check, list, migrate
        rc_ep_new, _ = run_protocol(
            "new", "--config", en_cfg, "--category", "writing",
            "--name", "abstract", "--title", "Abstract Drafting", "--date", "2026-12-10",
        )
        en_proto_file = en_lab / "protocols" / "writing" / "02-protocol-abstract" / "02-protocol-abstract.md"
        rc_ep_rev, _ = run_protocol(
            "revise", "--config", en_cfg, str(en_proto_file),
            "--level", "minor", "--change", "Tighten word count", "--why", "Journal limit", "--date", "2026-12-20",
        )
        rc_ep_ser, _ = run_protocol(
            "series", "new", "--config", en_cfg, "--name", "writing",
            "--title", "Paper Writing Series", "--date", "2026-12-21",
        )
        en_ser_doc = en_lab / "protocols" / "writing" / "00-series-writing.md"
        rc_ep_chk, out_ep_chk = run_protocol("check", "--config", en_cfg)
        rc_ep_list, out_ep_list = run_protocol("list", "--config", en_cfg)
        # Legacy bullet Change Log migration in English
        leg_en = en_lab / "protocols" / "02-protocol-legacy" / "02-protocol-legacy.md"
        write(
            leg_en,
            "# Legacy Protocol\n\n**Legacy demo**\n\n"
            "| Field | Value |\n| --- | --- |\n"
            "| Version | v1 |\n| Date | 2026-12-15 |\n| Status | Active |\n"
            "| Location | `protocols/02-protocol-legacy/` |\n| Scope | Demo |\n"
            "| Example | None |\n| One-Line Standard | **Keep it clear.** |\n\n"
            "## 1. Purpose & Scope\n\nDemo.\n\n"
            "## 4. Standard Procedure\n\nSteps.\n\n"
            "## 6. Quality Checklist\n\n- [ ] OK\n\n"
            "## 7. Common Pitfalls\n\nNone.\n\n"
            "## Change Log\n\n"
            "- **2026-12-15** v1: Initial draft. Rationale: First version\n",
        )
        rc_ep_mig, out_ep_mig = run_protocol("migrate", "--config", en_cfg, str(leg_en), "--apply")
        leg_en_text = leg_en.read_text(encoding="utf-8")
        case(
            "English lab_protocol new/revise/series/check/list/migrate lifecycle",
            rc_ep_new == 0 and en_proto_file.exists()
            and rc_ep_rev == 0 and (en_proto_file.parent / "archive" / "02-protocol-abstract-2026-12-10-v1.md").exists()
            and rc_ep_ser == 0 and en_ser_doc.exists()
            and rc_ep_chk == 0 and "0 error(s)." in out_ep_chk
            and rc_ep_list == 0 and "Series: writing" in out_ep_list
            and rc_ep_mig == 0 and "| Version | Date | Changes | Rationale |" in leg_en_text
            and "First version" in leg_en_text,
            f"new={rc_ep_new} rev={rc_ep_rev} ser={rc_ep_ser} chk={rc_ep_chk} mig={rc_ep_mig}\n{out_ep_chk}\n{out_ep_list}\n{out_ep_mig}",
        )

        # Legacy v1.x config without 'language' field still defaults to 'zh'
        legacy_cfg_lab = tmp / "legacy_lang_lab"
        shutil.copytree(base, legacy_cfg_lab)
        lcfg_path = legacy_cfg_lab / "lab.config.json"
        lcfg_data = json.loads(lcfg_path.read_text(encoding="utf-8"))
        lcfg_data.pop("language", None)
        lcfg_path.write_text(json.dumps(lcfg_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        rc_leg_chk, out_leg_chk = run("lab_check.py", "--config", str(lcfg_path))
        case(
            "Legacy v1.x config without language field defaults cleanly to zh",
            rc_leg_chk == 0 and "实验室体检" in out_leg_chk and "没有发现问题" in out_leg_chk,
            f"rc={rc_leg_chk}\n{out_leg_chk}",
        )

        # ---------------- L1 Bilingual MCP Dashboard ----------------
        bi_en_rpc = [
            json.dumps({
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {"name": "open_dashboard", "arguments": {"config_path": str(en_lab)}},
            })
        ]
        bi_en_proc = subprocess.run(
            [PY, str(mcp_script)],
            input="\n".join(bi_en_rpc) + "\n",
            cwd=str(empty_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        bi_en_resp = json.loads((bi_en_proc.stdout or "{}").splitlines()[0]) if (bi_en_proc.stdout or "").strip() else {}
        bi_en_res = bi_en_resp.get("result", {})
        bi_en_sc = bi_en_res.get("structuredContent", {})
        bi_en_md = (bi_en_res.get("content") or [{}])[0].get("text", "")
        case(
            "MCP open_dashboard follows English lab language cleanly",
            bi_en_proc.returncode == 0
            and bi_en_sc.get("ui_lang") == "en"
            and bi_en_sc.get("meta", {}).get("language") == "en"
            and "Lab Ops Read-Only Snapshot" in bi_en_md
            and "Five Record Books" in bi_en_md
            and "Periodic actions due:" in bi_en_md
            and bi_en_sc.get("counts", {}).get("protocol_series") == 1,
            f"ui_lang={bi_en_sc.get('ui_lang')}\n{bi_en_md[:500]}",
        )

        # Cross-language override via refresh_dashboard(lang=...)
        bi_ovr_rpc = [
            json.dumps({
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "refresh_dashboard", "arguments": {"config_path": str(en_lab), "lang": "zh"}},
            }),
            json.dumps({
                "jsonrpc": "2.0",
                "id": 12,
                "method": "tools/call",
                "params": {"name": "refresh_dashboard", "arguments": {"config_path": str(base), "lang": "en"}},
            }),
        ]
        bi_ovr_proc = subprocess.run(
            [PY, str(mcp_script)],
            input="\n".join(bi_ovr_rpc) + "\n",
            cwd=str(empty_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        ovr_lines = [json.loads(line) for line in (bi_ovr_proc.stdout or "").splitlines() if line.strip()]
        zh_ovr = ovr_lines[0].get("result", {}) if len(ovr_lines) > 0 else {}
        en_ovr = ovr_lines[1].get("result", {}) if len(ovr_lines) > 1 else {}
        zh_ovr_md = (zh_ovr.get("content") or [{}])[0].get("text", "")
        en_ovr_md = (en_ovr.get("content") or [{}])[0].get("text", "")
        case(
            "MCP refresh_dashboard honors explicit lang override (en->zh and zh->en)",
            bi_ovr_proc.returncode == 0
            and zh_ovr.get("structuredContent", {}).get("ui_lang") == "zh"
            and "实验室只读快照" in zh_ovr_md
            and en_ovr.get("structuredContent", {}).get("ui_lang") == "en"
            and "Lab Ops Read-Only Snapshot" in en_ovr_md,
            f"zh_lang={zh_ovr.get('structuredContent', {}).get('ui_lang')} en_lang={en_ovr.get('structuredContent', {}).get('ui_lang')}\n"
            f"{zh_ovr_md[:200]}\n---\n{en_ovr_md[:200]}",
        )

        # v2.1: --snapshot-json on zh and en labs
        snap_zh_proc = subprocess.run(
            [PY, str(mcp_script), "--snapshot-json", "--config", str(base)],
            cwd=str(empty_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        snap_en_proc = subprocess.run(
            [PY, str(mcp_script), "--snapshot-json", "--config", str(en_lab)],
            cwd=str(empty_cwd),
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        snap_zh = json.loads(snap_zh_proc.stdout) if snap_zh_proc.returncode == 0 and snap_zh_proc.stdout.strip() else {}
        snap_en = json.loads(snap_en_proc.stdout) if snap_en_proc.returncode == 0 and snap_en_proc.stdout.strip() else {}
        case(
            "lab_ops_mcp --snapshot-json returns bilingual five-module snapshots",
            snap_zh_proc.returncode == 0
            and snap_en_proc.returncode == 0
            and snap_zh.get("configured") is True
            and snap_zh.get("ui_lang") == "zh"
            and snap_en.get("configured") is True
            and snap_en.get("ui_lang") == "en",
            f"zh_rc={snap_zh_proc.returncode} zh_lang={snap_zh.get('ui_lang')} en_rc={snap_en_proc.returncode} en_lang={snap_en.get('ui_lang')}",
        )

        # v2.1: --serve --port 0 loopback HTTP viewer (read-only)
        import re as _re
        import urllib.error as _urlerr
        import urllib.request as _urlreq

        srv_proc = subprocess.Popen(
            [PY, str(mcp_script), "--serve", "--port", "0", "--config", str(en_lab)],
            cwd=str(empty_cwd),
            env=clean_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        srv_ok = False
        srv_detail = ""
        try:
            startup_line = srv_proc.stdout.readline() if srv_proc.stdout else ""
            m_url = _re.search(r"(http://127\.0\.0\.1:\d+/)", startup_line)
            if not m_url:
                srv_detail = f"No bound URL in startup output: {startup_line!r}"
            else:
                base_url = m_url.group(1).rstrip("/")
                opener = _urlreq.build_opener(_urlreq.ProxyHandler({}))
                with opener.open(f"{base_url}/", timeout=5) as r_html:
                    html_status = r_html.status
                    html_body = r_html.read().decode("utf-8", "replace")
                with opener.open(f"{base_url}/api/lab-ops/health", timeout=5) as r_h:
                    health_json = json.loads(r_h.read().decode("utf-8"))
                with opener.open(f"{base_url}/api/lab-ops/snapshot", timeout=5) as r_s:
                    snap_http = json.loads(r_s.read().decode("utf-8"))
                post_status = 0
                try:
                    req_post = _urlreq.Request(f"{base_url}/api/lab-ops/snapshot", method="POST")
                    with opener.open(req_post, timeout=5) as r_p:
                        post_status = r_p.status
                except _urlerr.HTTPError as he:
                    post_status = he.code
                srv_ok = (
                    html_status == 200
                    and "/api/lab-ops/snapshot" in html_body
                    and health_json.get("ok") is True
                    and health_json.get("read_only") is True
                    and snap_http.get("configured") is True
                    and snap_http.get("ui_lang") == "en"
                    and post_status == 405
                )
                srv_detail = f"html={html_status} health={health_json} ui_lang={snap_http.get('ui_lang')} post={post_status}"
        except Exception as exc:
            srv_detail = str(exc)
        finally:
            srv_proc.terminate()
            try:
                srv_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                srv_proc.kill()
        case("lab_ops_mcp --serve loopback viewer serves HTML/JSON and rejects POST with 405", srv_ok, srv_detail)

        # v2.1: dashboard.html offline + dual-transport contract
        dash_text = (REPO / "mcp" / "dashboard.html").read_text(encoding="utf-8")
        dash_ext_urls = _re.findall(r"https?://[^\s\"'<>]+", dash_text)
        case(
            "dashboard.html is 100% offline and supports both MCP Apps and HTTP transports",
            not dash_ext_urls
            and "/api/lab-ops/snapshot" in dash_text
            and "lab-ops:prompt" in dash_text
            and "ui/initialize" in dash_text
            and "IS_HTTP_MODE" in dash_text,
            f"ext_urls={dash_ext_urls[:3]}",
        )

        # v2.1: Codex, WorkBuddy, and DSH platform adapter manifests match CITATION.cff version
        cff_text = (REPO / "CITATION.cff").read_text(encoding="utf-8")
        m_cver = _re.search(r"^version:\s*([^\s#]+)", cff_text, _re.M)
        cver = m_cver.group(1).strip().strip("\"'") if m_cver else ""
        codex_m = json.loads((REPO / "platforms" / "codex" / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        codex_mcp = json.loads((REPO / "platforms" / "codex" / ".mcp.json").read_text(encoding="utf-8"))
        wb_m = json.loads((REPO / "platforms" / "workbuddy" / ".codebuddy-plugin" / "plugin.json").read_text(encoding="utf-8"))
        wb_mcp = json.loads((REPO / "platforms" / "workbuddy" / ".mcp.json").read_text(encoding="utf-8"))
        dsh_pkg = json.loads((REPO / "platforms" / "dsh" / "package.json").read_text(encoding="utf-8"))
        ver_ok = all(
            isinstance(v, str) and (v == cver or v.startswith(cver + "."))
            for v in (codex_m.get("version"), wb_m.get("version"), dsh_pkg.get("version"))
        )
        case(
            "Codex, WorkBuddy, and DSH adapter manifests match version and stay local-only",
            ver_ok
            and codex_m.get("mcpServers") == "./.mcp.json"
            and wb_m.get("mcpServers") == "./.mcp.json"
            and not dsh_pkg.get("dependencies")
            and "mcpServers" in codex_mcp
            and "mcpServers" in wb_mcp,
            f"cver={cver} codex={codex_m.get('version')} wb={wb_m.get('version')} dsh={dsh_pkg.get('version')}",
        )

        # v2.1: DSH Node ESM syntax check + mock Cordis route test (if node is available)
        node_bin = shutil.which("node")
        if node_bin:
            dsh_idx = REPO / "platforms" / "dsh" / "lib" / "index.js"
            dsh_cli = REPO / "platforms" / "dsh" / "lib" / "client.js"
            chk_idx = subprocess.run([node_bin, "--check", str(dsh_idx)], capture_output=True, text=True, encoding="utf-8", errors="replace")
            chk_cli = subprocess.run([node_bin, "--check", str(dsh_cli)], capture_output=True, text=True, encoding="utf-8", errors="replace")
            mock_js = (
                "import { pathToFileURL } from 'node:url';\n"
                f"const mod = await import(pathToFileURL({json.dumps(str(dsh_idx))}).href);\n"
                "const routes = new Map();\n"
                "const mockWebServer = { register(r) { routes.set(r.path, r); return () => routes.delete(r.path); } };\n"
                "const mockCtx = { inject(deps, fn) { if (deps.includes('webServer')) fn({ webServer: mockWebServer, effect(cb) { cb(); } }); } };\n"
                "mod.apply(mockCtx);\n"
                "const invoke = async (path, url, method = 'GET') => {\n"
                "  const r = routes.get(path);\n"
                "  if (!r) throw new Error('missing route: ' + path);\n"
                "  let status = 0; let headers = {}; let chunks = [];\n"
                "  const req = { method, url, socket: { remoteAddress: '127.0.0.1' } };\n"
                "  const res = { writeHead(s, h) { status = s; headers = h; }, end(b) { chunks.push(Buffer.isBuffer(b) ? b : Buffer.from(b)); } };\n"
                "  await r.handler(req, res);\n"
                "  return { status, headers, body: Buffer.concat(chunks).toString('utf8') };\n"
                "};\n"
                "const htmlRes = await invoke('/api/lab-ops/dashboard.html', '/api/lab-ops/dashboard.html');\n"
                f"const q = '/api/lab-ops/snapshot?config_path=' + encodeURIComponent({json.dumps(str(en_lab))});\n"
                "const snapRes = await invoke('/api/lab-ops/snapshot', q);\n"
                "const postRes = await invoke('/api/lab-ops/snapshot', q, 'POST');\n"
                "console.log(JSON.stringify({ htmlStatus: htmlRes.status, hasApi: htmlRes.body.includes('/api/lab-ops/snapshot'), snapStatus: snapRes.status, snap: JSON.parse(snapRes.body), postStatus: postRes.status }));\n"
            )
            env_node = dict(clean_env)
            env_node["LAB_OPS_PYTHON"] = PY
            mock_proc = subprocess.run(
                [node_bin, "--input-type=module", "-e", mock_js],
                env=env_node,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            mock_out = json.loads(mock_proc.stdout.strip().splitlines()[-1]) if mock_proc.returncode == 0 and mock_proc.stdout.strip() else {}
            case(
                "DSH Cordis adapter passes node --check and serves live dashboard/snapshot routes",
                chk_idx.returncode == 0
                and chk_cli.returncode == 0
                and mock_proc.returncode == 0
                and mock_out.get("htmlStatus") == 200
                and mock_out.get("hasApi") is True
                and mock_out.get("snapStatus") == 200
                and mock_out.get("snap", {}).get("configured") is True
                and mock_out.get("snap", {}).get("ui_lang") == "en"
                and mock_out.get("postStatus") == 405,
                f"idx={chk_idx.returncode} cli={chk_cli.returncode} mock={mock_proc.returncode} {mock_proc.stderr[:300]} {mock_out.get('htmlStatus')}",
            )

        # v2.1: pack_dist.py --format all builds & verifies all 5 minimal allowlist zips
        pack_dir = tmp / "dist-all"
        rc_pack, out_pack = run_test_tool("pack_dist.py", "--source", str(clean_repo), "--format", "all", "--out", str(pack_dir))
        zips = sorted(p.name for p in pack_dir.glob("*.zip")) if pack_dir.exists() else []
        expected_suffixes = (
            "-skill.zip",
            "-google-plugin.zip",
            "-codex-plugin.zip",
            "-workbuddy-plugin.zip",
            "-dsh-plugin.zip",
        )
        case(
            "pack_dist.py --format all builds and preflight-verifies all 5 minimal zips",
            rc_pack == 0 and len(zips) == 5 and all(any(z.endswith(s) for z in zips) for s in expected_suffixes),
            f"rc={rc_pack} zips={zips}\n{out_pack[-600:]}",
        )

    finally:
        if args.keep:
            print(f"\n保留测试产物：{tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)

    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} 通过")
    if failed:
        print("失败项：" + "、".join(r[0] for r in failed))
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass
    raise SystemExit(main())
