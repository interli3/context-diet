"""Pre-release privacy & sanitization scanner for context-diet.

Scans all text files in the repository for accidental local paths, emails,
and common secret/token patterns. Optional extra terms can be supplied via
`--extra-regex "<pattern>"` without committing private terms into the repo.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SELF_FILE = Path(__file__).resolve()

FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Windows user home path", re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"'`]+", re.IGNORECASE)),
    ("Windows non-system drive path", re.compile(r"[D-Z]:\\[^\s\"'`]+")),
    ("Email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("Possible API key or token", re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|123\.[0-9a-f]{20,})\b")),
]


def main() -> None:
    parser = argparse.ArgumentParser(prog="privacy_audit.py")
    parser.add_argument("--extra-regex", default="", help="Optional runtime regex for private terms")
    args = parser.parse_args()

    patterns = list(FORBIDDEN_PATTERNS)
    if args.extra_regex:
        patterns.append(("Extra blocklist term", re.compile(args.extra_regex)))

    findings: list[str] = []
    scanned = 0
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or path.resolve() == SELF_FILE:
            continue
        if any(part in (".git", "__pycache__", "node_modules") for part in path.parts):
            continue
        try:
            text = path.read_text("utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        rel = path.relative_to(REPO_ROOT)
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pat in patterns:
                if pat.search(line):
                    findings.append(f"{rel}:{lineno} [{label}] {line.strip()[:100]}")

    if findings:
        print("PRIVACY AUDIT FAILED:")
        for item in findings:
            print("  -", item)
        sys.exit(1)

    print(f"PRIVACY AUDIT PASSED: {scanned} files scanned, 0 sensitive hits.")


if __name__ == "__main__":
    main()
