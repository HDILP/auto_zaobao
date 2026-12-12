"""写 GitHub Actions 的 step output（本地运行时只打印）。"""

from __future__ import annotations

import os


def set_output(name: str, value: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{name}={value}\n")
    print(f"[OUTPUT] {name}={value}")
