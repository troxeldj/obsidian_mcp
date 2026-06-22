"""
Tests for ObsidianService defined in obsidian_mcp.services.obsidian_service.

Covers:
  - list_notes: full vault listing, subdirectory filtering, missing path error
  - get_note: successful read-and-parse, missing file error
  - _parse_note: valid frontmatter, no frontmatter, bad YAML, frontmatter disabled
  - search_notes: basic match, case sensitivity, frontmatter exclusion,
                  max_results cap, unreadable file handling
  - __repr__: string representation
"""

from pathlib import Path
from unittest.mock import patch

import pytest

from obsidian_mcp.models.note import Note
from obsidian_mcp.services.obsidian_service import ObsidianService

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def service(vault_dir, mock_settings):
    """Return an ObsidianService whose vault is the temporary vault_dir.

    Args:
        vault_dir: Fixture providing the root of the temporary vault.
        mock_settings: Fixture providing a mock settings object.

    Returns:
        ObsidianService instance scoped to vault_dir.
    """
    with patch("obsidian_mcp.services.obsidian_service.settings", mock_settings):
        yield ObsidianService()


@pytest.fixture
def service_no_frontmatter(vault_dir, mock_settings):
    """ObsidianService with frontmatter parsing disabled.

    Args:
        vault_dir: Fixture providing the root of the temporary vault.
        mock_settings: Fixture providing a mock settings object.

    Returns:
        ObsidianService instance with enable_frontmatter=False.
    """
    mock_settings.vault.enable_frontmatter = False
    with patch("obsidian_mcp.services.obsidian_service.settings", mock_settings):
        yield ObsidianService()


# ---------------------------------------------------------------------------
# list_notes
# ---------------------------------------------------------------------------


def test_list_notes_returns_all_markdown_files(service, vault_dir):
    """list_notes returns every .md file recursively under the vault root.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    notes = service.list_notes()
    md_files = list(vault_dir.rglob("*.md"))
    assert len(notes) == len(md_files)


def test_list_notes_returns_sorted_paths(service):
    """list_notes returns paths in sorted order.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    notes = service.list_notes()
    assert notes == sorted(notes)


def test_list_notes_returns_path_objects(service):
    """list_notes returns Path objects, not strings.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    notes = service.list_notes()
    assert all(isinstance(n, Path) for n in notes)


def test_list_notes_subdirectory_filtering(service, vault_dir):
    """list_notes restricts results to notes within the given sub-path.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    notes = service.list_notes("subfolder")
    assert all("subfolder" in str(n) for n in notes)
    assert len(notes) == 1


def test_list_notes_raises_for_nonexistent_path(service):
    """list_notes raises FileNotFoundError for an invalid relative path.

    Args:
        service: ObsidianService fixture.

    Returns:
        None

    Raises:
        FileNotFoundError: Always expected when the path does not exist.
    """
    with pytest.raises(FileNotFoundError, match="does-not-exist"):
        service.list_notes("does-not-exist")


def test_list_notes_empty_relative_path_uses_root(service, vault_dir):
    """list_notes with an empty string lists the full vault.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    assert service.list_notes() == service.list_notes("")


def test_list_notes_excludes_obsidian_folder_by_default(service, vault_dir):
    """list_notes excludes notes inside .obsidian/ by default.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    obsidian_dir = vault_dir / ".obsidian"
    obsidian_dir.mkdir()
    (obsidian_dir / "config.md").write_text("obsidian config", encoding="utf-8")
    notes = service.list_notes()
    assert not any(".obsidian" in str(n) for n in notes)


def test_list_notes_includes_obsidian_when_disabled(service, vault_dir):
    """list_notes includes .obsidian/ notes when exclude_obsidian=False.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    obsidian_dir = vault_dir / ".obsidian"
    obsidian_dir.mkdir(exist_ok=True)
    (obsidian_dir / "config.md").write_text("obsidian config", encoding="utf-8")
    notes = service.list_notes(exclude_obsidian=False)
    assert any(".obsidian" in str(n) for n in notes)


def test_list_notes_excludes_trash_folder_by_default(service, vault_dir):
    """list_notes excludes notes inside .trash/ by default.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    trash_dir = vault_dir / ".trash"
    trash_dir.mkdir()
    (trash_dir / "deleted.md").write_text("deleted note", encoding="utf-8")
    notes = service.list_notes()
    assert not any(".trash" in str(n) for n in notes)


