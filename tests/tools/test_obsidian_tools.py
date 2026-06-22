"""
Tests for the tool functions in obsidian_mcp.tools.obsidian_tools.

Each tool function delegates to a module-level ``_service`` instance.  These
tests replace that instance with a MagicMock so the tool logic can be verified
in isolation without touching the file system.

Covers:
  - list_notes: return type, relative-path conversion, delegation
  - get_note: dict shape, field values, error propagation
  - search_notes: dict shape, field values, argument forwarding
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import obsidian_mcp.tools.obsidian_tools as tools_module
from obsidian_mcp.models.note import Note

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_note(
    *,
    path: Path,
    relative_path: str,
    frontmatter: dict | None = None,
    body: str = "body",
    raw: str = "raw",
) -> Note:
    """Construct a Note dataclass for use in mock return values.

    Args:
        path: Absolute path to the note file.
        relative_path: Vault-relative path string.
        frontmatter: Parsed YAML frontmatter dict.  Defaults to empty dict.
        body: Note body text.
        raw: Complete raw file content.

    Returns:
        A populated Note dataclass instance.
    """
    return Note(
        path=path,
        relative_path=relative_path,
        frontmatter=frontmatter or {},
        body=body,
        raw=raw,
    )


@pytest.fixture
def mock_service(tmp_path):
    """Patch ``_service`` in the tools module with a MagicMock.

    Args:
        tmp_path: pytest temporary directory fixture used as a fake vault root.

    Returns:
        MagicMock configured to mimic ObsidianService.
    """
    vault = tmp_path
    note_a = _make_note(
        path=vault / "note_a.md",
        relative_path="note_a.md",
        frontmatter={"title": "Note A", "tags": ["alpha"]},
        body="Body of A",
    )
    note_b = _make_note(
        path=vault / "sub" / "note_b.md",
        relative_path="sub/note_b.md",
        frontmatter={"title": "Note B", "tags": ["beta", "gamma"]},
        body="Body of B",
    )

    svc = MagicMock()
    svc._vault_path = vault
    svc.list_notes.return_value = [vault / "note_a.md", vault / "sub" / "note_b.md"]
    svc.get_note.return_value = note_a
    svc.search_notes.return_value = [
        (note_a, ["Body of A"]),
        (note_b, ["Body of B"]),
    ]
    svc.create_note.return_value = note_a
    svc.append_to_note.return_value = note_a
    svc.update_note.return_value = note_a

    with patch.object(tools_module, "_service", svc):
        yield svc


# ---------------------------------------------------------------------------
# list_notes
# ---------------------------------------------------------------------------


def test_list_notes_returns_list_of_strings(mock_service):
    """list_notes returns a list of strings, not Path objects.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.list_notes()
    assert isinstance(result, list)
    assert all(isinstance(p, str) for p in result)


def test_list_notes_paths_are_vault_relative(mock_service, tmp_path):
    """list_notes strips the vault prefix so paths are vault-relative.

    Args:
        mock_service: Patched ObsidianService mock.
        tmp_path: pytest temporary directory used as the fake vault root.

    Returns:
        None
    """
    result = tools_module.list_notes()
    assert "note_a.md" in result
    assert str(tmp_path) not in result[0]


def test_list_notes_delegates_relative_path(mock_service):
    """list_notes passes its relative_path argument through to the service.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    tools_module.list_notes("sub")
    mock_service.list_notes.assert_called_once_with(
        "sub", exclude_obsidian=True, exclude_trash=True
    )


def test_list_notes_default_empty_relative_path(mock_service):
    """list_notes defaults to an empty string for relative_path.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    tools_module.list_notes()
    mock_service.list_notes.assert_called_once_with(
        "", exclude_obsidian=True, exclude_trash=True
    )


