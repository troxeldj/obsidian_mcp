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
os.environ.setdefault("OBSIDIAN_VAULT__ATTACHMENT_PATH", "/tmp")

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

    # Note with multiple tags (for search_by_tag tests)
    (tmp_path / "multi_tag_note.md").write_text(
        "---\ntitle: Multi Tag Note\ntags: [python, testing, devops]\n---\nMulti tag body.",
        encoding="utf-8",
    )

    # Note that links back to note1 (additional backlink source for graph tests)
    (tmp_path / "another_links_note.md").write_text(
        "References [[note1]] again.",
        encoding="utf-8",
    )

    # Note referencing attachments via wikilink and markdown link
    (tmp_path / "att_refs_note.md").write_text(
        "Image: ![[photo.png]]\nMarkdown: ![alt](attachments/diagram.svg)",
        encoding="utf-8",
    )

    # Attachment directory with sample files
    att_dir = tmp_path / "attachments"
    att_dir.mkdir()
    (att_dir / "photo.png").write_bytes(b"\x89PNG\r\n")  # referenced via wikilink
    (att_dir / "diagram.svg").write_bytes(b"<svg/>")  # referenced via markdown link
    (att_dir / "report.pdf").write_bytes(b"%PDF-1.4")  # unreferenced
    screenshots = att_dir / "screenshots"
    screenshots.mkdir()
    (screenshots / "screen1.png").write_bytes(b"\x89PNG\r\n")  # unreferenced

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
    mock.vault.attachment_path = vault_dir / "attachments"
    mock.vault.enable_frontmatter = True
    mock.search.max_results = 100
    mock.logging.level = "INFO"
    mock.logging.format = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    return mock
