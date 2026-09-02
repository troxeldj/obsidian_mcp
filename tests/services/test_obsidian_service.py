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
# update_frontmatter
# ---------------------------------------------------------------------------


def test_update_frontmatter_adds_new_key(service, vault_dir):
    """update_frontmatter adds a key not present in the existing frontmatter."""
    note = service.update_frontmatter("note1.md", {"status": "done"})
    assert note.frontmatter["status"] == "done"


def test_update_frontmatter_replaces_existing_key(service, vault_dir):
    """update_frontmatter replaces the value of an existing key."""
    note = service.update_frontmatter("note1.md", {"title": "New Title"})
    assert note.frontmatter["title"] == "New Title"


def test_update_frontmatter_removes_key_when_none(service, vault_dir):
    """update_frontmatter removes a key when its value in updates is None."""
    note = service.update_frontmatter("note1.md", {"title": None})
    assert "title" not in note.frontmatter


def test_update_frontmatter_preserves_body(service, vault_dir):
    """update_frontmatter does not modify the note body."""
    original_body = service.get_note("note1.md").body
    note = service.update_frontmatter("note1.md", {"status": "draft"})
    assert note.body == original_body


def test_update_frontmatter_preserves_untouched_keys(service, vault_dir):
    """update_frontmatter leaves keys not mentioned in updates unchanged."""
    note = service.update_frontmatter("note1.md", {"status": "done"})
    assert note.frontmatter.get("title") == "First Note"
    assert "python" in note.tags


def test_update_frontmatter_returns_note(service):
    """update_frontmatter returns a Note dataclass instance."""
    from obsidian_mcp.models.note import Note

    note = service.update_frontmatter("note1.md", {"x": 1})
    assert isinstance(note, Note)


def test_update_frontmatter_persists_to_disk(service, vault_dir):
    """update_frontmatter writes the updated frontmatter to disk."""
    service.update_frontmatter("note1.md", {"status": "published"})
    raw = (vault_dir / "note1.md").read_text(encoding="utf-8")
    assert "status: published" in raw


def test_update_frontmatter_none_removes_from_disk(service, vault_dir):
    """update_frontmatter with None value removes the key from the on-disk file."""
    service.update_frontmatter("note1.md", {"title": None})
    raw = (vault_dir / "note1.md").read_text(encoding="utf-8")
    assert "title:" not in raw


def test_update_frontmatter_raises_for_missing_note(service):
    """update_frontmatter raises FileNotFoundError when the note does not exist."""
    with pytest.raises(FileNotFoundError, match="ghost.md"):
        service.update_frontmatter("ghost.md", {"key": "value"})


def test_update_frontmatter_on_note_without_frontmatter(service, vault_dir):
    """update_frontmatter creates a frontmatter block on a note that had none."""
    note = service.update_frontmatter("note2.md", {"title": "Added"})
    assert note.frontmatter["title"] == "Added"
    raw = (vault_dir / "note2.md").read_text(encoding="utf-8")
    assert "title: Added" in raw


# ---------------------------------------------------------------------------
# list_tags
# ---------------------------------------------------------------------------


def test_list_tags_returns_list_by_default(service):
    """list_tags returns a list of strings when include_counts is False."""
    result = service.list_tags()
    assert isinstance(result, list)
    assert all(isinstance(t, str) for t in result)


def test_list_tags_returns_sorted_list(service):
    """list_tags returns tags in alphabetical order."""
    result = service.list_tags()
    assert result == sorted(result)


def test_list_tags_includes_known_tags(service):
    """list_tags includes tags from frontmatter across the vault."""
    result = service.list_tags()
    assert "python" in result
    assert "testing" in result
    assert "special" in result


def test_list_tags_returns_unique_tags(service):
    """list_tags returns each tag only once even if it appears in multiple notes."""
    result = service.list_tags()
    assert len(result) == len(set(result))


def test_list_tags_with_counts_returns_dict(service):
    """list_tags with include_counts=True returns a dict."""
    result = service.list_tags(include_counts=True)
    assert isinstance(result, dict)


def test_list_tags_counts_are_integers(service):
    """list_tags count values are integers."""
    result = service.list_tags(include_counts=True)
    assert all(isinstance(v, int) for v in result.values())


def test_list_tags_count_reflects_note_frequency(service, vault_dir):
    """list_tags count for a tag equals the number of notes containing it."""
    # note1.md and multi_tag_note.md both have 'python'
    result = service.list_tags(include_counts=True)
    assert result.get("python", 0) >= 2