def test_list_notes_includes_trash_when_disabled(service, vault_dir):
    """list_notes includes .trash/ notes when exclude_trash=False.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    trash_dir = vault_dir / ".trash"
    trash_dir.mkdir(exist_ok=True)
    (trash_dir / "deleted.md").write_text("deleted note", encoding="utf-8")
    notes = service.list_notes(exclude_trash=False)
    assert any(".trash" in str(n) for n in notes)


# ---------------------------------------------------------------------------
# get_note
# ---------------------------------------------------------------------------


def test_get_note_returns_note_object(service):
    """get_note returns a Note instance for a valid relative path.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    note = service.get_note("note1.md")
    assert isinstance(note, Note)


def test_get_note_has_correct_relative_path(service):
    """get_note populates the relative_path field correctly.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    note = service.get_note("note1.md")
    assert note.relative_path == "note1.md"


def test_get_note_frontmatter_parsed(service):
    """get_note populates frontmatter from the YAML block.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    note = service.get_note("note1.md")
    assert note.frontmatter.get("title") == "First Note"
    assert "python" in note.tags


def test_get_note_subfolder(service):
    """get_note works for notes in nested subdirectories.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    note = service.get_note("subfolder/note3.md")
    assert note.frontmatter.get("title") == "Subfolder Note"


def test_get_note_raises_for_missing_note(service):
    """get_note raises FileNotFoundError when the path does not exist.

    Args:
        service: ObsidianService fixture.

    Returns:
        None

    Raises:
        FileNotFoundError: Always expected for missing notes.
    """
    with pytest.raises(FileNotFoundError, match="ghost.md"):
        service.get_note("ghost.md")


# ---------------------------------------------------------------------------
# _parse_note
# ---------------------------------------------------------------------------


def test_parse_note_extracts_frontmatter(service, vault_dir):
    """_parse_note extracts YAML frontmatter into a dict.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    path = vault_dir / "note1.md"
    note = service._parse_note(path, path.read_text(encoding="utf-8"))
    assert note.frontmatter == {"title": "First Note", "tags": ["python", "testing"]}


def test_parse_note_body_excludes_frontmatter_block(service, vault_dir):
    """_parse_note strips the YAML block so body starts after the closing ---.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    path = vault_dir / "note1.md"
    note = service._parse_note(path, path.read_text(encoding="utf-8"))
    assert "---" not in note.body
    assert "Body of note 1" in note.body


def test_parse_note_no_frontmatter_body_is_full_text(service, vault_dir):
    """_parse_note sets body to the full text when no frontmatter block exists.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    path = vault_dir / "note2.md"
    raw = path.read_text(encoding="utf-8")
    note = service._parse_note(path, raw)
    assert note.frontmatter == {}
    assert note.body == raw


def test_parse_note_raw_field_preserved(service, vault_dir):
    """_parse_note stores the unmodified raw file content.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    path = vault_dir / "note1.md"
    raw = path.read_text(encoding="utf-8")
    note = service._parse_note(path, raw)
    assert note.raw == raw


def test_parse_note_invalid_yaml_logs_warning(service, vault_dir):
    """_parse_note logs a warning and uses empty frontmatter for bad YAML.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    path = vault_dir / "bad_frontmatter.md"
    raw = path.read_text(encoding="utf-8")
    with patch("obsidian_mcp.services.obsidian_service.logger") as mock_log:
        note = service._parse_note(path, raw)
        mock_log.warning.assert_called_once()
    assert note.frontmatter == {}


