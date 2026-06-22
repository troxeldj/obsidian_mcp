"""
Tests for the Note dataclass defined in obsidian_mcp.models.note.

Covers:
  - Successful construction via dataclass fields
  - title property: frontmatter title vs path stem fallback
  - tags property: list, single string, missing key, empty list, None value
"""

from pathlib import Path

from obsidian_mcp.models.note import Note

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_note(
    *,
    path: Path | None = None,
    relative_path: str = "folder/test-note.md",
    frontmatter: dict | None = None,
    body: str = "body text",
    raw: str = "raw text",
) -> Note:
    """Construct a Note with sensible defaults for fields not under test.

    Args:
        path: Absolute path to the note file.  Defaults to a dummy Path.
        relative_path: Vault-relative path string.
        frontmatter: Parsed YAML frontmatter dict.  Defaults to empty dict.
        body: Note body (without frontmatter block).
        raw: Complete raw file content.

    Returns:
        A Note dataclass instance.
    """
    if path is None:
        path = Path("/vault/folder/test-note.md")
    if frontmatter is None:
        frontmatter = {}
    return Note(
        path=path,
        relative_path=relative_path,
        frontmatter=frontmatter,
        body=body,
        raw=raw,
    )


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------


def test_note_fields_are_stored():
    """Note stores all provided field values without modification.

    Returns:
        None
    """
    path = Path("/vault/my-note.md")
    note = Note(
        path=path,
        relative_path="my-note.md",
        frontmatter={"title": "My Note"},
        body="body",
        raw="---\ntitle: My Note\n---\nbody",
    )
    assert note.path == path
    assert note.relative_path == "my-note.md"
    assert note.frontmatter == {"title": "My Note"}
    assert note.body == "body"
    assert note.raw == "---\ntitle: My Note\n---\nbody"


# ---------------------------------------------------------------------------
# title property
# ---------------------------------------------------------------------------


def test_title_from_frontmatter():
    """title returns the frontmatter 'title' value when present.

    Returns:
        None
    """
    note = _make_note(frontmatter={"title": "My Custom Title"})
    assert note.title == "My Custom Title"


def test_title_falls_back_to_path_stem():
    """title returns path.stem when frontmatter has no 'title' key.

    Returns:
        None
    """
    note = _make_note(
        path=Path("/vault/folder/my-interesting-note.md"),
        frontmatter={},
    )
    assert note.title == "my-interesting-note"


def test_title_uses_path_stem_when_frontmatter_empty():
    """title falls back to path stem with an empty frontmatter dict.

    Returns:
        None
    """
    note = _make_note(path=Path("/vault/README.md"), frontmatter={})
    assert note.title == "README"


def test_title_with_unrelated_frontmatter_keys():
    """title uses path stem when frontmatter dict has unrelated keys.

    Returns:
        None
    """
    note = _make_note(frontmatter={"tags": ["x"]})
    assert note.title == "test-note"


# ---------------------------------------------------------------------------
# tags property
# ---------------------------------------------------------------------------


def test_tags_from_list():
    """tags returns the list value from frontmatter unchanged.

    Returns:
        None
    """
    note = _make_note(frontmatter={"tags": ["python", "testing"]})
    assert note.tags == ["python", "testing"]


def test_tags_from_single_string():
    """tags wraps a single-string tag value in a list.

    Returns:
        None
    """
    note = _make_note(frontmatter={"tags": "python"})
    assert note.tags == ["python"]


def test_tags_missing_key():
    """tags returns empty list when frontmatter has no 'tags' key.

    Returns:
        None
    """
    note = _make_note(frontmatter={})
    assert note.tags == []


def test_tags_empty_list():
    """tags returns empty list when frontmatter tags is an empty list.

    Returns:
        None
    """
    note = _make_note(frontmatter={"tags": []})
    assert note.tags == []


def test_tags_none_value():
    """tags returns empty list when frontmatter tags is explicitly None.

    Returns:
        None
    """
    note = _make_note(frontmatter={"tags": None})
    assert note.tags == []


def test_tags_alongside_other_frontmatter():
    """tags correctly reads 'tags' from a richer frontmatter dict.

    Returns:
        None
    """
    note = _make_note(
        frontmatter={"title": "T", "tags": ["a", "b"], "date": "2024-01-01"}
    )
    assert note.tags == ["a", "b"]


# ---------------------------------------------------------------------------
# inline tags (body #tags)
# ---------------------------------------------------------------------------


def test_inline_tags_extracted_from_body():
    note = _make_note(frontmatter={}, body="Some content #python and #testing here.")
    assert "python" in note.tags
    assert "testing" in note.tags


def test_inline_tags_merged_with_frontmatter_tags():
    note = _make_note(frontmatter={"tags": ["existing"]}, body="Also #inline here.")
    assert note.tags == ["existing", "inline"]


def test_inline_tags_deduplicated_with_frontmatter():
    note = _make_note(frontmatter={"tags": ["python"]}, body="I like #python a lot.")
    assert note.tags.count("python") == 1


def test_inline_tags_nested_slash_syntax():
    note = _make_note(frontmatter={}, body="Working on #project/active tasks.")
    assert "project/active" in note.tags


def test_inline_tags_with_hyphens():
    note = _make_note(frontmatter={}, body="This is #work-in-progress stuff.")
    assert "work-in-progress" in note.tags


def test_url_fragments_not_extracted_as_tags():
    note = _make_note(
        frontmatter={}, body="See https://example.com/#anchor for details."
    )
    assert "anchor" not in note.tags


def test_markdown_headings_not_extracted_as_tags():
    note = _make_note(frontmatter={}, body="# Heading One\n## Heading Two\nBody text.")
    assert "Heading" not in note.tags


def test_no_tags_at_all_returns_empty():
    note = _make_note(frontmatter={}, body="Plain body with no tags whatsoever.")
    assert note.tags == []


def test_inline_tags_order_frontmatter_first():
    note = _make_note(frontmatter={"tags": ["a", "b"]}, body="#c and #d in body.")
    assert note.tags == ["a", "b", "c", "d"]