def test_list_tags_empty_vault(service, vault_dir):
    """list_tags returns an empty list for a vault with no tagged notes."""
    for f in vault_dir.rglob("*.md"):
        f.write_text("No tags here.", encoding="utf-8")
    result = service.list_tags()
    assert result == []


def test_list_tags_excludes_trash_by_default(service, vault_dir):
    """list_tags does not count tags from notes inside .trash/."""
    trash = vault_dir / ".trash"
    trash.mkdir()
    (trash / "t.md").write_text("---\ntags: [trashonly]\n---\nbody", encoding="utf-8")
    result = service.list_tags()
    assert "trashonly" not in result


def test_list_tags_includes_trash_when_disabled(service, vault_dir):
    """list_tags includes tags from .trash/ when exclude_trash=False."""
    trash = vault_dir / ".trash"
    trash.mkdir(exist_ok=True)
    (trash / "t.md").write_text("---\ntags: [trashonly]\n---\nbody", encoding="utf-8")
    result = service.list_tags(exclude_trash=False)
    assert "trashonly" in result


def test_list_tags_skips_unreadable_files(service, vault_dir):
    """list_tags logs a warning and skips files it cannot read."""
    bad = vault_dir / "unreadable_tags.md"
    bad.write_text("---\ntags: [uniquetag_xyz]\n---\nbody", encoding="utf-8")
    original_read_text = Path.read_text

    def _patched(self, *args, **kwargs):
        if self == bad:
            raise OSError("permission denied")
        return original_read_text(self, *args, **kwargs)

    with (
        patch("obsidian_mcp.services.obsidian_service.logger") as mock_log,
        patch.object(Path, "read_text", _patched),
    ):
        result = service.list_tags()
        mock_log.warning.assert_called()

    assert "uniquetag_xyz" not in result


# ---------------------------------------------------------------------------
# get_notes_by_tag
# ---------------------------------------------------------------------------


def test_get_notes_by_tag_returns_list(service):
    """get_notes_by_tag returns a list."""
    result = service.get_notes_by_tag("python")
    assert isinstance(result, list)


def test_get_notes_by_tag_returns_matching_notes(service):
    """get_notes_by_tag returns notes that contain the tag."""
    result = service.get_notes_by_tag("python")
    paths = [n.relative_path for n in result]
    assert "note1.md" in paths


def test_get_notes_by_tag_case_insensitive(service):
    """get_notes_by_tag matches tags case-insensitively."""
    lower = service.get_notes_by_tag("python")
    upper = service.get_notes_by_tag("PYTHON")
    assert len(lower) == len(upper)


def test_get_notes_by_tag_no_match_returns_empty(service):
    """get_notes_by_tag returns an empty list when no notes have the tag."""
    result = service.get_notes_by_tag("xyzzy_no_such_tag")
    assert result == []


def test_get_notes_by_tag_returns_note_objects(service):
    """get_notes_by_tag returns Note dataclass instances."""
    from obsidian_mcp.models.note import Note

    result = service.get_notes_by_tag("python")
    assert all(isinstance(n, Note) for n in result)


def test_get_notes_by_tag_excludes_trash_by_default(service, vault_dir):
    """get_notes_by_tag does not return notes from .trash/."""
    trash = vault_dir / ".trash"
    trash.mkdir()
    (trash / "t.md").write_text("---\ntags: [trashonly]\n---\nbody", encoding="utf-8")
    result = service.get_notes_by_tag("trashonly")
    assert result == []


def test_get_notes_by_tag_matches_inline_tags(service, vault_dir):
    """get_notes_by_tag finds inline #tag tokens in the note body."""
    (vault_dir / "inline_only.md").write_text(
        "Content with #inlinetag here.", encoding="utf-8"
    )
    result = service.get_notes_by_tag("inlinetag")
    paths = [n.relative_path for n in result]
    assert "inline_only.md" in paths


# ---------------------------------------------------------------------------
# delete_note
# ---------------------------------------------------------------------------


def test_delete_note_soft_moves_to_trash(service, vault_dir):
    """delete_note (permanent=False) moves the file into .trash/."""
    service.delete_note("note2.md")
    assert not (vault_dir / "note2.md").exists()
    assert (vault_dir / ".trash" / "note2.md").exists()


def test_delete_note_soft_creates_trash_dir(service, vault_dir):
    """delete_note creates the .trash/ directory if it does not exist."""
    assert not (vault_dir / ".trash").exists()
    service.delete_note("note2.md")
    assert (vault_dir / ".trash").is_dir()


