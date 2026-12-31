"""tools/build_wiki.py, which generates the GitHub wiki."""

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).parent.parent
TOOL = ROOT / "tools/build_wiki.py"
if not TOOL.exists():
    pytest.skip("the tool is not included here", allow_module_level=True)

URL = "https://github.com/example/pinmap-mcp"


def run(wiki: Path, url: str = URL) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, TOOL, url, wiki], capture_output=True, text=True)


def test_links_point_to_pages_and_files(tmp_path):
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    (tmp_path / "Old-page.md").write_text("old")
    assert run(tmp_path).returncode == 0
    assert not (tmp_path / "Old-page.md").exists()

    pages = {path.stem for path in tmp_path.glob("*.md")}
    assert {"Home", "Usage", "ホーム", "使い方", "_Sidebar", "_Footer"} <= pages
    for path in tmp_path.glob("*.md"):
        text = re.sub(r"^```.*?^```", "", path.read_text("utf-8"), flags=re.MULTILINE | re.DOTALL)
        for link in re.findall(r"\]\(([^)\s]+)\)", text):
            assert link.startswith(("https://", "#")), link
            target = unquote(link.partition("#")[0])
            if target.startswith(f"{URL}/wiki/"):
                assert target.removeprefix(f"{URL}/wiki/") in pages, link
            elif found := re.match(rf"{URL}/(?:raw|blob|tree)/main/(.+)", target):
                assert (ROOT / found[1]).exists(), link


def test_other_directories_are_refused(tmp_path):
    (tmp_path / "notes.md").write_text("mine")
    assert run(tmp_path).returncode != 0
    assert (tmp_path / "notes.md").exists()
    assert run(ROOT).returncode != 0
    assert (ROOT / "README.md").exists()


def test_ssh_address_is_refused(tmp_path):
    """Links and images with it do not work in a browser."""
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    (tmp_path / "Home.md").write_text("old")
    result = run(tmp_path, "git@github.com:example/pinmap-mcp.git")
    assert result.returncode != 0
    assert "https://" in result.stderr
    assert (tmp_path / "Home.md").read_text() == "old"
