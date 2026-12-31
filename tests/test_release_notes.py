"""tools/release_notes.py, which writes the text of a release on GitHub."""

import importlib.util
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).parent.parent / "tools/release_notes.py"
if not TOOL.exists():
    pytest.skip("the tool is not included here", allow_module_level=True)

spec = importlib.util.spec_from_file_location("release_notes", TOOL)
release_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_notes)

URL = "https://github.com/example/pinmap-mcp"


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A project that is ready to release version 1.2.0."""
    monkeypatch.setattr(release_notes, "ROOT", tmp_path)
    changelog = (
        "# Changelog\n\n## 1.2.0 - 2027-01-31\n\n### Added\n\n- New\n\n## 1.1.0 - 2027-01-01\n\n- Old\n"
    )
    for name, text in {
        "pyproject.toml": '[project]\nversion = "1.2.0"\n',
        "packaging/arch/PKGBUILD": "\npkgver=1.2.0\n",
        "CHANGELOG.md": changelog,
        "docs/ja/changelog.md": changelog,
    }.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    linux, wheel = release_notes.packages("1.2.0")
    (tmp_path / "dist").mkdir()
    for name in (wheel, *(name for pair in linux.values() for name in pair)):
        (tmp_path / "dist" / name).touch()
    return tmp_path


def run(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["release_notes.py", *map(str, arguments)])
    release_notes.main()


def test_every_package_is_linked(project, monkeypatch, capsys):
    run(monkeypatch, "v1.2.0", URL, "--dist", project / "dist")
    text = capsys.readouterr().out
    for path in (project / "dist").iterdir():
        assert f"({URL}/releases/download/v1.2.0/{path.name})" in text
    assert "- New" in text and "- Old" not in text


def test_mistakes_stop_the_release(project, monkeypatch):
    with pytest.raises(SystemExit, match="The tag is v1.3.0"):
        run(monkeypatch, "v1.3.0", URL)
    (project / "dist/extra.deb").touch()
    with pytest.raises(SystemExit, match="extra.deb"):
        run(monkeypatch, "v1.2.0", URL, "--dist", project / "dist")
    (project / "docs/ja/changelog.md").write_text("## Unreleased\n")
    with pytest.raises(SystemExit, match="changelog.md needs a section"):
        run(monkeypatch, "v1.2.0", URL)