def test_list_notes_passes_exclude_flags(mock_service):
    """list_notes forwards exclude_obsidian and exclude_trash to the service.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    tools_module.list_notes(exclude_obsidian=False, exclude_trash=False)
    mock_service.list_notes.assert_called_once_with(
        "", exclude_obsidian=False, exclude_trash=False
    )


# ---------------------------------------------------------------------------
# get_note
# ---------------------------------------------------------------------------


def test_get_note_returns_dict(mock_service):
    """get_note returns a dict, not a Note dataclass.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.get_note("note_a.md")
    assert isinstance(result, dict)


def test_get_note_dict_has_required_keys(mock_service):
    """get_note dict contains path, title, tags, frontmatter, and body keys.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.get_note("note_a.md")
    assert set(result.keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_get_note_path_field(mock_service):
    """get_note dict 'path' equals the note's relative_path string.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.get_note("note_a.md")
    assert result["path"] == "note_a.md"


def test_get_note_title_field(mock_service):
    """get_note dict 'title' reflects the note's computed title.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.get_note("note_a.md")
    assert result["title"] == "Note A"


def test_get_note_tags_field(mock_service):
    """get_note dict 'tags' reflects the note's tag list.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.get_note("note_a.md")
    assert result["tags"] == ["alpha"]


def test_get_note_body_field(mock_service):
    """get_note dict 'body' contains the note body text.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.get_note("note_a.md")
    assert result["body"] == "Body of A"


def test_get_note_frontmatter_field(mock_service):
    """get_note dict 'frontmatter' contains the raw frontmatter dict.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.get_note("note_a.md")
    assert result["frontmatter"] == {"title": "Note A", "tags": ["alpha"]}


def test_get_note_delegates_to_service(mock_service):
    """get_note calls _service.get_note with the provided relative path.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    tools_module.get_note("note_a.md")
    mock_service.get_note.assert_called_once_with("note_a.md")


def test_get_note_propagates_file_not_found(mock_service):
    """get_note propagates FileNotFoundError raised by the service.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None

    Raises:
        FileNotFoundError: Expected when the underlying service raises it.
    """
    mock_service.get_note.side_effect = FileNotFoundError("ghost.md")
    with pytest.raises(FileNotFoundError):
        tools_module.get_note("ghost.md")


# ---------------------------------------------------------------------------
# search_notes
# ---------------------------------------------------------------------------


def test_search_notes_returns_list(mock_service):
    """search_notes returns a list of dicts.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    result = tools_module.search_notes("body")
    assert isinstance(result, list)


def test_search_notes_dict_has_required_keys(mock_service):
    """Each search result dict contains path, title, tags, and matching_lines keys.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    results = tools_module.search_notes("body")
    for item in results:
        assert set(item.keys()) == {"path", "title", "tags", "matching_lines"}


def test_search_notes_path_field(mock_service):
    """search_notes result 'path' equals the note's relative_path string.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    results = tools_module.search_notes("body")
    assert results[0]["path"] == "note_a.md"


def test_search_notes_title_field(mock_service):
    """search_notes result 'title' reflects the note's computed title.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    results = tools_module.search_notes("body")
    assert results[0]["title"] == "Note A"


def test_search_notes_tags_field(mock_service):
    """search_notes result 'tags' reflects the note's tag list.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    results = tools_module.search_notes("body")
    assert results[0]["tags"] == ["alpha"]


def test_search_notes_matching_lines_field(mock_service):
    """search_notes result 'matching_lines' contains the lines matched by the service.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    results = tools_module.search_notes("body")
    assert results[0]["matching_lines"] == ["Body of A"]


def test_search_notes_delegates_query(mock_service):
    """search_notes passes query and keyword args to the underlying service.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    tools_module.search_notes("hello", case_sensitive=True, include_frontmatter=False)
    mock_service.search_notes.assert_called_once_with(
        "hello",
        case_sensitive=True,
        include_frontmatter=False,
        exclude_obsidian=True,
        exclude_trash=True,
    )


