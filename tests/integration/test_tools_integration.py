"""
Integration tests for the MCP tool functions (list_notes, get_note, search_notes).

These patch the module-level _service singleton to point at the sample vault so
the full tool→service→filesystem call chain executes without mocks.
"""

from pathlib import Path
from unittest.mock import patch

import pytest

import obsidian_mcp.tools.obsidian_tools as tools_module
from obsidian_mcp.services.obsidian_service import ObsidianService


@pytest.fixture(autouse=True)
def patch_service(service: ObsidianService):
    """Replace the module-level _service with one wired to the sample vault."""
    with patch.object(tools_module, "_service", service):
        yield


# ---------------------------------------------------------------------------
# list_notes tool
# ---------------------------------------------------------------------------


class TestListNotesTool:
    def test_returns_list_of_strings(self):
        result = tools_module.list_notes()
        assert isinstance(result, list)
        assert all(isinstance(p, str) for p in result)

    def test_vault_root_contains_index(self):
        result = tools_module.list_notes()
        assert "index.md" in result

    def test_paths_are_relative_not_absolute(self):
        result = tools_module.list_notes()
        for path in result:
            assert not Path(path).is_absolute(), f"Expected relative path, got: {path}"

    def test_subdirectory_lists_only_that_folder(self):
        result = tools_module.list_notes("Projects")
        assert all(p.startswith("Projects/") for p in result)
        assert "Projects/Project Alpha.md" in result
        assert "Projects/Project Beta.md" in result

    def test_daily_notes_subfolder(self):
        result = tools_module.list_notes("Daily Notes")
        assert len(result) == 2
        assert all(p.startswith("Daily Notes/") for p in result)

    def test_nonexistent_path_raises(self):
        with pytest.raises(FileNotFoundError):
            tools_module.list_notes("nonexistent-folder")


# ---------------------------------------------------------------------------
# get_note tool
# ---------------------------------------------------------------------------


class TestGetNoteTool:
    def test_returns_dict_with_expected_keys(self):
        result = tools_module.get_note("index.md")
        assert set(result.keys()) == {"path", "title", "tags", "frontmatter", "body"}

    def test_path_is_vault_relative(self):
        result = tools_module.get_note("Projects/Project Alpha.md")
        assert result["path"] == "Projects/Project Alpha.md"

    def test_title_from_frontmatter(self):
        result = tools_module.get_note("index.md")
        assert result["title"] == "Vault Index"

    def test_tags_is_list(self):
        result = tools_module.get_note("Projects/Project Alpha.md")
        assert isinstance(result["tags"], list)
        assert "python" in result["tags"]

    def test_frontmatter_dict_present(self):
        result = tools_module.get_note("Projects/Project Alpha.md")
        fm = result["frontmatter"]
        assert isinstance(fm, dict)
        assert fm["owner"] == "Alice"
        assert fm["status"] == "active"

    def test_body_is_string_without_frontmatter_delimiters(self):
        result = tools_module.get_note("Projects/Project Alpha.md")
        assert isinstance(result["body"], str)
        assert not result["body"].startswith("---")
        assert "Project Alpha" in result["body"]

    def test_nested_daily_note(self):
        result = tools_module.get_note("Daily Notes/2024-01-15.md")
        assert result["title"] == "Daily Note: 2024-01-15"
        assert "daily" in result["tags"]
        assert "journal" in result["tags"]

    def test_completed_project(self):
        result = tools_module.get_note("Projects/Project Beta.md")
        assert result["frontmatter"]["status"] == "completed"
        assert "javascript" in result["tags"]

    def test_missing_note_raises(self):
        with pytest.raises(FileNotFoundError):
            tools_module.get_note("no-such-note.md")


# ---------------------------------------------------------------------------
# search_notes tool
# ---------------------------------------------------------------------------


class TestSearchNotesTool:
    def test_returns_list_of_dicts(self):
        results = tools_module.search_notes("python")
        assert isinstance(results, list)
        for item in results:
            assert set(item.keys()) == {"path", "title", "tags", "matching_lines"}

    def test_matching_lines_contain_query(self):
        results = tools_module.search_notes("FastAPI")
        assert results
        for item in results:
            assert any("FastAPI" in line for line in item["matching_lines"])

    def test_case_insensitive_default(self):
        results_lower = tools_module.search_notes("fastapi")
        results_mixed = tools_module.search_notes("FastAPI")
        assert len(results_lower) == len(results_mixed)

    def test_case_sensitive_no_results(self):
        results = tools_module.search_notes("FASTAPI", case_sensitive=True)
        assert results == []

    def test_no_match_returns_empty_list(self):
        results = tools_module.search_notes("zzzno_match_ever")
        assert results == []

    def test_tags_present_in_result(self):
        results = tools_module.search_notes("FastAPI")
        assert results
        result = results[0]
        assert isinstance(result["tags"], list)

    def test_exclude_frontmatter_filters_correctly(self):
        # "owner: Alice" only appears as a YAML key-value in Project Alpha's frontmatter
        with_fm = tools_module.search_notes("owner: Alice", include_frontmatter=True)
        without_fm = tools_module.search_notes(
            "owner: Alice", include_frontmatter=False
        )
        paths_with = [r["path"] for r in with_fm]
        paths_without = [r["path"] for r in without_fm]
        assert any("Project Alpha" in p for p in paths_with)
        assert not any("Project Alpha" in p for p in paths_without)

    def test_search_returns_vault_relative_paths(self):
        results = tools_module.search_notes("MCP")
        for item in results:
            assert not Path(item["path"]).is_absolute()

    def test_mcp_search_finds_daily_note(self):
        results = tools_module.search_notes("MCP protocol")
        paths = [r["path"] for r in results]
        assert any("2024-01-16" in p for p in paths)

    def test_multi_note_search(self):
        # "Project Alpha" is referenced in index and daily notes
        results = tools_module.search_notes("Project Alpha")
        assert len(results) >= 2
