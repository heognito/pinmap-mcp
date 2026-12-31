"""Generate the pages of the GitHub wiki from the documents in this repository.

uv run python tools/build_wiki.py <URL of the repository on GitHub> <clone of the wiki>

It deletes the *.md files at the top of the wiki directory, and writes new ones.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent

# The name of the file is also the title of the page.
ENGLISH = {
    "README.md": "Home",
    "docs/usage.md": "Usage",
    "docs/troubleshooting.md": "Troubleshooting",
    "docs/architecture.md": "Architecture",
    "SECURITY.md": "Security",
    "CONTRIBUTING.md": "Contributing",
    "CHANGELOG.md": "Changelog",
    "THIRD_PARTY_NOTICES.md": "Third-party-notices",
}
JAPANESE = {
    "README.ja.md": "ホーム",
    "docs/ja/usage.md": "使い方",
    "docs/ja/troubleshooting.md": "困ったとき",
    "docs/ja/architecture.md": "仕組み",
    "docs/ja/security.md": "セキュリティ",
    "docs/ja/contributing.md": "開発に参加する",
    "docs/ja/changelog.md": "変更履歴",
    "docs/ja/third-party-notices.md": "第三者のライセンス",
}
PAGES = ENGLISH | JAPANESE


def page_url(repository: str, page: str) -> str:
    return f"{repository}/wiki" if page == "Home" else f"{repository}/wiki/{quote(page)}"


def convert(source: str, repository: str) -> str:
    """The text of a document as a wiki page. All links become absolute."""

    def link(match: re.Match[str]) -> str:
        image, text, target = match.groups()
        if re.match(r"https?://|#", target):
            return match[0]
        if target.endswith("/releases/latest"):
            return f"[{text}]({repository}/releases/latest)"
        file, hash_, anchor = target.partition("#")
        path = (ROOT / source).parent.joinpath(file).resolve()
        if not path.exists():
            raise FileNotFoundError(f"{source}: {target}")
        name = path.relative_to(ROOT).as_posix()
        if name in PAGES:
            url = page_url(repository, PAGES[name])
        else:
            kind = "raw" if image else "tree" if path.is_dir() else "blob"
            url = f"{repository}/{kind}/main/{quote(name)}"
        return f"{image}[{text}]({url}{hash_}{anchor})"

    text = (ROOT / source).read_text(encoding="utf-8")
    # GitHub shows the title above the page
    text = re.sub(r"\A# .+\n+", "", text)
    # Odd parts are code blocks
    parts = re.split(r"(^```.*?^```)", text, flags=re.MULTILINE | re.DOTALL)
    parts[::2] = [re.sub(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)", link, part) for part in parts[::2]]
    return "".join(parts)


def build(repository: str) -> dict[str, str]:
    """The names and contents of all files."""
    files = {f"{page}.md": convert(source, repository) for source, page in PAGES.items()}

    def links(pages: dict[str, str]) -> str:
        return "".join(f"- [{page}]({page_url(repository, page)})\n" for page in pages.values())

    files["_Sidebar.md"] = f"**English**\n\n{links(ENGLISH)}\n**日本語**\n\n{links(JAPANESE)}"
    files["_Footer.md"] = (
        f"Generated from the documents in the [repository]({repository}). Edit them there, not here. / "
        f"[リポジトリ]({repository})の文書から作ったページです。直すときは、そちらを直してください。\n"
    )
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the GitHub wiki from the documents")
    parser.add_argument("repository", help="for example https://github.com/<owner>/pinmap-mcp")
    parser.add_argument("wiki", type=Path, help="a clone of <repository>.wiki.git")
    args = parser.parse_args()
    # Browsers cannot open links and images with an SSH address, such as git@github.com:<owner>/pinmap-mcp
    if not args.repository.startswith("https://"):
        parser.error("the URL of the repository must start with https://")

    # Old pages are deleted, so refuse any directory that is not a repository of its own
    top = subprocess.run(
        ["git", "-C", args.wiki, "rev-parse", "--show-toplevel"], capture_output=True, text=True
    ).stdout.strip()
    if not top or Path(top) != args.wiki.resolve() or args.wiki.resolve() == ROOT:
        sys.exit(f"{args.wiki} is not a clone of the wiki")

    files = build(args.repository.rstrip("/").removesuffix(".git"))
    for old in args.wiki.glob("*.md"):
        old.unlink()
    for name, text in files.items():
        (args.wiki / name).write_text(text, encoding="utf-8")
    print(f"Wrote {len(files)} files to {args.wiki}")


if __name__ == "__main__":
    main()