def test_delete_note_soft_preserves_subdirectory_structure(service, vault_dir):
    """delete_note preserves the relative subdirectory structure inside .trash/."""
    service.delete_note("subfolder/note3.md")
    assert (vault_dir / ".trash" / "subfolder" / "note3.md").exists()


def test_delete_note_permanent_removes_file(service, vault_dir):
    """delete_note with permanent=True deletes the file from disk."""
    service.delete_note("note2.md", permanent=True)
    assert not (vault_dir / "note2.md").exists()


def test_delete_note_permanent_does_not_create_trash(service, vault_dir):
    """delete_note with permanent=True does not create a .trash/ directory."""
    service.delete_note("note2.md", permanent=True)
    assert not (vault_dir / ".trash").exists()


def test_delete_note_raises_for_missing_note(service):
    """delete_note raises FileNotFoundError when the note does not exist."""
    with pytest.raises(FileNotFoundError, match="ghost.md"):
        service.delete_note("ghost.md")


def test_delete_note_soft_is_default(service, vault_dir):
    """delete_note defaults to a soft delete (permanent=False)."""
    service.delete_note("note2.md")
    assert (vault_dir / ".trash" / "note2.md").exists()


# ---------------------------------------------------------------------------
# move_note
# ---------------------------------------------------------------------------


def test_move_note_moves_file_to_new_path(service, vault_dir):
    """move_note creates the file at the new path."""
    service.move_note("note2.md", "renamed.md")
    assert (vault_dir / "renamed.md").exists()


def test_move_note_removes_original_file(service, vault_dir):
    """move_note removes the file from its original location."""
    service.move_note("note2.md", "renamed.md")
    assert not (vault_dir / "note2.md").exists()


def test_move_note_returns_note_object(service):
    """move_note returns a Note dataclass for the relocated file."""
    note = service.move_note("note2.md", "renamed.md")
    from obsidian_mcp.models.note import Note

    assert isinstance(note, Note)


def test_move_note_relative_path_updated(service):
    """move_note returns a Note whose relative_path reflects the new location."""
    note = service.move_note("note2.md", "renamed.md")
    assert note.relative_path == "renamed.md"


def test_move_note_creates_parent_directories(service, vault_dir):
    """move_note creates intermediate directories for the destination path."""
    service.move_note("note2.md", "new/dir/note2.md")
    assert (vault_dir / "new" / "dir" / "note2.md").exists()


def test_move_note_raises_for_missing_source(service):
    """move_note raises FileNotFoundError when the source note does not exist."""
    with pytest.raises(FileNotFoundError, match="ghost.md"):
        service.move_note("ghost.md", "dest.md")


def test_move_note_raises_if_destination_exists(service):
    """move_note raises FileExistsError when the destination path already exists."""
    with pytest.raises(FileExistsError, match="note1.md"):
        service.move_note("note2.md", "note1.md")


def test_move_note_updates_stem_wikilinks(service, vault_dir):
    """move_note rewrites [[old-stem]] links in other notes to [[new-stem]]."""
    # links_note.md contains [[note1]]
    service.move_note("note1.md", "note1_renamed.md")
    raw = (vault_dir / "links_note.md").read_text(encoding="utf-8")
    assert "[[note1_renamed]]" in raw
    assert "[[note1]]" not in raw


def test_move_note_updates_path_wikilinks(service, vault_dir):
    """move_note rewrites [[folder/old]] path-based links to the new location."""
    # links_note.md contains [[subfolder/note3|Alias]]
    service.move_note("subfolder/note3.md", "subfolder/note3_new.md")
    raw = (vault_dir / "links_note.md").read_text(encoding="utf-8")
    assert "note3_new" in raw


def test_move_note_does_not_touch_unrelated_notes(service, vault_dir):
    """move_note does not modify notes that do not reference the moved note."""
    original = (vault_dir / "note2.md").read_text(encoding="utf-8")
    service.move_note("note1.md", "note1_new.md")
    updated = (vault_dir / "note2.md").read_text(encoding="utf-8")
    assert original == updated


def test_move_note_skips_unreadable_files_during_link_update(service, vault_dir):
    """move_note logs a warning and skips files it cannot read during link rewriting."""
    original_read_text = Path.read_text

    def _patched(self, *args, **kwargs):
        if self.name == "links_note.md":
            raise OSError("permission denied")
        return original_read_text(self, *args, **kwargs)

    with (
        patch("obsidian_mcp.services.obsidian_service.logger") as mock_log,
        patch.object(Path, "read_text", _patched),
    ):
        service.move_note("note1.md", "note1_new.md")
        mock_log.warning.assert_called()


