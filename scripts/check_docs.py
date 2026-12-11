"""Fail if documentation contains emojis or absolute local paths."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "SECURITY.md", ROOT / "docs" / "index.md"]
FILES += sorted((ROOT / "docs").rglob("*.md"))
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
LOCAL_PATH = re.compile(r"(/home/|/Users/|[A-Z]:\\\\)")


def main() -> int:
    errors: list[str] = []
    for path in FILES:
        text = path.read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), start=1):
            if EMOJI.search(line):
                errors.append(f"{path.relative_to(ROOT)}:{number}: emoji found")
            if LOCAL_PATH.search(line):
                errors.append(f"{path.relative_to(ROOT)}:{number}: absolute local path found")
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Checked {len(FILES)} documentation files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
