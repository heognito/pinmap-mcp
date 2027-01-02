"""Make the links in README.md absolute, because PyPI shows it on a page of its own.

python3 tools/pypi_readme.py <URL of the repository on GitHub> [<tag or branch>]

It overwrites README.md, so run it only in a throwaway copy, before "uv build". release.yml does this.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def convert(text: str, repository: str, ref: str) -> str:
    def link(match: re.Match[str]) -> str:
        image, label, target = match.groups()
        if re.match(r"https?://|#", target):
            return match[0]
        if target.endswith("/releases/latest"):
            return f"[{label}]({repository}/releases/latest)"
        if not (ROOT / target.partition("#")[0]).exists():
            sys.exit(f"README.md: {target} does not exist")
        return f"{image}[{label}]({repository}/{'raw' if image else 'blob'}/{ref}/{target})"

    # Odd parts are code blocks
    parts = re.split(r"(^```.*?^```)", text, flags=re.MULTILINE | re.DOTALL)
    parts[::2] = [re.sub(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)", link, part) for part in parts[::2]]
    return "".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Make the links in README.md absolute for PyPI")
    parser.add_argument("repository", help="for example https://github.com/<owner>/pinmap-mcp")
    parser.add_argument("ref", nargs="?", default="main", help="tag or branch (default: %(default)s)")
    args = parser.parse_args()
    if not args.repository.startswith("https://"):
        parser.error("the URL of the repository must start with https://")
    file = ROOT / "README.md"
    file.write_text(convert(file.read_text(encoding="utf-8"), args.repository, args.ref), encoding="utf-8")


if __name__ == "__main__":
    main()