def test_parse_note_frontmatter_disabled_treats_all_as_body(
    service_no_frontmatter, vault_dir
):
    """_parse_note skips frontmatter parsing when enable_frontmatter is False.

    Args:
        service_no_frontmatter: ObsidianService with frontmatter disabled.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    path = vault_dir / "note1.md"
    raw = path.read_text(encoding="utf-8")
    note = service_no_frontmatter._parse_note(path, raw)
    assert note.frontmatter == {}
    assert note.body == raw


def test_parse_note_relative_path_computed_correctly(service, vault_dir):
    """_parse_note computes relative_path relative to the vault root.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    path = vault_dir / "subfolder" / "note3.md"
    note = service._parse_note(path, path.read_text(encoding="utf-8"))
    assert note.relative_path == str(Path("subfolder") / "note3.md")


def test_parse_note_single_string_tag(service, vault_dir):
    """_parse_note correctly handles a single-string (non-list) tag value.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    path = vault_dir / "subfolder" / "note3.md"
    note = service._parse_note(path, path.read_text(encoding="utf-8"))
    assert note.tags == ["special"]


# ---------------------------------------------------------------------------
# search_notes
# ---------------------------------------------------------------------------


def test_search_notes_returns_matching_notes(service):
    """search_notes returns notes whose content contains the query.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    results = service.search_notes("Body of note 1")
    paths = [note.relative_path for note, _ in results]
    assert "note1.md" in paths


def test_search_notes_returns_matching_lines(service):
    """search_notes includes only the lines that contain the query string.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    results = service.search_notes("Body of note 1")
    note, lines = results[0]
    assert all("Body of note 1" in line for line in lines)


def test_search_notes_case_insensitive_by_default(service):
    """search_notes is case-insensitive unless case_sensitive=True.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    results_lower = service.search_notes("body of note 1")
    results_upper = service.search_notes("BODY OF NOTE 1")
    assert len(results_lower) == len(results_upper)


def test_search_notes_case_sensitive_mode(service):
    """search_notes with case_sensitive=True does not match wrong case.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    results = service.search_notes("BODY OF NOTE 1", case_sensitive=True)
    paths = [note.relative_path for note, _ in results]
    assert "note1.md" not in paths


def test_search_notes_includes_frontmatter_by_default(service):
    """search_notes searches frontmatter text when include_frontmatter=True.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    results = service.search_notes("First Note")
    paths = [note.relative_path for note, _ in results]
    assert "note1.md" in paths


def test_search_notes_excludes_frontmatter(service):
    """search_notes skips frontmatter text when include_frontmatter=False.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    # "First Note" only appears in the frontmatter of note1.md
    results = service.search_notes("First Note", include_frontmatter=False)
    paths = [note.relative_path for note, _ in results]
    assert "note1.md" not in paths


def test_search_notes_max_results_respected(service, mock_settings):
    """search_notes stops after returning max_results matches.

    Args:
        service: ObsidianService fixture.
        mock_settings: Mock settings with configurable max_results.

    Returns:
        None
    """
    mock_settings.search.max_results = 1
    results = service.search_notes("note")
    assert len(results) <= 1


def test_search_notes_no_results_for_missing_query(service):
    """search_notes returns an empty list when no notes match.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    results = service.search_notes("xyzzy_no_match_at_all_12345")
    assert results == []


def test_search_notes_unreadable_file_is_skipped(service, vault_dir):
    """search_notes logs a warning and skips a note that raises OSError.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    bad_path = vault_dir / "unreadable.md"
    bad_path.write_text("unique_unreadable_content", encoding="utf-8")

    original_read_text = Path.read_text

    def _patched_read_text(self, *args, **kwargs):
        if self == bad_path:
            raise OSError("permission denied")
        return original_read_text(self, *args, **kwargs)

    with (
        patch("obsidian_mcp.services.obsidian_service.logger") as mock_log,
        patch.object(Path, "read_text", _patched_read_text),
    ):
        results = service.search_notes("unique_unreadable_content")
        mock_log.warning.assert_called()

    paths = [note.relative_path for note, _ in results]
    assert "unreadable.md" not in paths


def test_search_notes_excludes_obsidian_by_default(service, vault_dir):
    """search_notes does not return results from .obsidian/ by default.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    obsidian_dir = vault_dir / ".obsidian"
    obsidian_dir.mkdir()
    (obsidian_dir / "config.md").write_text(
        "unique_obsidian_content_xyz", encoding="utf-8"
    )
    results = service.search_notes("unique_obsidian_content_xyz")
    paths = [note.relative_path for note, _ in results]
    assert not any(".obsidian" in p for p in paths)


