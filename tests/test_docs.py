"""Links between the documents, and the pairs of English and Japanese documents."""

import re
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).parent.parent
if not (ROOT / "docs").is_dir():
    pytest.skip("the documents are not included here", allow_module_level=True)

DOCUMENTS = sorted([*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")])
PAIRS = {
    "README.md": "README.ja.md",
    "SECURITY.md": "docs/ja/security.md",
    "CONTRIBUTING.md": "docs/ja/contributing.md",
    "CHANGELOG.md": "docs/ja/changelog.md",
    "THIRD_PARTY_NOTICES.md": "docs/ja/third-party-notices.md",
    **{f"docs/{path.name}": f"docs/ja/{path.name}" for path in (ROOT / "docs").glob("*.md")},
}


def prose(path: Path) -> str:
    """The text without code blocks."""
    return re.sub(r"^```.*?^```", "", path.read_text(encoding="utf-8"), flags=re.MULTILINE | re.DOTALL)


def anchors(path: Path) -> set[str]:
    """The anchors that GitHub makes from the headings."""
    headings = re.findall(r"^#+ (.+)$", prose(path), re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


@pytest.mark.parametrize("path", DOCUMENTS, ids=lambda path: str(path.relative_to(ROOT)))
def test_links(path):
    for link in re.findall(r"\]\(([^)\s]+)\)", prose(path)):
        if link.startswith(("https://", "http://")):
            continue
        # A page on GitHub, relative to <repository>/blob/main/
        if link.endswith("/releases/latest"):
            assert link.count("../") == len(path.relative_to(ROOT).parts) + 1, link
            continue
        file, _, anchor = unquote(link).partition("#")
        target = (path.parent / file).resolve() if file else path
        assert target.exists(), link
        if anchor:
            assert anchor in anchors(target), link


@pytest.mark.parametrize(("english", "japanese"), PAIRS.items())
def test_translation_has_the_same_structure(english, japanese):
    def structure(name: str) -> list[int]:
        return [len(level) for level in re.findall(r"^(#+) ", prose(ROOT / name), re.MULTILINE)]

    def code(name: str) -> int:
        return len(re.findall(r"^```", (ROOT / name).read_text(encoding="utf-8"), re.MULTILINE))

    def rows(name: str) -> int:
        return len(re.findall(r"^\|", prose(ROOT / name), re.MULTILINE))

    assert structure(english) == structure(japanese)
    assert code(english) == code(japanese)
    assert rows(english) == rows(japanese)


@pytest.mark.parametrize(("english", "japanese"), PAIRS.items())
def test_links_stay_in_one_language(english, japanese):
    """Only the link at the top of each document leads to the other language."""
    for name, other, own in ((english, japanese, PAIRS.values()), (japanese, english, PAIRS)):
        foreign = {(ROOT / path).resolve() for path in own}
        path = ROOT / name
        links = [unquote(link.partition("#")[0]) for link in re.findall(r"\]\(([^)\s]+)\)", prose(path))]
        crossing = [link for link in links if link and (path.parent / link).resolve() in foreign]
        assert [(path.parent / link).resolve() for link in crossing] == [(ROOT / other).resolve()]


def test_no_document_without_a_translation():
    assert {path.name for path in (ROOT / "docs/ja").glob("*.md")} == {
        Path(name).name for name in PAIRS.values() if name.startswith("docs/ja/")
    }
