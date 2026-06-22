import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Matches Obsidian inline tags: #tag, #nested/tag, #tag-with-hyphens.
# Requires a non-word, non-slash character (or start of string) before the #
# to avoid matching URL fragments (e.g. https://example.com/#section) and
# markdown headings are excluded because they are always followed by a space.
_INLINE_TAG_RE = re.compile(r"(?<![/\w])#([a-zA-Z][a-zA-Z0-9_/\-]*)")


@dataclass
class Note:
    path: Path
    relative_path: str
    frontmatter: dict[str, Any]
    body: str
    raw: str

    @property
    def title(self) -> str:
        """Return the note's display title.

        Reads the `title` key from frontmatter if present; otherwise falls
        back to the file stem (filename without extension).

        Returns:
            str: The note title. Never None — always returns at least the
                file stem.
        """
        return self.frontmatter.get("title", self.path.stem)

    @property
    def tags(self) -> list[str]:
        """Return the combined, deduplicated list of tags for the note.

        Merges tags from two sources in order:
        1. Frontmatter `tags` field (string or list of strings).
        2. Inline `#tag` tokens found in the note body.

        Frontmatter tags appear first; inline tags are appended only if not
        already present. The comparison is case-sensitive.

        Returns:
            list[str]: Ordered, deduplicated list of tag strings without the
                leading `#`. Returns an empty list if no tags are found.
        """
        fm_tags = self.frontmatter.get("tags", [])
        if isinstance(fm_tags, str):
            fm_tags = [fm_tags]
        fm_tags = list(fm_tags or [])

        inline_tags = _INLINE_TAG_RE.findall(self.body)

        seen = set(fm_tags)
        for tag in inline_tags:
            if tag not in seen:
                seen.add(tag)
                fm_tags.append(tag)

        return fm_tags
