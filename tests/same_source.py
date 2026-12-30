#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同源检查：测试主包与公开版的代码是否完全一致。

这是「测试者无痛过渡」的前提：只有两份代码同源，才能说"你手里已经是正式版"。

允许不同的只有变体专属文件：
  LICENSE / NOTICE.md / BETA-TERMS.md / DISTRIBUTION-BETA.md /
  LICENSE-public.txt / scripts/make_dist.py / INSTALL.md

其余任何文件哈希不同，都说明测试副本与正式版不是同一份代码。

    python tests/same_source.py <beta目录> <public目录>
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

VARIANT_FILES = {
    "LICENSE",
    "NOTICE.md",
    "BETA-TERMS.md",
    "DISTRIBUTION-BETA.md",
    "LICENSE-public.txt",
    "scripts/make_dist.py",
    "skills/lab-ops/scripts/make_dist.py",
    "INSTALL.md",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): digest(p)
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    if len(sys.argv) != 3:
        print("用法：python tests/same_source.py <beta目录> <public目录>")
        return 2

    a, b = tree(Path(sys.argv[1])), tree(Path(sys.argv[2]))
    only_beta = sorted(set(a) - set(b) - VARIANT_FILES)
    only_pub = sorted(set(b) - set(a) - VARIANT_FILES)
    differing = sorted(n for n in set(a) & set(b) if a[n] != b[n] and n not in VARIANT_FILES)

    print(f"测试包文件：{len(a)}   公开版文件：{len(b)}")
    print(f"只在测试包里：{only_beta or '无'}")
    print(f"只在公开版里：{only_pub or '无'}")
    print(f"内容不同：{differing or '无'}")

    if only_beta or only_pub or differing:
        print("\n不同源：除许可与变体文件外还有差异——测试者手里的不是正式版代码。")
        return 1

    print("\n同源：除许可与变体专属文件外，两份代码逐字节一致。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
