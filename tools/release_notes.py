"""Write the text of a release on GitHub: links to the packages, and the changes from CHANGELOG.md.

python3 tools/release_notes.py <tag> <URL of the repository> [--dist <directory with the packages>]

It fails if the tag does not match the version, or if a package is missing or not listed here.
"""

import argparse
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Kind of computer: names of the CPU in Debian and in npm
CPUS = {
    "64-bit PC (amd64)": ("amd64", "x64"),
    "64-bit ARM (arm64)": ("arm64", "arm64"),
    "32-bit ARM (armhf, ARMv7)": ("armhf", "arm"),
}


def changes(file: Path, version: str) -> str:
    """The section of one version, without its heading."""
    text = file.read_text(encoding="utf-8")
    found = re.search(rf"^## {re.escape(version)} - \d{{4}}-\d\d-\d\d\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not found or not found[1].strip():
        sys.exit(f'{file.name} needs a section "## {version} - <date>"')
    return found[1].strip()


def packages(version: str) -> tuple[dict[str, tuple[str, str]], str]:
    """The files of a release: .deb and npm for each kind of computer, and the wheel."""
    linux = {
        name: (f"pinmap-mcp_{version}_{deb}.deb", f"pinmap-mcp-{version}-npm-linux-{npm}.tgz")
        for name, (deb, npm) in CPUS.items()
    }
    return linux, f"pinmap_mcp-{version}-py3-none-any.whl"


def notes(version: str, repository: str) -> str:
    base = f"{repository}/releases/download/v{version}"
    blob = f"{repository}/blob/v{version}"
    linux, wheel = packages(version)
    rows = "\n".join(
        f"| {name} | [{deb}]({base}/{deb}) | [{npm}]({base}/{npm}) |" for name, (deb, npm) in linux.items()
    )
    npm = linux["64-bit PC (amd64)"][1]
    return f"""\
[日本語の変更履歴]({blob}/docs/ja/changelog.md) / [日本語の説明]({blob}/README.ja.md)

## Downloads

| Linux on | Debian, Ubuntu | npm |
|---|---|---|
{rows}

These packages contain Python. They work on Debian 12, Ubuntu 24.04 and others with glibc 2.36 or later.

- **Debian, Ubuntu**: `sudo apt install ./<file>.deb`
- **npm**: `npx --allow-remote=root -y {base}/{npm}` (on ARM, use the file for your computer)
- **Python, with [uv](https://docs.astral.sh/uv/)**: `uvx pinmap-mcp@{version}` ([{wheel}]({base}/{wheel}))

See [how to install and set up]({blob}/docs/usage.md) for Arch Linux, Nix and the settings of clients.

## Changes

{changes(ROOT / "CHANGELOG.md", version)}
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the text of a release on GitHub")
    parser.add_argument("tag")
    parser.add_argument("repository", help="for example https://github.com/<owner>/pinmap-mcp")
    parser.add_argument("--dist", type=Path, help="check that exactly the listed packages are here")
    args = parser.parse_args()

    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit(f"The version must look like 1.2.3, but it is {version}")
    if args.tag != f"v{version}":
        sys.exit(f"The tag is {args.tag}, but the version in pyproject.toml is {version}")
    if f"\npkgver={version}\n" not in (ROOT / "packaging/arch/PKGBUILD").read_text(encoding="utf-8"):
        sys.exit(f"pkgver in packaging/arch/PKGBUILD is not {version}")
    changes(ROOT / "docs/ja/changelog.md", version)
    text = notes(version, args.repository.rstrip("/"))
    if args.dist:
        linux, wheel = packages(version)
        wanted = {wheel, *(name for pair in linux.values() for name in pair)}
        found = {path.name for path in args.dist.iterdir()}
        if wanted != found:
            sys.exit(f"missing: {sorted(wanted - found)}, not listed: {sorted(found - wanted)}")
    print(text, end="")


if __name__ == "__main__":
    main()