def test_search_notes_includes_obsidian_when_disabled(service, vault_dir):
    """search_notes returns .obsidian/ results when exclude_obsidian=False.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    obsidian_dir = vault_dir / ".obsidian"
    obsidian_dir.mkdir(exist_ok=True)
    (obsidian_dir / "config.md").write_text(
        "unique_obsidian_content_xyz", encoding="utf-8"
    )
    results = service.search_notes(
        "unique_obsidian_content_xyz", exclude_obsidian=False
    )
    paths = [note.relative_path for note, _ in results]
    assert any(".obsidian" in p for p in paths)


def test_search_notes_excludes_trash_by_default(service, vault_dir):
    """search_notes does not return results from .trash/ by default.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    trash_dir = vault_dir / ".trash"
    trash_dir.mkdir()
    (trash_dir / "deleted.md").write_text("unique_trash_content_xyz", encoding="utf-8")
    results = service.search_notes("unique_trash_content_xyz")
    paths = [note.relative_path for note, _ in results]
    assert not any(".trash" in p for p in paths)


def test_search_notes_includes_trash_when_disabled(service, vault_dir):
    """search_notes returns .trash/ results when exclude_trash=False.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    trash_dir = vault_dir / ".trash"
    trash_dir.mkdir(exist_ok=True)
    (trash_dir / "deleted.md").write_text("unique_trash_content_xyz", encoding="utf-8")
    results = service.search_notes("unique_trash_content_xyz", exclude_trash=False)
    paths = [note.relative_path for note, _ in results]
    assert any(".trash" in p for p in paths)


def test_search_notes_result_is_list_of_tuples(service):
    """search_notes returns a list of (Note, list[str]) tuples.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    results = service.search_notes("body")
    for item in results:
        assert isinstance(item, tuple)
        note, lines = item
        assert isinstance(note, Note)
        assert isinstance(lines, list)


# ---------------------------------------------------------------------------
# _serialize
# ---------------------------------------------------------------------------


def test_serialize_no_frontmatter_returns_body_only(service):
    """_serialize with an empty frontmatter dict returns just the body."""
    result = service._serialize("Hello world", {})
    assert result == "Hello world"


def test_serialize_with_frontmatter_includes_yaml_block(service):
    """_serialize with frontmatter wraps it in --- delimiters before the body."""
    result = service._serialize("Body", {"title": "My Note"})
    assert result.startswith("---\n")
    assert "title: My Note" in result
    assert result.endswith("Body")


def test_serialize_frontmatter_preceded_before_body(service):
    """_serialize places the frontmatter block before the body text."""
    result = service._serialize("Body text", {"key": "val"})
    fm_end = result.index("---\n", 1)  # second --- delimiter
    assert result[fm_end:].endswith("Body text")


# ---------------------------------------------------------------------------
# create_note
# ---------------------------------------------------------------------------


def test_create_note_creates_file_on_disk(service, vault_dir):
    """create_note writes a new file at the given vault-relative path."""
    service.create_note("new_note.md", "Hello world")
    assert (vault_dir / "new_note.md").exists()


def test_create_note_returns_note_object(service):
    """create_note returns a Note dataclass instance."""
    note = service.create_note("created.md", "Body")
    assert isinstance(note, Note)


def test_create_note_body_is_written(service, vault_dir):
    """create_note writes the given body text to disk."""
    service.create_note("body_check.md", "My body text")
    assert "My body text" in (vault_dir / "body_check.md").read_text(encoding="utf-8")


def test_create_note_with_frontmatter_writes_yaml_block(service, vault_dir):
    """create_note writes a YAML frontmatter block when frontmatter is provided."""
    service.create_note("fm_note.md", "Body", frontmatter={"title": "FM Note"})
    raw = (vault_dir / "fm_note.md").read_text(encoding="utf-8")
    assert "title: FM Note" in raw
    assert raw.startswith("---")