def test_search_notes_passes_exclude_flags(mock_service):
    """search_notes forwards exclude_obsidian and exclude_trash to the service.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    tools_module.search_notes("hello", exclude_obsidian=False, exclude_trash=False)
    mock_service.search_notes.assert_called_once_with(
        "hello",
        case_sensitive=False,
        include_frontmatter=True,
        exclude_obsidian=False,
        exclude_trash=False,
    )


# ---------------------------------------------------------------------------
# create_note
# ---------------------------------------------------------------------------


def test_create_note_returns_dict(mock_service):
    """create_note returns a dict, not a Note dataclass."""
    result = tools_module.create_note("new.md", "Body")
    assert isinstance(result, dict)


def test_create_note_dict_has_required_keys(mock_service):
    """create_note dict contains path, title, tags, frontmatter, and body."""
    result = tools_module.create_note("new.md", "Body")
    assert set(result.keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_create_note_delegates_to_service(mock_service):
    """create_note calls _service.create_note with path, body, and frontmatter."""
    tools_module.create_note("new.md", "Body", {"title": "T"})
    mock_service.create_note.assert_called_once_with("new.md", "Body", {"title": "T"})


def test_create_note_defaults_frontmatter_to_none(mock_service):
    """create_note passes None for frontmatter when not supplied."""
    tools_module.create_note("new.md", "Body")
    mock_service.create_note.assert_called_once_with("new.md", "Body", None)


def test_create_note_propagates_file_exists_error(mock_service):
    """create_note propagates FileExistsError raised by the service."""
    mock_service.create_note.side_effect = FileExistsError("new.md")
    with pytest.raises(FileExistsError):
        tools_module.create_note("new.md", "Body")


def test_create_note_path_field(mock_service):
    """create_note dict 'path' equals the note's relative_path."""
    result = tools_module.create_note("note_a.md", "Body")
    assert result["path"] == "note_a.md"


def test_create_note_body_field(mock_service):
    """create_note dict 'body' contains the note body text."""
    result = tools_module.create_note("note_a.md", "Body of A")
    assert result["body"] == "Body of A"


# ---------------------------------------------------------------------------
# append_to_note
# ---------------------------------------------------------------------------


def test_append_to_note_returns_dict(mock_service):
    """append_to_note returns a dict, not a Note dataclass."""
    result = tools_module.append_to_note("note_a.md", "Extra")
    assert isinstance(result, dict)