# ---------------------------------------------------------------------------
# search_by_tag
# ---------------------------------------------------------------------------


def test_search_by_tag_returns_matching_notes(service):
    """search_by_tag returns notes that contain any of the specified tags."""
    results = service.search_by_tag(["python"])
    paths = [n.relative_path for n in results]
    assert "note1.md" in paths


def test_search_by_tag_case_insensitive(service):
    """search_by_tag matches tags case-insensitively."""
    results_lower = service.search_by_tag(["python"])
    results_upper = service.search_by_tag(["PYTHON"])
    assert len(results_lower) == len(results_upper)


def test_search_by_tag_any_match_by_default(service):
    """search_by_tag returns notes matching *any* tag when match_all=False."""
    results = service.search_by_tag(["python", "special"])
    paths = [n.relative_path for n in results]
    assert "note1.md" in paths
    assert "subfolder/note3.md" in paths


def test_search_by_tag_match_all(service):
    """search_by_tag with match_all=True only returns notes with all tags."""
    results = service.search_by_tag(["python", "testing"], match_all=True)
    paths = [n.relative_path for n in results]
    assert "note1.md" in paths


def test_search_by_tag_match_all_excludes_partial(service):
    """search_by_tag with match_all=True excludes notes with only some tags."""
    # note1 has [python, testing]; special is only in note3
    results = service.search_by_tag(["python", "special"], match_all=True)
    paths = [n.relative_path for n in results]
    assert "note1.md" not in paths
    assert "subfolder/note3.md" not in paths


def test_search_by_tag_returns_notes(service):
    """search_by_tag returns Note dataclass instances."""
    from obsidian_mcp.models.note import Note

    results = service.search_by_tag(["python"])
    assert all(isinstance(n, Note) for n in results)


def test_search_by_tag_no_match_returns_empty(service):
    """search_by_tag returns an empty list when no notes have the given tag."""
    results = service.search_by_tag(["xyzzy_nonexistent_tag"])
    assert results == []


def test_search_by_tag_matches_inline_tags(service, vault_dir):
    """search_by_tag finds inline #tag tokens in the note body."""
    (vault_dir / "inline_tag_note.md").write_text(
        "Content with #mytag inline.", encoding="utf-8"
    )
    results = service.search_by_tag(["mytag"])
    paths = [n.relative_path for n in results]
    assert "inline_tag_note.md" in paths


def test_search_by_tag_excludes_trash_by_default(service, vault_dir):
    """search_by_tag does not return notes from .trash/ by default."""
    trash_dir = vault_dir / ".trash"
    trash_dir.mkdir()
    (trash_dir / "trashed.md").write_text(
        "---\ntags: [python]\n---\ntrash body", encoding="utf-8"
    )
    results = service.search_by_tag(["python"])
    paths = [n.relative_path for n in results]
    assert not any(".trash" in p for p in paths)


def test_search_by_tag_skips_unreadable_files(service, vault_dir):
    """search_by_tag logs a warning and skips files it cannot read."""
    bad_path = vault_dir / "unreadable_tag.md"
    bad_path.write_text("---\ntags: [uniquetag123]\n---\nbody", encoding="utf-8")
    original_read_text = Path.read_text

    def _patched(self, *args, **kwargs):
        if self == bad_path:
            raise OSError("permission denied")
        return original_read_text(self, *args, **kwargs)

    with (
        patch("obsidian_mcp.services.obsidian_service.logger") as mock_log,
        patch.object(Path, "read_text", _patched),
    ):
        results = service.search_by_tag(["uniquetag123"])
        mock_log.warning.assert_called()

    paths = [n.relative_path for n in results]
    assert "unreadable_tag.md" not in paths


# ---------------------------------------------------------------------------
# get_note_graph
# ---------------------------------------------------------------------------


def test_get_note_graph_returns_dict(service):
    """get_note_graph returns a dict."""
    result = service.get_note_graph()
    assert isinstance(result, dict)


def test_get_note_graph_has_nodes_and_edges_keys(service):
    """get_note_graph result contains 'nodes' and 'edges' keys."""
    result = service.get_note_graph()
    assert "nodes" in result
    assert "edges" in result


def test_get_note_graph_nodes_are_list_of_dicts(service):
    """get_note_graph 'nodes' is a list of dicts with 'id' and 'exists' keys."""
    result = service.get_note_graph()
    for node in result["nodes"]:
        assert "id" in node
        assert "exists" in node