def test_create_note_without_frontmatter_has_no_yaml_block(service, vault_dir):
    """create_note omits the frontmatter block when frontmatter is None."""
    service.create_note("no_fm.md", "Plain body")
    raw = (vault_dir / "no_fm.md").read_text(encoding="utf-8")
    assert "---" not in raw


def test_create_note_creates_parent_directories(service, vault_dir):
    """create_note creates intermediate directories as needed."""
    service.create_note("deep/nested/note.md", "Nested")
    assert (vault_dir / "deep" / "nested" / "note.md").exists()


def test_create_note_raises_if_note_exists(service):
    """create_note raises FileExistsError when the path already exists."""
    with pytest.raises(FileExistsError, match="note1.md"):
        service.create_note("note1.md", "Duplicate")


def test_create_note_relative_path_correct(service):
    """create_note returns a Note with the correct vault-relative path."""
    note = service.create_note("subfolder/new.md", "Body")
    assert note.relative_path == str(Path("subfolder") / "new.md")


# ---------------------------------------------------------------------------
# append_to_note
# ---------------------------------------------------------------------------


def test_append_to_note_adds_content(service, vault_dir):
    """append_to_note writes the appended content to the file."""
    service.append_to_note("note2.md", "Appended line")
    raw = (vault_dir / "note2.md").read_text(encoding="utf-8")
    assert "Appended line" in raw


def test_append_to_note_preserves_existing_content(service, vault_dir):
    """append_to_note does not remove or overwrite existing file content."""
    original = (vault_dir / "note2.md").read_text(encoding="utf-8")
    service.append_to_note("note2.md", "Extra")
    updated = (vault_dir / "note2.md").read_text(encoding="utf-8")
    assert original.rstrip() in updated


def test_append_to_note_adds_newline_separator(service, vault_dir):
    """append_to_note inserts a newline when the file does not end with one."""
    (vault_dir / "no_newline.md").write_text("No newline at end", encoding="utf-8")
    service.append_to_note("no_newline.md", "Appended")
    raw = (vault_dir / "no_newline.md").read_text(encoding="utf-8")
    assert "No newline at end\nAppended" in raw


def test_append_to_note_no_double_newline_when_file_ends_with_newline(
    service, vault_dir
):
    """append_to_note does not add an extra newline when file already ends with one."""
    (vault_dir / "with_newline.md").write_text("Content\n", encoding="utf-8")
    service.append_to_note("with_newline.md", "More")
    raw = (vault_dir / "with_newline.md").read_text(encoding="utf-8")
    assert "Content\nMore" in raw
    assert "Content\n\nMore" not in raw


def test_append_to_note_returns_note_object(service):
    """append_to_note returns a Note dataclass instance."""
    note = service.append_to_note("note2.md", "Appended")
    assert isinstance(note, Note)


def test_append_to_note_raises_for_missing_note(service):
    """append_to_note raises FileNotFoundError when the note does not exist."""
    with pytest.raises(FileNotFoundError, match="ghost.md"):
        service.append_to_note("ghost.md", "Content")


# ---------------------------------------------------------------------------
# update_note
# ---------------------------------------------------------------------------


def test_update_note_overwrites_body(service, vault_dir):
    """update_note replaces the existing body with the new body text."""
    service.update_note("note2.md", "Brand new body")
    raw = (vault_dir / "note2.md").read_text(encoding="utf-8")
    assert "Brand new body" in raw
    assert "Just plain body" not in raw


def test_update_note_returns_note_object(service):
    """update_note returns a Note dataclass instance."""
    note = service.update_note("note2.md", "Updated")
    assert isinstance(note, Note)


def test_update_note_preserves_frontmatter_when_none(service, vault_dir):
    """update_note keeps existing frontmatter intact when frontmatter=None."""
    note = service.update_note("note1.md", "New body", frontmatter=None)
    assert note.frontmatter.get("title") == "First Note"


