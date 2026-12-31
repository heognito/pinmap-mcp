"""Build the .deb and the npm package for the CPU that this runs on. The Dockerfile here runs it.

Both contain the same files: Python, the libraries in uv.lock, and the program.
So they do not depend on the Python version of the system.
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
NAME = "pinmap-mcp"
PYTHON = "3.14"
# platform.machine(): names of the CPU in Debian and in npm, and the oldest glibc.
# The glibc of the Dockerfile counts only for 32-bit ARM, where a library is compiled
CPUS = {
    "x86_64": ("amd64", "x64", "2.34"),
    "aarch64": ("arm64", "arm64", "2.34"),
    "armv7l": ("armhf", "arm", "2.36"),
}
# Parts of Python that the server does not need
UNUSED = (
    "BUILD", "include", "share", "bin/idle*", "bin/pip*", "bin/pydoc*", "bin/*config",
    "lib/itcl*", "lib/libpython*", "lib/libtcl*", "lib/pkgconfig", "lib/tcl*", "lib/thread*", "lib/tk*",
    "lib/python3*/config-*", "lib/python3*/ensurepip", "lib/python3*/idlelib",
    "lib/python3*/lib-dynload/_tkinter*",
    # This one contains Berkeley DB, which has a copyleft license
    "lib/python3*/lib-dynload/_dbm*",
    "lib/python3*/pydoc_data", "lib/python3*/site-packages/*", "lib/python3*/test", "lib/python3*/tkinter",
    "lib/python3*/turtledemo", "lib/python3*/EXTERNALLY-MANAGED",
)  # fmt: skip


def run(*command: str | Path, **environment: str) -> None:
    subprocess.run(command, check=True, cwd=ROOT, env=os.environ | environment)


def remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


def make_tree(tree: Path, work: Path) -> None:
    """The files that both packages contain."""
    machine = platform.machine()
    # By default, uv takes a Python for the old soft-float systems on 32-bit ARM
    system = "linux-armv7-gnueabihf" if machine == "armv7l" else f"linux-{machine}-gnu"
    run("uv", "python", "install", f"cpython-{PYTHON}-{system}", "--install-dir", work / "python", "--no-bin")
    [source] = [path for path in (work / "python").glob("cpython-*") if not path.is_symlink()]
    python = tree / "python"
    shutil.copytree(source, python, symlinks=True)
    for pattern in UNUSED:
        for path in python.glob(pattern):
            remove(path)
    # npm leaves out symbolic links, so there is only one command
    for path in (python / "bin").iterdir():
        if path.is_symlink():
            path.unlink()
    (python / f"bin/python{PYTHON}").rename(python / "bin/python3")

    # The exact versions and hashes in uv.lock
    requirements = work / "requirements.txt"
    run("uv", "export", "-q", "--locked", "--no-dev", "--no-emit-project", "-o", requirements)
    run("uv", "build", "-q", "--wheel", "-o", work / "wheel")
    [wheel] = (work / "wheel").glob("*.whl")
    [packages] = python.glob("lib/python3*/site-packages")
    # Only cffi has no wheel for 32-bit ARM. $ORIGIN lets it find the library that is copied next to it below
    compiled = ["--no-binary", "cffi"] if machine == "armv7l" else []
    install = [
        "uv",
        "pip",
        "install",
        "-q",
        "--python",
        python / "bin/python3",
        "--target",
        packages,
        "--no-deps",
    ]
    run(
        *install, "--only-binary", ":all:", *compiled, "--require-hashes", "-r", requirements,
        LDFLAGS="-Wl,-rpath,'$ORIGIN'",
    )  # fmt: skip
    run(*install, wheel)
    if compiled:
        [library] = Path("/usr/lib/arm-linux-gnueabihf").glob("libffi.so.8.*")
        shutil.copy(library, packages / "libffi.so.8")
        shutil.copy("/usr/share/doc/libffi-dev/copyright", packages / "libffi.LICENSE.txt")
    # Commands of the libraries, and files that name the build directory
    for path in [
        packages / "bin",
        packages / ".lock",
        *packages.glob("*/direct_url.json"),
        *packages.glob("*/uv_cache.json"),
    ]:
        if path.exists():
            remove(path)

    # Users cannot write to /opt, so compile here. npm changes the time of files, so do not compare it
    for path in list(python.rglob("__pycache__")):
        shutil.rmtree(path)
    run(
        python / "bin/python3", "-I", "-m", "compileall", "-q", "--invalidation-mode", "unchecked-hash",
        "-s", tree, "-p", f"/opt/{NAME}", python / "lib",
    )  # fmt: skip

    (tree / "bin").mkdir()
    shutil.copy(HERE / NAME, tree / "bin")
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy(ROOT / name, tree)
    shutil.copy(HERE / "PYTHON_LICENSES.txt", tree)
    links = [path for path in tree.rglob("*") if path.is_symlink()]
    if links:
        sys.exit(f"npm leaves out symbolic links: {links}")
    run(tree / "bin" / NAME, "--version")


def add_file(archive: tarfile.TarFile, path: Path, name: str) -> None:
    def clean(info: tarfile.TarInfo) -> tarfile.TarInfo:
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        info.mtime = 0
        info.mode = 0o755 if info.isdir() or info.mode & 0o100 else 0o644
        return info

    archive.add(path, name, filter=clean)


def make_npm(tree: Path, out: Path, version: str, cpu: str, url: str) -> None:
    package = {
        "name": f"{NAME}-linux-{cpu}",
        "version": version,
        "description": "MCP server that shows places on an interactive map inside the chat",
        "license": "SEE LICENSE IN THIRD_PARTY_NOTICES.md",
        "keywords": ["mcp", "mcp-server", "map", "openstreetmap"],
        "bin": {NAME: f"bin/{NAME}"},
        "os": ["linux"],
        "cpu": [cpu],
        "libc": ["glibc"],
    }
    if url:
        package |= {"homepage": url, "repository": {"type": "git", "url": f"git+{url}.git"}}
    (tree / "package.json").write_text(json.dumps(package, indent=2) + "\n")
    shutil.copy(ROOT / "README.md", tree)
    with tarfile.open(out / f"{NAME}-{version}-npm-linux-{cpu}.tgz", "w:gz", compresslevel=9) as archive:
        add_file(archive, tree, "package")
    (tree / "package.json").unlink()
    (tree / "README.md").unlink()


def make_deb(tree: Path, work: Path, out: Path, version: str, cpu: str, glibc: str, url: str) -> None:
    root = work / "deb"
    shutil.copytree(tree, root / "opt" / NAME)

    def copy(source: Path, target: str) -> None:
        (root / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, root / target)

    (root / "usr/bin").mkdir(parents=True)
    (root / "usr/bin" / NAME).symlink_to(f"/opt/{NAME}/bin/{NAME}")
    copy(ROOT / "packaging/config.toml", f"etc/{NAME}/config.toml")
    for path in (ROOT / "packaging/systemd").iterdir():
        copy(path, f"usr/lib/systemd/system/{path.name}")
    documents = f"usr/share/doc/{NAME}"
    # The same layout as in the repository, so that the links between the documents work
    for path in [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.*")]:
        if path.name not in ("AGENTS.md", "CLAUDE.md") and not path.name.startswith("."):
            copy(path, f"{documents}/{path.relative_to(ROOT)}")
    (root / documents / "copyright").write_text(
        "\n".join((ROOT / name).read_text() for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"))
        + f"\nLicenses of Python and the libraries inside it: /opt/{NAME}/PYTHON_LICENSES.txt\n"
    )

    size = sum(path.stat().st_size for path in root.rglob("*") if path.is_file() and not path.is_symlink())
    fields = {
        "Package": NAME,
        "Version": version,
        "Architecture": cpu,
        "Maintainer": "heognito",
        "Installed-Size": str(size // 1024),
        # Python uses the certificates of the system to download map data
        "Depends": f"libc6 (>= {glibc}), libgcc-s1, ca-certificates",
        "Section": "web",
        "Priority": "optional",
        "Homepage": url,
        "Description": "MCP server that shows places on an interactive map inside the chat\n"
        " Shows numbered pins on a map of GSI (Japan) or OpenStreetMap, in chat\n"
        " clients that support MCP Apps. Contains its own copy of Python.",
    }
    control = root / "DEBIAN"
    control.mkdir()
    (control / "control").write_text("".join(f"{key}: {value}\n" for key, value in fields.items() if value))
    (control / "conffiles").write_text(f"/etc/{NAME}/config.toml\n")
    for script in ("postinst", "prerm", "postrm"):
        shutil.copy(HERE / script, control)
        (control / script).chmod(0o755)
    for path in root.rglob("*"):
        if path.is_dir():
            path.chmod(0o755)
    run(
        "dpkg-deb",
        "--root-owner-group",
        "-Zxz",
        "--build",
        root,
        out / f"{NAME}_{version}_{cpu}.deb",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the .deb and the npm package")
    parser.add_argument("out", type=Path)
    parser.add_argument("--url", default="", help="URL of the repository on GitHub")
    args = parser.parse_args()
    debian, npm, glibc = CPUS[platform.machine()]
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    args.out.mkdir(parents=True, exist_ok=True)
    work = Path("/tmp/build")
    tree = work / "tree"
    tree.mkdir(parents=True)
    make_tree(tree, work)
    make_deb(tree, work, args.out, version, debian, glibc, args.url)
    make_npm(tree, args.out, version, npm, args.url)


if __name__ == "__main__":
    main()
