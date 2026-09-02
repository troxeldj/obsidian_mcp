"""
Tests for the Vault and BrokenLink dataclasses defined in obsidian_mcp.models.vault.
"""

from pathlib import Path

from obsidian_mcp.models.vault import BrokenLink, Vault

# ---------------------------------------------------------------------------
# BrokenLink
# ---------------------------------------------------------------------------


def test_broken_link_source_field():
    """BrokenLink stores the source note path."""
    bl = BrokenLink(source="note.md", target="missing")
    assert bl.source == "note.md"


def test_broken_link_target_field():
    """BrokenLink stores the raw unresolved wikilink target."""
    bl = BrokenLink(source="note.md", target="missing")
    assert bl.target == "missing"


# ---------------------------------------------------------------------------
# Vault — construction
# ---------------------------------------------------------------------------


def _make_vault(**kwargs) -> Vault:
    defaults = dict(
        path=Path("/vault"),
        note_count=10,
        folder_count=3,
        unique_tags=["alpha", "beta"],
        broken_links=[BrokenLink("a.md", "ghost")],
        orphan_paths=["lonely.md"],
    )
    defaults.update(kwargs)
    return Vault(**defaults)


def test_vault_path_field():
    """Vault stores the vault root path."""
    v = _make_vault(path=Path("/my/vault"))
    assert v.path == Path("/my/vault")


def test_vault_note_count_field():
    """Vault stores the total note count."""
    v = _make_vault(note_count=42)
    assert v.note_count == 42


def test_vault_folder_count_field():
    """Vault stores the folder count."""
    v = _make_vault(folder_count=5)
    assert v.folder_count == 5


def test_vault_unique_tags_field():
    """Vault stores the sorted list of unique tags."""
    v = _make_vault(unique_tags=["a", "b", "c"])
    assert v.unique_tags == ["a", "b", "c"]


def test_vault_broken_links_field():
    """Vault stores the list of BrokenLink instances."""
    bl = BrokenLink("x.md", "nowhere")
    v = _make_vault(broken_links=[bl])
    assert v.broken_links == [bl]


def test_vault_orphan_paths_field():
    """Vault stores the list of orphan note paths."""
    v = _make_vault(orphan_paths=["a.md", "b.md"])
    assert v.orphan_paths == ["a.md", "b.md"]


# ---------------------------------------------------------------------------
# Vault — computed properties
# ---------------------------------------------------------------------------


def test_vault_tag_count_matches_unique_tags_length():
    """tag_count equals len(unique_tags)."""
    v = _make_vault(unique_tags=["x", "y", "z"])
    assert v.tag_count == 3


def test_vault_tag_count_zero_when_no_tags():
    """tag_count is 0 when unique_tags is empty."""
    v = _make_vault(unique_tags=[])
    assert v.tag_count == 0


def test_vault_broken_link_count_matches_list_length():
    """broken_link_count equals len(broken_links)."""
    v = _make_vault(broken_links=[BrokenLink("a.md", "b"), BrokenLink("c.md", "d")])
    assert v.broken_link_count == 2


def test_vault_broken_link_count_zero_when_none():
    """broken_link_count is 0 when broken_links is empty."""
    v = _make_vault(broken_links=[])
    assert v.broken_link_count == 0


def test_vault_orphan_count_matches_list_length():
    """orphan_count equals len(orphan_paths)."""
    v = _make_vault(orphan_paths=["a.md", "b.md", "c.md"])
    assert v.orphan_count == 3


def test_vault_orphan_count_zero_when_none():
    """orphan_count is 0 when orphan_paths is empty."""
    v = _make_vault(orphan_paths=[])
    assert v.orphan_count == 0