def test_update_note_replaces_frontmatter_when_provided(service, vault_dir):
    """update_note overwrites frontmatter with the supplied dict."""
    note = service.update_note("note1.md", "Body", frontmatter={"title": "Replaced"})
    assert note.frontmatter.get("title") == "Replaced"
    assert "python" not in note.tags


def test_update_note_clears_frontmatter_when_empty_dict(service, vault_dir):
    """update_note removes the frontmatter block when an empty dict is passed."""
    note = service.update_note("note1.md", "Body", frontmatter={})
    assert note.frontmatter == {}
    raw = (vault_dir / "note1.md").read_text(encoding="utf-8")
    assert "---" not in raw


def test_update_note_raises_for_missing_note(service):
    """update_note raises FileNotFoundError when the note does not exist."""
    with pytest.raises(FileNotFoundError, match="ghost.md"):
        service.update_note("ghost.md", "Body")


# ---------------------------------------------------------------------------
# get_links
# ---------------------------------------------------------------------------


def test_get_links_returns_list(service):
    """get_links returns a list of strings."""
    result = service.get_links("links_note.md")
    assert isinstance(result, list)
    assert all(isinstance(t, str) for t in result)


def test_get_links_extracts_simple_wikilink(service):
    """get_links captures a bare [[target]] link."""
    result = service.get_links("links_note.md")
    assert "note1" in result


def test_get_links_extracts_path_wikilink(service):
    """get_links captures a path-based [[folder/note|Alias]] link, stripping the alias."""
    result = service.get_links("links_note.md")
    assert "subfolder/note3" in result


def test_get_links_extracts_all_wikilinks(service):
    """get_links returns every wikilink in the note, including external-only targets."""
    result = service.get_links("links_note.md")
    assert "External" in result


def test_get_links_no_links_returns_empty(service, vault_dir):
    """get_links returns an empty list for a note with no wikilinks."""
    result = service.get_links("note2.md")
    assert result == []


def test_get_links_raises_for_missing_note(service):
    """get_links raises FileNotFoundError for a non-existent note."""
    with pytest.raises(FileNotFoundError):
        service.get_links("ghost.md")


# ---------------------------------------------------------------------------
# get_backlinks
# ---------------------------------------------------------------------------


def test_get_backlinks_returns_list(service):
    """get_backlinks returns a list of strings."""
    result = service.get_backlinks("note1.md")
    assert isinstance(result, list)
    assert all(isinstance(p, str) for p in result)


def test_get_backlinks_finds_linking_note(service):
    """get_backlinks includes notes that contain a wikilink to the target."""
    result = service.get_backlinks("note1.md")
    assert "links_note.md" in result


def test_get_backlinks_path_link_matches(service):
    """get_backlinks resolves path-based wikilinks like [[subfolder/note3]]."""
    result = service.get_backlinks("subfolder/note3.md")
    assert "links_note.md" in result


def test_get_backlinks_excludes_self(service):
    """get_backlinks never includes the target note itself."""
    result = service.get_backlinks("links_note.md")
    assert "links_note.md" not in result


def test_get_backlinks_no_backlinks_returns_empty(service):
    """get_backlinks returns an empty list when no notes link to the target."""
    result = service.get_backlinks("bad_frontmatter.md")
    assert result == []


def test_get_backlinks_raises_for_missing_note(service):
    """get_backlinks raises FileNotFoundError for a non-existent target note."""
    with pytest.raises(FileNotFoundError):
        service.get_backlinks("ghost.md")


# ---------------------------------------------------------------------------
# __repr__
# ---------------------------------------------------------------------------


def test_repr_contains_vault_path(service, vault_dir):
    """__repr__ includes the vault path in the string representation.

    Args:
        service: ObsidianService fixture.
        vault_dir: Temporary vault directory fixture.

    Returns:
        None
    """
    assert str(vault_dir) in repr(service)


def test_repr_format(service):
    """__repr__ starts with 'ObsidianService('.

    Args:
        service: ObsidianService fixture.

    Returns:
        None
    """
    assert repr(service).startswith("ObsidianService(")
