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
from obsidian_mcp.models.attachment import Attachment as _Attachment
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


# ---------------------------------------------------------------------------
# update_frontmatter
# ---------------------------------------------------------------------------


def test_update_frontmatter_delegates_to_service(mock_service):
    """update_frontmatter calls _service.update_frontmatter with path and updates."""
    note_a = _make_note(
        path=Path("/vault/note_a.md"),
        relative_path="note_a.md",
        frontmatter={"title": "Note A", "status": "done"},
        body="Body of A",
    )
    mock_service.update_frontmatter.return_value = note_a
    tools_module.update_frontmatter("note_a.md", {"status": "done"})
    mock_service.update_frontmatter.assert_called_once_with(
        "note_a.md", {"status": "done"}
    )


def test_update_frontmatter_returns_dict(mock_service):
    """update_frontmatter returns a dict, not a Note dataclass."""
    note_a = _make_note(
        path=Path("/vault/note_a.md"),
        relative_path="note_a.md",
        frontmatter={"title": "Note A"},
        body="Body of A",
    )
    mock_service.update_frontmatter.return_value = note_a
    result = tools_module.update_frontmatter("note_a.md", {"title": "New"})
    assert isinstance(result, dict)


def test_update_frontmatter_dict_has_required_keys(mock_service):
    """update_frontmatter dict contains path, title, tags, frontmatter, body."""
    note_a = _make_note(
        path=Path("/vault/note_a.md"),
        relative_path="note_a.md",
        frontmatter={"title": "Note A"},
        body="Body of A",
    )
    mock_service.update_frontmatter.return_value = note_a
    result = tools_module.update_frontmatter("note_a.md", {"title": "New"})
    assert set(result.keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_update_frontmatter_propagates_file_not_found(mock_service):
    """update_frontmatter propagates FileNotFoundError from the service."""
    mock_service.update_frontmatter.side_effect = FileNotFoundError("ghost.md")
    with pytest.raises(FileNotFoundError):
        tools_module.update_frontmatter("ghost.md", {"key": "val"})


def test_update_frontmatter_frontmatter_field_reflects_result(mock_service):
    """update_frontmatter dict 'frontmatter' reflects the service-returned note."""
    note_a = _make_note(
        path=Path("/vault/note_a.md"),
        relative_path="note_a.md",
        frontmatter={"title": "Note A", "status": "done"},
        body="Body of A",
    )
    mock_service.update_frontmatter.return_value = note_a
    result = tools_module.update_frontmatter("note_a.md", {"status": "done"})
    assert result["frontmatter"]["status"] == "done"


# ---------------------------------------------------------------------------
# list_tags
# ---------------------------------------------------------------------------


def test_list_tags_delegates_to_service(mock_service):
    """list_tags calls _service.list_tags with the correct arguments."""
    mock_service.list_tags.return_value = ["alpha", "beta"]
    tools_module.list_tags(include_counts=True, exclude_obsidian=False)
    mock_service.list_tags.assert_called_once_with(
        include_counts=True,
        exclude_obsidian=False,
        exclude_trash=True,
    )


def test_list_tags_returns_list(mock_service):
    """list_tags returns the list produced by the service."""
    mock_service.list_tags.return_value = ["alpha", "beta"]
    result = tools_module.list_tags()
    assert result == ["alpha", "beta"]


def test_list_tags_returns_dict_when_counts_requested(mock_service):
    """list_tags returns the dict produced by the service when include_counts=True."""
    mock_service.list_tags.return_value = {"alpha": 2, "beta": 1}
    result = tools_module.list_tags(include_counts=True)
    assert result == {"alpha": 2, "beta": 1}


def test_list_tags_defaults(mock_service):
    """list_tags defaults to include_counts=False, exclude_obsidian/trash=True."""
    mock_service.list_tags.return_value = []
    tools_module.list_tags()
    mock_service.list_tags.assert_called_once_with(
        include_counts=False,
        exclude_obsidian=True,
        exclude_trash=True,
    )


def test_list_tags_passes_exclude_flags(mock_service):
    """list_tags forwards exclude flags to the service."""
    mock_service.list_tags.return_value = []
    tools_module.list_tags(exclude_obsidian=False, exclude_trash=False)
    mock_service.list_tags.assert_called_once_with(
        include_counts=False,
        exclude_obsidian=False,
        exclude_trash=False,
    )


# ---------------------------------------------------------------------------
# get_notes_by_tag
# ---------------------------------------------------------------------------


def test_get_notes_by_tag_delegates_to_service(mock_service):
    """get_notes_by_tag calls _service.get_notes_by_tag with the correct arguments."""
    mock_service.get_notes_by_tag.return_value = []
    tools_module.get_notes_by_tag("python", exclude_obsidian=False)
    mock_service.get_notes_by_tag.assert_called_once_with(
        "python",
        exclude_obsidian=False,
        exclude_trash=True,
    )


def test_get_notes_by_tag_returns_list(mock_service):
    """get_notes_by_tag returns a list."""
    mock_service.get_notes_by_tag.return_value = []
    result = tools_module.get_notes_by_tag("python")
    assert isinstance(result, list)


def test_get_notes_by_tag_dict_has_required_keys(mock_service):
    """Each get_notes_by_tag result dict contains path, title, tags, frontmatter, body."""
    note_a = _make_note(
        path=Path("/vault/note_a.md"),
        relative_path="note_a.md",
        frontmatter={"title": "Note A", "tags": ["python"]},
        body="Body of A",
    )
    mock_service.get_notes_by_tag.return_value = [note_a]
    results = tools_module.get_notes_by_tag("python")
    for item in results:
        assert set(item.keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_get_notes_by_tag_path_field(mock_service):
    """get_notes_by_tag result 'path' equals the note's relative_path."""
    note_a = _make_note(
        path=Path("/vault/note_a.md"),
        relative_path="note_a.md",
        frontmatter={"title": "Note A", "tags": ["python"]},
        body="Body of A",
    )
    mock_service.get_notes_by_tag.return_value = [note_a]
    results = tools_module.get_notes_by_tag("python")
    assert results[0]["path"] == "note_a.md"


def test_get_notes_by_tag_defaults(mock_service):
    """get_notes_by_tag uses exclude_obsidian/trash=True by default."""
    mock_service.get_notes_by_tag.return_value = []
    tools_module.get_notes_by_tag("tag")
    mock_service.get_notes_by_tag.assert_called_once_with(
        "tag",
        exclude_obsidian=True,
        exclude_trash=True,
    )


def test_get_notes_by_tag_returns_empty_for_no_match(mock_service):
    """get_notes_by_tag returns an empty list when no notes match."""
    mock_service.get_notes_by_tag.return_value = []
    assert tools_module.get_notes_by_tag("nonexistent") == []


# ---------------------------------------------------------------------------
# list_folders
# ---------------------------------------------------------------------------


def test_list_folders_delegates_to_service(mock_service):
    """list_folders calls _service.list_folders with the correct arguments."""
    mock_service.list_folders.return_value = ["subfolder"]
    tools_module.list_folders("sub", exclude_obsidian=False)
    mock_service.list_folders.assert_called_once_with(
        "sub", exclude_obsidian=False, exclude_trash=True
    )


def test_list_folders_returns_service_result(mock_service):
    """list_folders returns exactly what the service returns."""
    mock_service.list_folders.return_value = ["a", "b/c"]
    assert tools_module.list_folders() == ["a", "b/c"]


def test_list_folders_defaults(mock_service):
    """list_folders defaults to empty relative_path and both excludes True."""
    mock_service.list_folders.return_value = []
    tools_module.list_folders()
    mock_service.list_folders.assert_called_once_with(
        "", exclude_obsidian=True, exclude_trash=True
    )


def test_list_folders_propagates_file_not_found(mock_service):
    """list_folders propagates FileNotFoundError from the service."""
    mock_service.list_folders.side_effect = FileNotFoundError("bad/path")
    with pytest.raises(FileNotFoundError):
        tools_module.list_folders("bad/path")


# ---------------------------------------------------------------------------
# find_broken_links
# ---------------------------------------------------------------------------


def test_find_broken_links_delegates_to_service(mock_service):
    """find_broken_links calls _service.find_broken_links with correct args."""
    mock_service.find_broken_links.return_value = []
    tools_module.find_broken_links(exclude_obsidian=False)
    mock_service.find_broken_links.assert_called_once_with(
        exclude_obsidian=False, exclude_trash=True
    )


def test_find_broken_links_returns_list_of_dicts(mock_service):
    """find_broken_links returns a list of dicts."""
    from obsidian_mcp.models.vault import BrokenLink

    mock_service.find_broken_links.return_value = [
        BrokenLink(source="a.md", target="Ghost")
    ]
    result = tools_module.find_broken_links()
    assert isinstance(result, list)
    assert isinstance(result[0], dict)


def test_find_broken_links_dict_has_source_and_target(mock_service):
    """find_broken_links dicts contain source and target keys."""
    from obsidian_mcp.models.vault import BrokenLink

    mock_service.find_broken_links.return_value = [
        BrokenLink(source="a.md", target="Ghost")
    ]
    result = tools_module.find_broken_links()
    assert result[0]["source"] == "a.md"
    assert result[0]["target"] == "Ghost"


def test_find_broken_links_empty_when_none(mock_service):
    """find_broken_links returns empty list when service returns none."""
    mock_service.find_broken_links.return_value = []
    assert tools_module.find_broken_links() == []


def test_find_broken_links_defaults(mock_service):
    """find_broken_links defaults to exclude obsidian and trash."""
    mock_service.find_broken_links.return_value = []
    tools_module.find_broken_links()
    mock_service.find_broken_links.assert_called_once_with(
        exclude_obsidian=True, exclude_trash=True
    )


# ---------------------------------------------------------------------------
# find_orphans
# ---------------------------------------------------------------------------


def test_find_orphans_delegates_to_service(mock_service):
    """find_orphans calls _service.find_orphans with the correct arguments."""
    mock_service.find_orphans.return_value = []
    tools_module.find_orphans(exclude_trash=False)
    mock_service.find_orphans.assert_called_once_with(
        exclude_obsidian=True, exclude_trash=False
    )


def test_find_orphans_returns_list_of_dicts(mock_service):
    """find_orphans returns a list of dicts."""
    note_a = _make_note(
        path=Path("/vault/lone.md"),
        relative_path="lone.md",
        frontmatter={},
        body="Lonely",
    )
    mock_service.find_orphans.return_value = [note_a]
    result = tools_module.find_orphans()
    assert isinstance(result, list)
    assert isinstance(result[0], dict)


def test_find_orphans_dict_has_required_keys(mock_service):
    """find_orphans dicts contain path, title, tags, frontmatter, body."""
    note_a = _make_note(
        path=Path("/vault/lone.md"),
        relative_path="lone.md",
        frontmatter={},
        body="Lonely",
    )
    mock_service.find_orphans.return_value = [note_a]
    result = tools_module.find_orphans()
    assert set(result[0].keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_find_orphans_empty_when_none(mock_service):
    """find_orphans returns empty list when service returns none."""
    mock_service.find_orphans.return_value = []
    assert tools_module.find_orphans() == []


def test_find_orphans_defaults(mock_service):
    """find_orphans defaults to exclude obsidian and trash."""
    mock_service.find_orphans.return_value = []
    tools_module.find_orphans()
    mock_service.find_orphans.assert_called_once_with(
        exclude_obsidian=True, exclude_trash=True
    )


# ---------------------------------------------------------------------------
# get_vault_stats
# ---------------------------------------------------------------------------


def test_get_vault_stats_delegates_to_service(mock_service):
    """get_vault_stats calls _service.get_vault_stats with the correct args."""
    from obsidian_mcp.models.vault import Vault

    mock_service.get_vault_stats.return_value = Vault(
        path=Path("/v"),
        note_count=0,
        folder_count=0,
        unique_tags=[],
        broken_links=[],
        orphan_paths=[],
    )
    tools_module.get_vault_stats(exclude_obsidian=False)
    mock_service.get_vault_stats.assert_called_once_with(
        exclude_obsidian=False, exclude_trash=True
    )


def test_get_vault_stats_returns_dict(mock_service):
    """get_vault_stats returns a dict."""
    from obsidian_mcp.models.vault import Vault

    mock_service.get_vault_stats.return_value = Vault(
        path=Path("/v"),
        note_count=5,
        folder_count=2,
        unique_tags=["a", "b"],
        broken_links=[],
        orphan_paths=["x.md"],
    )
    result = tools_module.get_vault_stats()
    assert isinstance(result, dict)


def test_get_vault_stats_dict_has_required_keys(mock_service):
    """get_vault_stats dict contains all expected keys."""
    from obsidian_mcp.models.vault import Vault

    mock_service.get_vault_stats.return_value = Vault(
        path=Path("/v"),
        note_count=5,
        folder_count=2,
        unique_tags=["a"],
        broken_links=[],
        orphan_paths=[],
    )
    result = tools_module.get_vault_stats()
    expected_keys = {
        "note_count",
        "folder_count",
        "tag_count",
        "unique_tags",
        "broken_link_count",
        "broken_links",
        "orphan_count",
        "orphan_paths",
        "attachment_count",
        "unused_attachment_count",
        "unused_attachment_paths",
    }
    assert set(result.keys()) == expected_keys


def test_get_vault_stats_counts_match_properties(mock_service):
    """get_vault_stats computed counts match the underlying list lengths."""
    from obsidian_mcp.models.vault import BrokenLink, Vault

    mock_service.get_vault_stats.return_value = Vault(
        path=Path("/v"),
        note_count=10,
        folder_count=3,
        unique_tags=["a", "b"],
        broken_links=[BrokenLink("x.md", "ghost")],
        orphan_paths=["lone.md"],
    )
    result = tools_module.get_vault_stats()
    assert result["tag_count"] == 2
    assert result["broken_link_count"] == 1
    assert result["orphan_count"] == 1


def test_get_vault_stats_broken_links_serialised(mock_service):
    """get_vault_stats broken_links are serialised to source/target dicts."""
    from obsidian_mcp.models.vault import BrokenLink, Vault

    mock_service.get_vault_stats.return_value = Vault(
        path=Path("/v"),
        note_count=1,
        folder_count=0,
        unique_tags=[],
        broken_links=[BrokenLink("a.md", "Missing")],
        orphan_paths=[],
    )
    result = tools_module.get_vault_stats()
    assert result["broken_links"] == [{"source": "a.md", "target": "Missing"}]


def test_get_vault_stats_defaults(mock_service):
    """get_vault_stats defaults to exclude obsidian and trash."""
    from obsidian_mcp.models.vault import Vault

    mock_service.get_vault_stats.return_value = Vault(
        path=Path("/v"),
        note_count=0,
        folder_count=0,
        unique_tags=[],
        broken_links=[],
        orphan_paths=[],
    )
    tools_module.get_vault_stats()
    mock_service.get_vault_stats.assert_called_once_with(
        exclude_obsidian=True, exclude_trash=True
    )


# ---------------------------------------------------------------------------
# delete_note
# ---------------------------------------------------------------------------


def test_delete_note_delegates_to_service(mock_service):
    """delete_note calls _service.delete_note with path and permanent flag."""
    tools_module.delete_note("note_a.md", permanent=True)
    mock_service.delete_note.assert_called_once_with("note_a.md", permanent=True)


def test_delete_note_defaults_permanent_to_false(mock_service):
    """delete_note defaults permanent to False."""
    tools_module.delete_note("note_a.md")
    mock_service.delete_note.assert_called_once_with("note_a.md", permanent=False)


def test_delete_note_returns_none(mock_service):
    """delete_note returns None."""
    mock_service.delete_note.return_value = None
    result = tools_module.delete_note("note_a.md")
    assert result is None


def test_delete_note_propagates_file_not_found(mock_service):
    """delete_note propagates FileNotFoundError from the service."""
    mock_service.delete_note.side_effect = FileNotFoundError("ghost.md")
    with pytest.raises(FileNotFoundError):
        tools_module.delete_note("ghost.md")


# ---------------------------------------------------------------------------
# move_note
# ---------------------------------------------------------------------------


def test_move_note_delegates_to_service(mock_service):
    """move_note calls _service.move_note with source and destination paths."""
    note_a = _make_note(
        path=Path("/vault/renamed.md"),
        relative_path="renamed.md",
        frontmatter={"title": "Note A"},
        body="Body of A",
    )
    mock_service.move_note.return_value = note_a
    tools_module.move_note("note_a.md", "renamed.md")
    mock_service.move_note.assert_called_once_with("note_a.md", "renamed.md")


def test_move_note_returns_dict(mock_service):
    """move_note returns a dict, not a Note dataclass."""
    note_a = _make_note(
        path=Path("/vault/renamed.md"),
        relative_path="renamed.md",
        frontmatter={"title": "Note A"},
        body="Body of A",
    )
    mock_service.move_note.return_value = note_a
    result = tools_module.move_note("note_a.md", "renamed.md")
    assert isinstance(result, dict)


def test_move_note_dict_has_required_keys(mock_service):
    """move_note dict contains path, title, tags, frontmatter, and body."""
    note_a = _make_note(
        path=Path("/vault/renamed.md"),
        relative_path="renamed.md",
        frontmatter={"title": "Note A"},
        body="Body of A",
    )
    mock_service.move_note.return_value = note_a
    result = tools_module.move_note("note_a.md", "renamed.md")
    assert set(result.keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_move_note_dict_path_field(mock_service):
    """move_note dict 'path' reflects the new vault-relative path."""
    note_a = _make_note(
        path=Path("/vault/renamed.md"),
        relative_path="renamed.md",
        frontmatter={},
        body="body",
    )
    mock_service.move_note.return_value = note_a
    result = tools_module.move_note("note_a.md", "renamed.md")
    assert result["path"] == "renamed.md"


def test_move_note_propagates_file_not_found(mock_service):
    """move_note propagates FileNotFoundError from the service."""
    mock_service.move_note.side_effect = FileNotFoundError("ghost.md")
    with pytest.raises(FileNotFoundError):
        tools_module.move_note("ghost.md", "dest.md")


def test_move_note_propagates_file_exists_error(mock_service):
    """move_note propagates FileExistsError from the service."""
    mock_service.move_note.side_effect = FileExistsError("dest.md")
    with pytest.raises(FileExistsError):
        tools_module.move_note("note_a.md", "dest.md")


# ---------------------------------------------------------------------------
# search_by_tag
# ---------------------------------------------------------------------------


def test_search_by_tag_delegates_to_service(mock_service):
    """search_by_tag calls _service.search_by_tag with the correct arguments."""
    mock_service.search_by_tag.return_value = []
    tools_module.search_by_tag(["python"], match_all=True)
    mock_service.search_by_tag.assert_called_once_with(
        ["python"],
        match_all=True,
        exclude_obsidian=True,
        exclude_trash=True,
    )


def test_search_by_tag_returns_list(mock_service):
    """search_by_tag returns a list."""
    mock_service.search_by_tag.return_value = []
    result = tools_module.search_by_tag(["python"])
    assert isinstance(result, list)


def test_search_by_tag_dict_has_required_keys(mock_service):
    """Each search_by_tag result dict contains path, title, tags, frontmatter, body."""
    note_a = _make_note(
        path=Path("/vault/note_a.md"),
        relative_path="note_a.md",
        frontmatter={"title": "Note A", "tags": ["python"]},
        body="Body of A",
    )
    mock_service.search_by_tag.return_value = [note_a]
    results = tools_module.search_by_tag(["python"])
    for item in results:
        assert set(item.keys()) == {"path", "title", "tags", "frontmatter", "body"}


def test_search_by_tag_path_field(mock_service):
    """search_by_tag result 'path' equals the note's relative_path."""
    note_a = _make_note(
        path=Path("/vault/note_a.md"),
        relative_path="note_a.md",
        frontmatter={"title": "Note A", "tags": ["python"]},
        body="Body of A",
    )
    mock_service.search_by_tag.return_value = [note_a]
    results = tools_module.search_by_tag(["python"])
    assert results[0]["path"] == "note_a.md"


def test_search_by_tag_defaults(mock_service):
    """search_by_tag uses match_all=False and excludes obsidian/trash by default."""
    mock_service.search_by_tag.return_value = []
    tools_module.search_by_tag(["tag"])
    mock_service.search_by_tag.assert_called_once_with(
        ["tag"],
        match_all=False,
        exclude_obsidian=True,
        exclude_trash=True,
    )


def test_search_by_tag_passes_exclude_flags(mock_service):
    """search_by_tag forwards exclude flags to the service."""
    mock_service.search_by_tag.return_value = []
    tools_module.search_by_tag(["tag"], exclude_obsidian=False, exclude_trash=False)
    mock_service.search_by_tag.assert_called_once_with(
        ["tag"],
        match_all=False,
        exclude_obsidian=False,
        exclude_trash=False,
    )


# ---------------------------------------------------------------------------
# get_note_graph
# ---------------------------------------------------------------------------


def test_get_note_graph_delegates_to_service(mock_service):
    """get_note_graph calls _service.get_note_graph with the correct arguments."""
    mock_service.get_note_graph.return_value = {"nodes": [], "edges": []}
    tools_module.get_note_graph("subfolder")
    mock_service.get_note_graph.assert_called_once_with(
        "subfolder",
        exclude_obsidian=True,
        exclude_trash=True,
    )


def test_get_note_graph_returns_dict(mock_service):
    """get_note_graph returns the dict produced by the service."""
    graph = {"nodes": [{"id": "a.md", "exists": True}], "edges": []}
    mock_service.get_note_graph.return_value = graph
    result = tools_module.get_note_graph()
    assert result == graph


def test_get_note_graph_default_relative_path(mock_service):
    """get_note_graph defaults relative_path to an empty string."""
    mock_service.get_note_graph.return_value = {"nodes": [], "edges": []}
    tools_module.get_note_graph()
    mock_service.get_note_graph.assert_called_once_with(
        "",
        exclude_obsidian=True,
        exclude_trash=True,
    )


def test_get_note_graph_passes_exclude_flags(mock_service):
    """get_note_graph forwards exclude flags to the service."""
    mock_service.get_note_graph.return_value = {"nodes": [], "edges": []}
    tools_module.get_note_graph(exclude_obsidian=False, exclude_trash=False)
    mock_service.get_note_graph.assert_called_once_with(
        "",
        exclude_obsidian=False,
        exclude_trash=False,
    )


def test_get_note_graph_propagates_file_not_found(mock_service):
    """get_note_graph propagates FileNotFoundError from the service."""
    mock_service.get_note_graph.side_effect = FileNotFoundError("bad/path")
    with pytest.raises(FileNotFoundError):
        tools_module.get_note_graph("bad/path")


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


# ---------------------------------------------------------------------------
# Attachment tool fixtures helpers
# ---------------------------------------------------------------------------


def _make_attachment_obj(
    relative_path="photo.png", name="photo.png", suffix=".png", size=1024
):
    return _Attachment(
        path=__import__("pathlib").Path(f"/att/{relative_path}"),
        relative_path=relative_path,
        name=name,
        suffix=suffix,
        size=size,
    )


# ---------------------------------------------------------------------------
# list_attachments
# ---------------------------------------------------------------------------


def test_list_attachments_delegates_to_service(mock_service):
    """list_attachments calls service.list_attachments with relative_path."""
    att_a = _make_attachment_obj("photo.png", "photo.png", ".png", 6)
    mock_service.list_attachments.return_value = [att_a]
    result = tools_module.list_attachments("subdir")
    mock_service.list_attachments.assert_called_once_with("subdir")
    assert len(result) == 1


def test_list_attachments_dict_shape(mock_service):
    """list_attachments returns dicts with path, name, suffix, size keys."""
    att_a = _make_attachment_obj("photo.png", "photo.png", ".png", 6)
    mock_service.list_attachments.return_value = [att_a]
    result = tools_module.list_attachments()
    assert set(result[0].keys()) == {"path", "name", "suffix", "size"}


def test_list_attachments_dict_values(mock_service):
    """list_attachments dict values match the Attachment fields."""
    att = _make_attachment_obj("screenshots/s.png", "s.png", ".png", 200)
    mock_service.list_attachments.return_value = [att]
    result = tools_module.list_attachments()
    assert result[0]["path"] == "screenshots/s.png"
    assert result[0]["name"] == "s.png"
    assert result[0]["suffix"] == ".png"
    assert result[0]["size"] == 200


def test_list_attachments_propagates_value_error(mock_service):
    """list_attachments propagates ValueError when attachment_path is None."""
    mock_service.list_attachments.side_effect = ValueError("attachment_path")
    with pytest.raises(ValueError):
        tools_module.list_attachments()


# ---------------------------------------------------------------------------
# get_attachment_info
# ---------------------------------------------------------------------------


def test_get_attachment_info_delegates_to_service(mock_service):
    """get_attachment_info calls service.get_attachment_info."""
    att = _make_attachment_obj("report.pdf", "report.pdf", ".pdf", 512)
    mock_service.get_attachment_info.return_value = att
    tools_module.get_attachment_info("report.pdf")
    mock_service.get_attachment_info.assert_called_once_with("report.pdf")


def test_get_attachment_info_dict_shape(mock_service):
    """get_attachment_info returns a dict with path, name, suffix, size."""
    att = _make_attachment_obj("report.pdf", "report.pdf", ".pdf", 512)
    mock_service.get_attachment_info.return_value = att
    result = tools_module.get_attachment_info("report.pdf")
    assert set(result.keys()) == {"path", "name", "suffix", "size"}
    assert result["name"] == "report.pdf"


def test_get_attachment_info_propagates_file_not_found(mock_service):
    """get_attachment_info propagates FileNotFoundError."""
    mock_service.get_attachment_info.side_effect = FileNotFoundError("ghost.png")
    with pytest.raises(FileNotFoundError):
        tools_module.get_attachment_info("ghost.png")


# ---------------------------------------------------------------------------
# find_unused_attachments
# ---------------------------------------------------------------------------


def test_find_unused_attachments_delegates_to_service(mock_service):
    """find_unused_attachments calls service.find_unused_attachments."""
    mock_service.find_unused_attachments.return_value = []
    tools_module.find_unused_attachments()
    mock_service.find_unused_attachments.assert_called_once_with()


def test_find_unused_attachments_returns_list_of_dicts(mock_service):
    """find_unused_attachments returns a list of dicts."""
    att = _make_attachment_obj("report.pdf", "report.pdf", ".pdf", 100)
    mock_service.find_unused_attachments.return_value = [att]
    result = tools_module.find_unused_attachments()
    assert isinstance(result, list)
    assert set(result[0].keys()) == {"path", "name", "suffix", "size"}


def test_find_unused_attachments_propagates_value_error(mock_service):
    """find_unused_attachments propagates ValueError when unconfigured."""
    mock_service.find_unused_attachments.side_effect = ValueError("attachment_path")
    with pytest.raises(ValueError):
        tools_module.find_unused_attachments()


# ---------------------------------------------------------------------------
# get_vault_stats — attachment fields
# ---------------------------------------------------------------------------


def test_get_vault_stats_includes_attachment_count(mock_service):
    """get_vault_stats dict includes attachment_count."""
    from obsidian_mcp.models.vault import Vault

    vault = Vault(
        path=__import__("pathlib").Path("/vault"),
        note_count=3,
        folder_count=1,
        unique_tags=["tag"],
        broken_links=[],
        orphan_paths=[],
        attachment_count=4,
        unused_attachment_paths=["report.pdf"],
    )
    mock_service.get_vault_stats.return_value = vault
    result = tools_module.get_vault_stats()
    assert result["attachment_count"] == 4
    assert result["unused_attachment_count"] == 1
    assert result["unused_attachment_paths"] == ["report.pdf"]