def test_append_to_note_dict_has_required_keys(mock_service):
    """append_to_note dict contains path, title, tags, frontmatter, and body."""
    result = tools_module.append_to_note("note_a.md", "Extra")
    assert set(result.keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_append_to_note_delegates_to_service(mock_service):
    """append_to_note calls _service.append_to_note with path and content."""
    tools_module.append_to_note("note_a.md", "Extra content")
    mock_service.append_to_note.assert_called_once_with("note_a.md", "Extra content")


def test_append_to_note_propagates_file_not_found(mock_service):
    """append_to_note propagates FileNotFoundError raised by the service."""
    mock_service.append_to_note.side_effect = FileNotFoundError("ghost.md")
    with pytest.raises(FileNotFoundError):
        tools_module.append_to_note("ghost.md", "Content")


def test_append_to_note_path_field(mock_service):
    """append_to_note dict 'path' equals the note's relative_path."""
    result = tools_module.append_to_note("note_a.md", "Extra")
    assert result["path"] == "note_a.md"


# ---------------------------------------------------------------------------
# update_note
# ---------------------------------------------------------------------------


def test_update_note_returns_dict(mock_service):
    """update_note returns a dict, not a Note dataclass."""
    result = tools_module.update_note("note_a.md", "New body")
    assert isinstance(result, dict)


def test_update_note_dict_has_required_keys(mock_service):
    """update_note dict contains path, title, tags, frontmatter, and body."""
    result = tools_module.update_note("note_a.md", "New body")
    assert set(result.keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_update_note_delegates_to_service(mock_service):
    """update_note calls _service.update_note with path, body, and frontmatter."""
    tools_module.update_note("note_a.md", "New body", {"title": "Updated"})
    mock_service.update_note.assert_called_once_with(
        "note_a.md", "New body", {"title": "Updated"}
    )


def test_update_note_defaults_frontmatter_to_none(mock_service):
    """update_note passes None for frontmatter when not supplied."""
    tools_module.update_note("note_a.md", "New body")
    mock_service.update_note.assert_called_once_with("note_a.md", "New body", None)


def test_update_note_propagates_file_not_found(mock_service):
    """update_note propagates FileNotFoundError raised by the service."""
    mock_service.update_note.side_effect = FileNotFoundError("ghost.md")
    with pytest.raises(FileNotFoundError):
        tools_module.update_note("ghost.md", "Body")


def test_update_note_path_field(mock_service):
    """update_note dict 'path' equals the note's relative_path."""
    result = tools_module.update_note("note_a.md", "New body")
    assert result["path"] == "note_a.md"


def test_update_note_body_field(mock_service):
    """update_note dict 'body' reflects the note body returned by the service."""
    result = tools_module.update_note("note_a.md", "Body of A")
    assert result["body"] == "Body of A"


# ---------------------------------------------------------------------------
# get_links
# ---------------------------------------------------------------------------


def test_get_links_returns_list(mock_service):
    """get_links returns a list of strings."""
    mock_service.get_links.return_value = ["note_b", "subfolder/note_c"]
    result = tools_module.get_links("note_a.md")
    assert isinstance(result, list)
    assert all(isinstance(t, str) for t in result)


def test_get_links_delegates_to_service(mock_service):
    """get_links calls _service.get_links with the provided path."""
    mock_service.get_links.return_value = []
    tools_module.get_links("note_a.md")
    mock_service.get_links.assert_called_once_with("note_a.md")


def test_get_links_returns_service_result(mock_service):
    """get_links returns exactly what the service returns."""
    mock_service.get_links.return_value = ["target1", "folder/target2"]
    result = tools_module.get_links("note_a.md")
    assert result == ["target1", "folder/target2"]


def test_get_links_propagates_file_not_found(mock_service):
    """get_links propagates FileNotFoundError from the service."""
    mock_service.get_links.side_effect = FileNotFoundError("ghost.md")
    with pytest.raises(FileNotFoundError):
        tools_module.get_links("ghost.md")


# ---------------------------------------------------------------------------
# get_backlinks
# ---------------------------------------------------------------------------


def test_get_backlinks_returns_list(mock_service):
    """get_backlinks returns a list of strings."""
    mock_service.get_backlinks.return_value = ["note_b.md"]
    result = tools_module.get_backlinks("note_a.md")
    assert isinstance(result, list)
    assert all(isinstance(p, str) for p in result)


def test_get_backlinks_delegates_to_service(mock_service):
    """get_backlinks calls _service.get_backlinks with the provided path."""
    mock_service.get_backlinks.return_value = []
    tools_module.get_backlinks("note_a.md")
    mock_service.get_backlinks.assert_called_once_with("note_a.md")


def test_get_backlinks_returns_service_result(mock_service):
    """get_backlinks returns exactly what the service returns."""
    mock_service.get_backlinks.return_value = ["linker1.md", "sub/linker2.md"]
    result = tools_module.get_backlinks("note_a.md")
    assert result == ["linker1.md", "sub/linker2.md"]


def test_get_backlinks_propagates_file_not_found(mock_service):
    """get_backlinks propagates FileNotFoundError from the service."""
    mock_service.get_backlinks.side_effect = FileNotFoundError("ghost.md")
    with pytest.raises(FileNotFoundError):
        tools_module.get_backlinks("ghost.md")


def test_search_notes_returns_empty_list_when_no_matches(mock_service):
    """search_notes returns an empty list when the service finds no matches.

    Args:
        mock_service: Patched ObsidianService mock.

    Returns:
        None
    """
    mock_service.search_notes.return_value = []
    result = tools_module.search_notes("xyzzy")
    assert result == []