def test_get_note_graph_edges_are_list_of_dicts(service):
    """get_note_graph 'edges' is a list of dicts with 'source' and 'target' keys."""
    result = service.get_note_graph()
    for edge in result["edges"]:
        assert "source" in edge
        assert "target" in edge


def test_get_note_graph_includes_all_existing_notes_as_nodes(service, vault_dir):
    """get_note_graph includes every vault note as a node with exists=True."""
    result = service.get_note_graph()
    node_ids = {n["id"] for n in result["nodes"]}
    assert "note1.md" in node_ids
    assert "note2.md" in node_ids


def test_get_note_graph_dangling_links_have_exists_false(service):
    """get_note_graph marks unresolved link targets with exists=False."""
    # links_note.md contains [[External]] which doesn't resolve to any note
    result = service.get_note_graph()
    dangling = {n["id"] for n in result["nodes"] if not n["exists"]}
    assert "External" in dangling


def test_get_note_graph_existing_nodes_have_exists_true(service):
    """get_note_graph marks existing note nodes with exists=True."""
    result = service.get_note_graph()
    existing = {n["id"] for n in result["nodes"] if n["exists"]}
    assert "note1.md" in existing


def test_get_note_graph_edges_include_wikilinks(service):
    """get_note_graph edges represent wikilinks from links_note.md."""
    result = service.get_note_graph()
    sources = {e["source"] for e in result["edges"]}
    assert "links_note.md" in sources


def test_get_note_graph_scoped_to_subdirectory(service, vault_dir):
    """get_note_graph scoped to a subdirectory only includes notes from that path."""
    result = service.get_note_graph("subfolder")
    node_ids = {n["id"] for n in result["nodes"] if n["exists"]}
    assert all("subfolder" in nid for nid in node_ids)
    assert "note1.md" not in node_ids


def test_get_note_graph_raises_for_nonexistent_path(service):
    """get_note_graph raises FileNotFoundError for an invalid subdirectory."""
    with pytest.raises(FileNotFoundError):
        service.get_note_graph("nonexistent_dir")


def test_get_note_graph_skips_unreadable_files(service, vault_dir):
    """get_note_graph logs a warning and skips files it cannot read."""
    bad_path = vault_dir / "unreadable_graph.md"
    bad_path.write_text("[[some_link]]", encoding="utf-8")
    original_read_text = Path.read_text

    def _patched(self, *args, **kwargs):
        if self == bad_path:
            raise OSError("permission denied")
        return original_read_text(self, *args, **kwargs)

    with (
        patch("obsidian_mcp.services.obsidian_service.logger") as mock_log,
        patch.object(Path, "read_text", _patched),
    ):
        result = service.get_note_graph()
        mock_log.warning.assert_called()

    # The unreadable note is still a node (discovered via list_notes) but has no edges
    node_ids = {n["id"] for n in result["nodes"]}
    assert "unreadable_graph.md" in node_ids
    sources = {e["source"] for e in result["edges"]}
    assert "unreadable_graph.md" not in sources


# ---------------------------------------------------------------------------
# list_folders
# ---------------------------------------------------------------------------


def test_list_folders_returns_list_of_strings(service):
    """list_folders returns a list of strings."""
    result = service.list_folders()
    assert isinstance(result, list)
    assert all(isinstance(f, str) for f in result)


def test_list_folders_includes_subdirectory(service, vault_dir):
    """list_folders includes vault subdirectories."""
    result = service.list_folders()
    assert "subfolder" in result


def test_list_folders_returns_sorted(service, vault_dir):
    """list_folders returns paths in sorted order."""
    result = service.list_folders()
    assert result == sorted(result)


def test_list_folders_excludes_obsidian_by_default(service, vault_dir):
    """list_folders excludes .obsidian/ by default."""
    obs = vault_dir / ".obsidian"
    obs.mkdir()
    result = service.list_folders()
    assert not any(".obsidian" in f for f in result)


def test_list_folders_includes_obsidian_when_disabled(service, vault_dir):
    """list_folders includes .obsidian/ when exclude_obsidian=False."""
    obs = vault_dir / ".obsidian"
    obs.mkdir(exist_ok=True)
    result = service.list_folders(exclude_obsidian=False)
    assert any(".obsidian" in f for f in result)


def test_list_folders_excludes_trash_by_default(service, vault_dir):
    """list_folders excludes .trash/ by default."""
    trash = vault_dir / ".trash"
    trash.mkdir()
    result = service.list_folders()
    assert not any(".trash" in f for f in result)


