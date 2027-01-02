"""tools/pypi_readme.py, which prepares README.md for PyPI."""

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
TOOL = ROOT / "tools/pypi_readme.py"
if not TOOL.exists():
    pytest.skip("the tool is not included here", allow_module_level=True)

spec = importlib.util.spec_from_file_location("pypi_readme", TOOL)
pypi_readme = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pypi_readme)

URL = "https://github.com/example/pinmap-mcp"


def test_every_link_and_image_is_absolute():
    text = pypi_readme.convert((ROOT / "README.md").read_text("utf-8"), URL, "v1.2.0")
    links = re.findall(r"(!?)\[[^\]]*\]\(([^)\s]+)\)", text)
    assert links
    for image, target in links:
        assert target.startswith(("https://", "#")), target
        if image:
            assert target.startswith(f"{URL}/raw/v1.2.0/docs/images/"), target
    assert f"({URL}/releases/latest)" in text
    assert f"({URL}/blob/v1.2.0/docs/usage.md#tools)" in text


def test_missing_files_stop_the_build():
    with pytest.raises(SystemExit, match="docs/none.md"):
        pypi_readme.convert("[a](docs/none.md)", URL, "main")
