"""
Shared pytest fixtures and configuration for the obsidian_mcp test suite.

The OBSIDIAN_VAULT__PATH environment variable must be set before obsidian_mcp
modules are imported, because pydantic-settings reads it at class instantiation
time.  Setting it here at module level ensures it is present before any test
file triggers an import.
"""

import os

# Must precede all obsidian_mcp imports so pydantic-settings can resolve the
# required vault.path field without hitting a validation error.
os.environ.setdefault("OBSIDIAN_VAULT__PATH", "/tmp")

from pathlib import Path
from unittest.mock import MagicMock

import pytest

# ---------------------------------------------------------------------------
# Vault / file-system fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def vault_dir(tmp_path: Path) -> Path:
    """Create a temporary vault directory populated with sample Markdown notes.

    Args:
        tmp_path: pytest built-in fixture providing a temporary directory.

    Returns:
        Path to the root of the temporary vault.
    """
    # Note with full YAML frontmatter (list tags)
    (tmp_path / "note1.md").write_text(
        "---\ntitle: First Note\ntags: [python, testing]\n---\nBody of note 1\nSome content here.",
        encoding="utf-8",
    )

    # Note without frontmatter
    (tmp_path / "note2.md").write_text(
        "No frontmatter here\nJust plain body.",
        encoding="utf-8",
    )

    # Note with a single-string tag (not a list)
    subdir = tmp_path / "subfolder"
    subdir.mkdir()
    (subdir / "note3.md").write_text(
        "---\ntitle: Subfolder Note\ntags: special\n---\nSubfolder body.",
        encoding="utf-8",
    )

    # Note with invalid YAML frontmatter
    (tmp_path / "bad_frontmatter.md").write_text(
        "---\ntitle: [unclosed\n---\nBody after bad frontmatter.",
        encoding="utf-8",
    )

    # Note with wikilinks pointing to other notes in the vault
    (tmp_path / "links_note.md").write_text(
        "See [[note1]] and [[subfolder/note3|Alias]] and [[External]].",
        encoding="utf-8",
    )

    return tmp_path


@pytest.fixture
def mock_settings(vault_dir: Path) -> MagicMock:
    """Return a MagicMock that mimics ObsidianSettings with a temp vault.

    Args:
        vault_dir: Fixture providing the temporary vault root path.

    Returns:
        MagicMock configured with vault, search, and logging sub-attributes.
    """
    mock = MagicMock()
    mock.vault.path = vault_dir
    mock.vault.enable_frontmatter = True
    mock.search.max_results = 100
    mock.logging.level = "INFO"
    mock.logging.format = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    return mock