def test_list_folders_includes_trash_when_disabled(service, vault_dir):
    """list_folders includes .trash/ when exclude_trash=False."""
    trash = vault_dir / ".trash"
    trash.mkdir(exist_ok=True)
    result = service.list_folders(exclude_trash=False)
    assert any(".trash" in f for f in result)


def test_list_folders_scoped_to_relative_path(service, vault_dir):
    """list_folders scoped to a subdirectory only returns paths under it."""
    (vault_dir / "subfolder" / "nested").mkdir()
    result = service.list_folders("subfolder")
    assert all("subfolder" in f for f in result)


def test_list_folders_raises_for_nonexistent_path(service):
    """list_folders raises FileNotFoundError for a non-existent relative path."""
    with pytest.raises(FileNotFoundError):
        service.list_folders("does_not_exist")


def test_list_folders_does_not_include_files(service, vault_dir):
    """list_folders does not include .md files, only directories."""
    result = service.list_folders()
    assert not any(f.endswith(".md") for f in result)


# ---------------------------------------------------------------------------
# find_broken_links
# ---------------------------------------------------------------------------


def test_find_broken_links_returns_list(service):
    """find_broken_links returns a list."""
    result = service.find_broken_links()
    assert isinstance(result, list)


def test_find_broken_links_finds_unresolved_target(service):
    """find_broken_links detects [[External]] as a broken link."""
    result = service.find_broken_links()
    targets = [b.target for b in result]
    assert "External" in targets


def test_find_broken_links_broken_link_has_source_and_target(service):
    """Each BrokenLink has a source and target field."""
    from obsidian_mcp.models.vault import BrokenLink

    result = service.find_broken_links()
    assert all(isinstance(b, BrokenLink) for b in result)
    assert all(b.source and b.target for b in result)


def test_find_broken_links_source_is_linking_note(service):
    """BrokenLink.source is the vault-relative path of the note with the link."""
    result = service.find_broken_links()
    sources = {b.source for b in result}
    assert "links_note.md" in sources


def test_find_broken_links_no_false_positives(service, vault_dir):
    """find_broken_links does not flag links that resolve to existing notes."""
    result = service.find_broken_links()
    targets = [b.target for b in result]
    # note1 and subfolder/note3 are real notes and should not appear as broken
    assert "note1" not in targets
    assert "subfolder/note3" not in targets


def test_find_broken_links_empty_when_no_broken(service, vault_dir):
    """find_broken_links returns empty list for a note with only valid links."""
    (vault_dir / "clean_links.md").write_text(
        "See [[note1]] and [[note2]].", encoding="utf-8"
    )
    result = service.find_broken_links()
    sources = {b.source for b in result}
    assert "clean_links.md" not in sources


def test_find_broken_links_skips_unreadable_files(service, vault_dir):
    """find_broken_links logs a warning and skips files it cannot read."""
    bad = vault_dir / "unreadable_broken.md"
    bad.write_text("[[GhostTarget]]", encoding="utf-8")
    original_read_text = Path.read_text

    def _patched(self, *args, **kwargs):
        if self == bad:
            raise OSError("permission denied")
        return original_read_text(self, *args, **kwargs)

    with (
        patch("obsidian_mcp.services.obsidian_service.logger") as mock_log,
        patch.object(Path, "read_text", _patched),
    ):
        result = service.find_broken_links()
        mock_log.warning.assert_called()

    sources = {b.source for b in result}
    assert "unreadable_broken.md" not in sources


# ---------------------------------------------------------------------------
# find_orphans
# ---------------------------------------------------------------------------


def test_find_orphans_returns_list(service):
    """find_orphans returns a list."""
    result = service.find_orphans()
    assert isinstance(result, list)


def test_find_orphans_returns_note_objects(service):
    """find_orphans returns Note dataclass instances."""
    from obsidian_mcp.models.note import Note

    result = service.find_orphans()
    assert all(isinstance(n, Note) for n in result)


def test_find_orphans_linked_note_is_not_orphan(service):
    """find_orphans does not include notes that have at least one backlink."""
    # links_note.md links to note1; note1 should not be an orphan
    result = service.find_orphans()
    paths = [n.relative_path for n in result]
    assert "note1.md" not in paths


def test_find_orphans_unlinked_note_is_orphan(service, vault_dir):
    """find_orphans includes notes that no other note links to."""
    (vault_dir / "isolated.md").write_text("No one links here.", encoding="utf-8")
    result = service.find_orphans()
    paths = [n.relative_path for n in result]
    assert "isolated.md" in paths


