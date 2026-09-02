from dataclasses import dataclass
from pathlib import Path


@dataclass
class Attachment:
    """File metadata for a non-Markdown attachment in the vault.

    Attributes:
        path: Absolute path to the file on disk.
        relative_path: Path relative to the attachment_path root.
        name: Filename with extension, e.g. ``"photo.png"``.
        suffix: File extension with leading dot, e.g. ``".png"``.
        size: File size in bytes.
    """

    path: Path
    relative_path: str
    name: str
    suffix: str
    size: int
