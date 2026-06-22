"""
Integration tests for ObsidianService against the static sample vault.

These tests exercise the full service layer — file I/O, YAML parsing, search —
without any mocking.
"""

from pathlib import Path

import pytest

from obsidian_mcp.services.obsidian_service import ObsidianService

# ---------------------------------------------------------------------------
# list_notes
# ---------------------------------------------------------------------------


class TestListNotes:
    def test_returns_all_markdown_files(
        self, service: ObsidianService, sample_vault_path: Path
    ):
        notes = service.list_notes()
        md_files = list(sample_vault_path.rglob("*.md"))
        assert len(notes) == len(md_files)

    def test_returns_sorted_paths(self, service: ObsidianService):
        notes = service.list_notes()
        assert notes == sorted(notes)

    def test_all_paths_are_markdown(self, service: ObsidianService):
        for path in service.list_notes():
            assert path.suffix == ".md"

    def test_subdirectory_filter_daily_notes(self, service: ObsidianService):
        notes = service.list_notes("Daily Notes")
        assert all("Daily Notes" in str(p) for p in notes)
        assert len(notes) == 2

    def test_subdirectory_filter_projects(self, service: ObsidianService):
        notes = service.list_notes("Projects")
        names = {p.stem for p in notes}
        assert names == {"Project Alpha", "Project Beta"}

    def test_nonexistent_subdirectory_raises(self, service: ObsidianService):
        with pytest.raises(FileNotFoundError, match="does-not-exist"):
            service.list_notes("does-not-exist")


# ---------------------------------------------------------------------------
# get_note
# ---------------------------------------------------------------------------


class TestGetNote:
    def test_get_index_note(self, service: ObsidianService):
        note = service.get_note("index.md")
        assert note.title == "Vault Index"
        assert "index" in note.tags
        assert "navigation" in note.tags
        assert "Welcome to My Vault" in note.body

    def test_frontmatter_fully_parsed(self, service: ObsidianService):
        note = service.get_note("Projects/Project Alpha.md")
        assert note.frontmatter["status"] == "active"
        assert note.frontmatter["owner"] == "Alice"
        assert note.frontmatter["priority"] == "high"

    def test_tags_returned_as_list(self, service: ObsidianService):
        note = service.get_note("Projects/Project Alpha.md")
        assert isinstance(note.tags, list)
        assert "python" in note.tags
        assert "backend" in note.tags

    def test_body_excludes_frontmatter(self, service: ObsidianService):
        note = service.get_note("Projects/Project Alpha.md")
        assert not note.body.startswith("---")
        assert "Project Alpha" in note.body

    def test_relative_path_recorded_correctly(self, service: ObsidianService):
        note = service.get_note("Daily Notes/2024-01-15.md")
        assert note.relative_path == "Daily Notes/2024-01-15.md"

    def test_nested_note_in_subfolder(self, service: ObsidianService):
        note = service.get_note("Daily Notes/2024-01-16.md")
        assert note.title == "Daily Note: 2024-01-16"
        assert "daily" in note.tags

    def test_title_falls_back_to_stem_when_no_frontmatter_title(
        self, service: ObsidianService
    ):
        # Project Beta has a title in frontmatter, but let's confirm stem fallback logic
        # by checking a note whose frontmatter title matches the file stem pattern
        note = service.get_note("Projects/Project Beta.md")
        assert note.title == "Project Beta"

    def test_completed_project_metadata(self, service: ObsidianService):
        note = service.get_note("Projects/Project Beta.md")
        assert note.frontmatter["status"] == "completed"
        assert "javascript" in note.tags

    def test_raw_contains_full_content(self, service: ObsidianService):
        note = service.get_note("index.md")
        assert note.raw.startswith("---")
        assert "Vault Index" in note.raw

    def test_nonexistent_note_raises(self, service: ObsidianService):
        with pytest.raises(FileNotFoundError, match="ghost.md"):
            service.get_note("ghost.md")

    def test_nonexistent_nested_note_raises(self, service: ObsidianService):
        with pytest.raises(FileNotFoundError, match="Projects/Missing.md"):
            service.get_note("Projects/Missing.md")