def test_find_orphans_excludes_trash_by_default(service, vault_dir):
    """find_orphans does not scan or return notes from .trash/."""
    trash = vault_dir / ".trash"
    trash.mkdir()
    (trash / "trashed.md").write_text("No links.", encoding="utf-8")
    result = service.find_orphans()
    paths = [n.relative_path for n in result]
    assert not any(".trash" in p for p in paths)


def test_find_orphans_skips_unreadable_files(service, vault_dir):
    """find_orphans logs a warning and skips files it cannot read."""
    bad = vault_dir / "unreadable_orphan.md"
    bad.write_text("No links to me.", encoding="utf-8")
    original_read_text = Path.read_text

    def _patched(self, *args, **kwargs):
        if self == bad:
            raise OSError("permission denied")
        return original_read_text(self, *args, **kwargs)

    with (
        patch("obsidian_mcp.services.obsidian_service.logger") as mock_log,
        patch.object(Path, "read_text", _patched),
    ):
        service.find_orphans()
        mock_log.warning.assert_called()


# ---------------------------------------------------------------------------
# get_vault_stats
# ---------------------------------------------------------------------------


def test_get_vault_stats_returns_vault(service):
    """get_vault_stats returns a Vault dataclass instance."""
    from obsidian_mcp.models.vault import Vault

    result = service.get_vault_stats()
    assert isinstance(result, Vault)


def test_get_vault_stats_note_count(service, vault_dir):
    """get_vault_stats note_count equals the number of notes in the vault."""
    expected = len(service.list_notes())
    result = service.get_vault_stats()
    assert result.note_count == expected


def test_get_vault_stats_folder_count(service, vault_dir):
    """get_vault_stats folder_count equals the number of subdirectories."""
    expected = len(service.list_folders())
    result = service.get_vault_stats()
    assert result.folder_count == expected


def test_get_vault_stats_unique_tags(service):
    """get_vault_stats unique_tags matches list_tags output."""
    expected = service.list_tags()
    result = service.get_vault_stats()
    assert result.unique_tags == expected


def test_get_vault_stats_tag_count_property(service):
    """get_vault_stats tag_count property equals len(unique_tags)."""
    result = service.get_vault_stats()
    assert result.tag_count == len(result.unique_tags)


def test_get_vault_stats_broken_links(service):
    """get_vault_stats broken_links matches find_broken_links output."""
    expected = service.find_broken_links()
    result = service.get_vault_stats()
    assert result.broken_links == expected


def test_get_vault_stats_broken_link_count_property(service):
    """get_vault_stats broken_link_count equals len(broken_links)."""
    result = service.get_vault_stats()
    assert result.broken_link_count == len(result.broken_links)


def test_get_vault_stats_orphan_paths(service):
    """get_vault_stats orphan_paths matches find_orphans relative paths."""
    expected = [o.relative_path for o in service.find_orphans()]
    result = service.get_vault_stats()
    assert result.orphan_paths == expected


def test_get_vault_stats_orphan_count_property(service):
    """get_vault_stats orphan_count equals len(orphan_paths)."""
    result = service.get_vault_stats()
    assert result.orphan_count == len(result.orphan_paths)


def test_get_vault_stats_path_field(service, vault_dir):
    """get_vault_stats path equals the vault root path."""
    result = service.get_vault_stats()
    assert result.path == vault_dir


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


# ---------------------------------------------------------------------------
# _require_attachment_path
# ---------------------------------------------------------------------------


def test_require_attachment_path_returns_path(service):
    """_require_attachment_path returns the configured attachment path."""
    result = service._require_attachment_path()
    assert result == service.settings.vault.attachment_path


def test_require_attachment_path_raises_when_none(service, mock_settings):
    """_require_attachment_path raises ValueError when attachment_path is None."""
    mock_settings.vault.attachment_path = None
    with pytest.raises(ValueError, match="attachment_path"):
        service._require_attachment_path()


# ---------------------------------------------------------------------------
# list_attachments
# ---------------------------------------------------------------------------


def test_list_attachments_returns_all_files(service, vault_dir):
    """list_attachments returns all files in the attachment directory."""
    attachments = service.list_attachments()
    names = [a.name for a in attachments]
    assert "photo.png" in names
    assert "diagram.svg" in names
    assert "report.pdf" in names
    assert "screen1.png" in names


