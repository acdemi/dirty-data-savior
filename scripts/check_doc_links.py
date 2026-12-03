"""检查 Markdown 文件中的本地相对链接。"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote


LINK_PATTERN = re.compile(r"!?\[[^\]]*]\((?:<([^>]+)>|([^)\s]+))(?:\s+[^)]*)?\)")


def local_links(path: Path) -> list[str]:
    links: list[str] = []
    for match in LINK_PATTERN.finditer(path.read_text(encoding="utf-8")):
        target = match.group(1) or match.group(2)
        if not target or target.startswith(("#", "/", "http://", "https://", "mailto:")):
            continue
        links.append(unquote(target.split("#", 1)[0].split("?", 1)[0]))
    return links


def main() -> int:
    paths = [Path(arg) for arg in sys.argv[1:]] or [Path("README.md")]
    missing: list[str] = []
    checked = 0

    for document in paths:
        if not document.is_file():
            missing.append(f"{document} (Markdown file not found)")
            continue
        for target in local_links(document):
            checked += 1
            resolved = (document.parent / target).resolve()
            if not resolved.exists():
                missing.append(f"{document}: {target}")

    if missing:
        print(f"FAIL: checked={checked}, missing={len(missing)}")
        for item in missing:
            print(f"  - {item}")
        return 1

    print(f"PASS: checked={checked}, missing=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