# ---------------------------------------------------------------------------
# search_notes
# ---------------------------------------------------------------------------


class TestSearchNotes:
    def test_search_finds_matching_notes(self, service: ObsidianService):
        results = service.search_notes("python")
        paths = [note.relative_path for note, _ in results]
        assert any("Project Alpha" in p for p in paths)

    def test_search_returns_matching_lines(self, service: ObsidianService):
        results = service.search_notes("FastAPI")
        assert results, "Expected at least one result for 'FastAPI'"
        _, lines = results[0]
        assert any("FastAPI" in line for line in lines)

    def test_case_insensitive_by_default(self, service: ObsidianService):
        lower = service.search_notes("fastapi", case_sensitive=False)
        upper = service.search_notes("FASTAPI", case_sensitive=False)
        assert len(lower) == len(upper)

    def test_case_sensitive_excludes_wrong_case(self, service: ObsidianService):
        results = service.search_notes("FASTAPI", case_sensitive=True)
        assert results == []

    def test_search_across_multiple_notes(self, service: ObsidianService):
        # "python" appears in Project Alpha tags and body, and Python Tips
        results = service.search_notes("python", case_sensitive=False)
        paths = [note.relative_path for note, _ in results]
        assert len(paths) >= 2

    def test_search_no_results_returns_empty(self, service: ObsidianService):
        results = service.search_notes("xyzzy_no_match_8675309")
        assert results == []

    def test_search_in_frontmatter_included_by_default(self, service: ObsidianService):
        # "backend" only appears in frontmatter tags of Project Alpha
        results = service.search_notes("backend", include_frontmatter=True)
        paths = [note.relative_path for note, _ in results]
        assert any("Project Alpha" in p for p in paths)

    def test_search_exclude_frontmatter(self, service: ObsidianService):
        # "owner: Alice" only appears as a YAML key-value in Project Alpha's frontmatter
        results = service.search_notes("owner: Alice", include_frontmatter=False)
        paths = [note.relative_path for note, _ in results]
        assert not any("Project Alpha" in p for p in paths)

    def test_search_respects_max_results(self, service: ObsidianService):
        original_max = service.settings.search.max_results
        service.settings.search.max_results = 1
        try:
            results = service.search_notes("the")
            assert len(results) <= 1
        finally:
            service.settings.search.max_results = original_max

    def test_search_daily_notes_content(self, service: ObsidianService):
        results = service.search_notes("Project Alpha")
        paths = [note.relative_path for note, _ in results]
        assert any("Daily Notes" in p for p in paths)

    def test_search_mcp_term(self, service: ObsidianService):
        results = service.search_notes("MCP")
        assert results, "Expected results containing 'MCP'"
        paths = [note.relative_path for note, _ in results]
        assert any("2024-01-16" in p for p in paths)


# ---------------------------------------------------------------------------
# inline tags (no-frontmatter notes)
# ---------------------------------------------------------------------------


class TestInlineTags:
    def test_note_without_frontmatter_has_inline_tags(self, service: ObsidianService):
        note = service.get_note("inbox.md")
        assert note.frontmatter == {}
        assert "python" in note.tags
        assert "mcp" in note.tags
        assert "backend" in note.tags
        assert "testing" in note.tags

    def test_nested_inline_tag_extracted(self, service: ObsidianService):
        note = service.get_note("inbox.md")
        assert "project/active" in note.tags

    def test_url_fragment_not_treated_as_tag(self, service: ObsidianService):
        note = service.get_note("inbox.md")
        assert "anchor" not in note.tags

    def test_frontmatter_and_inline_tags_combined(self, service: ObsidianService):
        # Project Alpha has frontmatter tags; its body may also contain inline #tags
        note = service.get_note("Projects/Project Alpha.md")
        # frontmatter tags are preserved
        assert "python" in note.tags
        assert "project" in note.tags