def test_list_attachments_relative_path_scoped(service, vault_dir):
    """list_attachments with a subdirectory only returns files in that subdir."""
    attachments = service.list_attachments("screenshots")
    assert all("screenshots" in a.relative_path for a in attachments)
    names = [a.name for a in attachments]
    assert "screen1.png" in names
    assert "photo.png" not in names


def test_list_attachments_metadata(service, vault_dir):
    """list_attachments populates name, suffix, size, relative_path correctly."""
    attachments = service.list_attachments()
    photo = next(a for a in attachments if a.name == "photo.png")
    assert photo.suffix == ".png"
    assert photo.size > 0
    assert photo.relative_path == "photo.png"


def test_list_attachments_raises_for_missing_subdir(service):
    """list_attachments raises FileNotFoundError for a non-existent subdirectory."""
    with pytest.raises(FileNotFoundError):
        service.list_attachments("nonexistent")


def test_list_attachments_raises_when_unconfigured(service, mock_settings):
    """list_attachments raises ValueError when attachment_path is None."""
    mock_settings.vault.attachment_path = None
    with pytest.raises(ValueError):
        service.list_attachments()


# ---------------------------------------------------------------------------
# get_attachment_info
# ---------------------------------------------------------------------------


def test_get_attachment_info_returns_attachment(service, vault_dir):
    """get_attachment_info returns an Attachment for an existing file."""
    from obsidian_mcp.models.attachment import Attachment

    att = service.get_attachment_info("report.pdf")
    assert isinstance(att, Attachment)
    assert att.name == "report.pdf"
    assert att.suffix == ".pdf"


def test_get_attachment_info_size(service, vault_dir):
    """get_attachment_info reports the correct file size."""
    att = service.get_attachment_info("report.pdf")
    expected = (vault_dir / "attachments" / "report.pdf").stat().st_size
    assert att.size == expected


def test_get_attachment_info_raises_for_missing_file(service):
    """get_attachment_info raises FileNotFoundError when file does not exist."""
    with pytest.raises(FileNotFoundError):
        service.get_attachment_info("ghost.png")


def test_get_attachment_info_raises_when_unconfigured(service, mock_settings):
    """get_attachment_info raises ValueError when attachment_path is None."""
    mock_settings.vault.attachment_path = None
    with pytest.raises(ValueError):
        service.get_attachment_info("photo.png")


# ---------------------------------------------------------------------------
# find_unused_attachments
# ---------------------------------------------------------------------------


def test_find_unused_attachments_excludes_wikilink_ref(service):
    """photo.png referenced via ![[photo.png]] is not in unused list."""
    unused = service.find_unused_attachments()
    names = [a.name for a in unused]
    assert "photo.png" not in names


def test_find_unused_attachments_excludes_markdown_ref(service):
    """diagram.svg referenced via ![alt](attachments/diagram.svg) is not unused."""
    unused = service.find_unused_attachments()
    names = [a.name for a in unused]
    assert "diagram.svg" not in names


def test_find_unused_attachments_includes_unreferenced(service):
    """report.pdf with no note reference appears in unused list."""
    unused = service.find_unused_attachments()
    names = [a.name for a in unused]
    assert "report.pdf" in names


def test_find_unused_attachments_returns_attachment_instances(service):
    """find_unused_attachments returns Attachment instances."""
    from obsidian_mcp.models.attachment import Attachment

    unused = service.find_unused_attachments()
    assert all(isinstance(a, Attachment) for a in unused)


def test_find_unused_attachments_raises_when_unconfigured(service, mock_settings):
    """find_unused_attachments raises ValueError when attachment_path is None."""
    mock_settings.vault.attachment_path = None
    with pytest.raises(ValueError):
        service.find_unused_attachments()


# ---------------------------------------------------------------------------
# get_vault_stats — attachment fields
# ---------------------------------------------------------------------------


def test_get_vault_stats_attachment_count(service):
    """get_vault_stats includes total attachment_count when configured."""
    vault = service.get_vault_stats()
    assert vault.attachment_count > 0


def test_get_vault_stats_unused_attachment_paths(service):
    """get_vault_stats populates unused_attachment_paths."""
    vault = service.get_vault_stats()
    assert isinstance(vault.unused_attachment_paths, list)
    assert "report.pdf" in vault.unused_attachment_paths


def test_get_vault_stats_attachment_count_zero_when_unconfigured(
    service, mock_settings
):
    """get_vault_stats attachment_count is 0 when attachment_path is None."""
    mock_settings.vault.attachment_path = None
    vault = service.get_vault_stats()
    assert vault.attachment_count == 0
    assert vault.unused_attachment_paths == []
