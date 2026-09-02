from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class BrokenLink:
    """A wikilink inside a note that does not resolve to any existing vault note.

    Attributes:
        source: Vault-relative path of the note containing the broken link.
        target: The raw wikilink target string that could not be resolved.
    """

    source: str
    target: str


@dataclass
class Vault:
    """Snapshot of vault-level statistics and health metrics.

    Attributes:
        path: Absolute path to the vault root on disk.
        note_count: Total number of Markdown notes discovered.
        folder_count: Total number of subdirectories inside the vault.
        unique_tags: Sorted list of every distinct tag found across all notes.
        broken_links: Every wikilink that does not resolve to an existing note.
        orphan_paths: Vault-relative paths of notes with no incoming backlinks.
    """

    path: Path
    note_count: int
    folder_count: int
    unique_tags: list[str]
    broken_links: list[BrokenLink]
    orphan_paths: list[str]
    attachment_count: int = 0
    unused_attachment_paths: list[str] = field(default_factory=list)

    @property
    def tag_count(self) -> int:
        """Number of unique tags across the vault."""
        return len(self.unique_tags)

    @property
    def broken_link_count(self) -> int:
        """Number of wikilinks that point to non-existent notes."""
        return len(self.broken_links)

    @property
    def orphan_count(self) -> int:
        """Number of notes that no other note links to."""
        return len(self.orphan_paths)

    @property
    def unused_attachment_count(self) -> int:
        """Number of attachments not referenced by any note."""
        return len(self.unused_attachment_paths)
