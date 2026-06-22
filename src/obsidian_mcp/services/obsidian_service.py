import re
from pathlib import Path
from typing import Any

import yaml

from obsidian_mcp.models.note import Note
from obsidian_mcp.resources.config import logger, settings

_FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
_WIKILINK_RE = re.compile(r"\[\[([^\[\]|#]+?)(?:[|#][^\[\]]*)?\]\]")


class ObsidianService:
    def __init__(self):
        self.settings = settings
        self._vault_path = settings.vault.path

    def list_notes(
        self,
        relative_path: str = "",
        *,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> list[Path]:
        """Return all markdown files under the vault root or a subdirectory.

        Recursively discovers every `.md` file under the given path, optionally
        filtering out Obsidian-internal and trash folders.

        Args:
            relative_path (str, optional): Vault-relative folder to search.
                Pass an empty string to search from the vault root.
                Defaults to "".
            exclude_obsidian (bool, optional): When True, skip files inside
                the `.obsidian/` directory. Defaults to True.
            exclude_trash (bool, optional): When True, skip files inside
                the `.trash/` directory. Defaults to True.

        Returns:
            list[Path]: Sorted list of absolute `Path` objects for every
                matching `.md` file.

        Raises:
            FileNotFoundError: If `relative_path` does not exist within the vault.
        """
        base = self._vault_path / relative_path if relative_path else self._vault_path
        if not base.exists():
            raise FileNotFoundError(f"Path not found in vault: {relative_path!r}")
        paths = sorted(base.rglob("*.md"))
        if not (exclude_obsidian or exclude_trash):
            return paths
        filtered = []
        for p in paths:
            parts = p.relative_to(self._vault_path).parts
            if exclude_obsidian and ".obsidian" in parts:
                continue
            if exclude_trash and ".trash" in parts:
                continue
            filtered.append(p)
        return filtered

    def get_note(self, relative_path: str) -> Note:
        """Read and parse a single note by its vault-relative path.

        Reads the raw file content and delegates to `_parse_note` to extract
        frontmatter and body.

        Args:
            relative_path (str): Vault-relative path to the note file,
                e.g. `"folder/my-note.md"`. Not nullable.

        Returns:
            Note: Parsed `Note` dataclass instance with frontmatter, body,
                tags, and path fields populated.

        Raises:
            FileNotFoundError: If no file exists at the given vault-relative path.
        """
        full_path = self._vault_path / relative_path
        if not full_path.exists():
            raise FileNotFoundError(f"Note not found: {relative_path!r}")
        raw = full_path.read_text(encoding="utf-8")
        return self._parse_note(full_path, raw)

    def _parse_note(self, path: Path, raw: str) -> Note:
        """Parse YAML frontmatter and body text from raw note content.

        When frontmatter parsing is enabled in settings, attempts to extract
        and parse the YAML block delimited by `---`. If the YAML is invalid,
        a warning is logged and frontmatter falls back to an empty dict. When
        frontmatter parsing is disabled, the full raw text is treated as the body.

        Args:
            path (Path): Absolute path to the note file on disk. Not nullable.
            raw (str): Complete raw file content as a UTF-8 string. Not nullable.

        Returns:
            Note: `Note` dataclass with `path`, `relative_path`, `frontmatter`,
                `body`, and `raw` populated.

        Raises:
            ValueError: If `path` is not located within the vault directory
                (raised implicitly by `Path.relative_to`).
        """
        frontmatter: dict[str, Any] = {}
        body = raw

        if self.settings.vault.enable_frontmatter:
            match = _FRONTMATTER_RE.match(raw)
            if match:
                try:
                    frontmatter = yaml.safe_load(match.group(1)) or {}
                except yaml.YAMLError:
                    logger.warning("Failed to parse frontmatter for %s", path)
                body = raw[match.end() :]

        relative_path = str(path.relative_to(self._vault_path))
        return Note(
            path=path,
            relative_path=relative_path,
            frontmatter=frontmatter,
            body=body,
            raw=raw,
        )

    def search_notes(
        self,
        query: str,
        *,
        case_sensitive: bool = False,
        include_frontmatter: bool = True,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> list[tuple[Note, list[str]]]:
        """Search all vault notes for a literal query string.

        Scans each note's text for lines matching the query, returning up to
        `settings.search.max_results` results. Files that cannot be read are
        skipped with a warning.

        Args:
            query (str): Literal text to search for. Not nullable.
            case_sensitive (bool, optional): When True, the search is
                case-sensitive. Defaults to False.
            include_frontmatter (bool, optional): When True, the raw file
                content (including the frontmatter block) is searched. When
                False, only the note body is searched. Defaults to True.
            exclude_obsidian (bool, optional): Skip files inside `.obsidian/`.
                Defaults to True.
            exclude_trash (bool, optional): Skip files inside `.trash/`.
                Defaults to True.

        Returns:
            list[tuple[Note, list[str]]]: Each element is a `(Note, matching_lines)`
                pair where `matching_lines` is a list of lines from the note
                that contain the query. Limited to `settings.search.max_results`
                entries.

        Raises:
            FileNotFoundError: If the vault root does not exist (propagated
                from `list_notes`).
        """
        flags = 0 if case_sensitive else re.IGNORECASE
        pattern = re.compile(re.escape(query), flags)
        results: list[tuple[Note, list[str]]] = []

        for note_path in self.list_notes(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        ):
            try:
                raw = note_path.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s", note_path)
                continue

            note = self._parse_note(note_path, raw)
            search_text = raw if include_frontmatter else note.body
            matching_lines = [
                line for line in search_text.splitlines() if pattern.search(line)
            ]
            if matching_lines:
                results.append((note, matching_lines))
                if len(results) >= self.settings.search.max_results:
                    break

        return results

    def _serialize(self, body: str, frontmatter: dict[str, Any]) -> str:
        """Serialize frontmatter and body into raw note file content.

        When `frontmatter` is non-empty, writes a YAML block delimited by
        `---` before the body. When empty, returns the body as-is.

        Args:
            body (str): Note body text. Not nullable.
            frontmatter (dict[str, Any]): Frontmatter key-value pairs to
                serialize. Pass an empty dict to omit the frontmatter block.

        Returns:
            str: Raw note content suitable for writing directly to disk.
        """
        if frontmatter:
            fm_str = yaml.dump(
                frontmatter, default_flow_style=False, allow_unicode=True
            ).strip()
            return f"---\n{fm_str}\n---\n{body}"
        return body

    def create_note(
        self,
        relative_path: str,
        body: str,
        frontmatter: dict[str, Any] | None = None,
    ) -> Note:
        """Create a new note at the given vault-relative path.

        Creates any intermediate parent directories as needed. Raises if a
        file already exists at the target path.

        Args:
            relative_path (str): Vault-relative path for the new note,
                e.g. `"folder/my-note.md"`. Not nullable.
            body (str): Body text of the note. Not nullable.
            frontmatter (dict[str, Any] | None, optional): Key-value pairs to
                write as a YAML frontmatter block. Pass `None` or an empty
                dict to create the note without frontmatter. Defaults to None.

        Returns:
            Note: Parsed `Note` dataclass for the newly created file.

        Raises:
            FileExistsError: If a file already exists at `relative_path`.
        """
        full_path = self._vault_path / relative_path
        if full_path.exists():
            raise FileExistsError(f"Note already exists: {relative_path!r}")
        full_path.parent.mkdir(parents=True, exist_ok=True)
        raw = self._serialize(body, frontmatter or {})
        full_path.write_text(raw, encoding="utf-8")
        return self._parse_note(full_path, raw)

    def append_to_note(self, relative_path: str, content: str) -> Note:
        """Append text to the end of an existing note.

        Ensures a newline separator between the existing content and the
        appended text if the file does not already end with a newline.

        Args:
            relative_path (str): Vault-relative path to the target note,
                e.g. `"folder/my-note.md"`. Not nullable.
            content (str): Text to append to the note. Not nullable.

        Returns:
            Note: Parsed `Note` dataclass reflecting the updated file content.

        Raises:
            FileNotFoundError: If no file exists at the given vault-relative path.
        """
        full_path = self._vault_path / relative_path
        if not full_path.exists():
            raise FileNotFoundError(f"Note not found: {relative_path!r}")
        existing = full_path.read_text(encoding="utf-8")
        separator = "" if not existing or existing.endswith("\n") else "\n"
        raw = existing + separator + content
        full_path.write_text(raw, encoding="utf-8")
        return self._parse_note(full_path, raw)

    def update_note(
        self,
        relative_path: str,
        body: str,
        frontmatter: dict[str, Any] | None = None,
    ) -> Note:
        """Overwrite the body of an existing note, optionally replacing its frontmatter.

        When `frontmatter` is `None`, the note's existing frontmatter is
        preserved. When `frontmatter` is an empty dict, any existing
        frontmatter is removed. When a non-empty dict is provided, it
        replaces the existing frontmatter entirely.

        Args:
            relative_path (str): Vault-relative path to the target note,
                e.g. `"folder/my-note.md"`. Not nullable.
            body (str): New body text to write. Not nullable.
            frontmatter (dict[str, Any] | None, optional): Replacement
                frontmatter. `None` preserves existing frontmatter; an empty
                dict removes it; a non-empty dict replaces it. Defaults to None.

        Returns:
            Note: Parsed `Note` dataclass reflecting the updated file content.

        Raises:
            FileNotFoundError: If no file exists at the given vault-relative path.
        """
        full_path = self._vault_path / relative_path
        if not full_path.exists():
            raise FileNotFoundError(f"Note not found: {relative_path!r}")
        if frontmatter is None:
            frontmatter = self.get_note(relative_path).frontmatter
        raw = self._serialize(body, frontmatter)
        full_path.write_text(raw, encoding="utf-8")
        return self._parse_note(full_path, raw)

    def get_links(self, relative_path: str) -> list[str]:
        """Return all outgoing wikilink targets found in the body of a note.

        Parses Obsidian-style `[[target]]`, `[[target|alias]]`, and
        `[[target#heading]]` syntax, returning only the link target portion
        with surrounding whitespace stripped.

        Args:
            relative_path (str): Vault-relative path to the note,
                e.g. `"folder/my-note.md"`. Not nullable.

        Returns:
            list[str]: Wikilink targets in the order they appear in the note
                body, e.g. `["other-note", "folder/another"]`. Returns an
                empty list if the note contains no wikilinks.

        Raises:
            FileNotFoundError: If no file exists at the given vault-relative path.
        """
        note = self.get_note(relative_path)
        return [m.strip() for m in _WIKILINK_RE.findall(note.body)]

    def get_backlinks(self, relative_path: str) -> list[str]:
        """Return vault-relative paths of all notes that link to the given note.

        Scans every note in the vault for outgoing wikilinks and collects those
        whose target resolves to the specified note. A link matches when its
        target equals the note's stem (for bare links like `[[my-note]]`) or
        its extension-less relative path (for path links like
        `[[folder/my-note]]`). Files that cannot be read are skipped with a
        warning.

        Args:
            relative_path (str): Vault-relative path to the target note,
                e.g. `"folder/my-note.md"`. Not nullable.

        Returns:
            list[str]: Vault-relative paths of all notes that contain at least
                one wikilink pointing to the target note. Returns an empty list
                if no backlinks are found.

        Raises:
            FileNotFoundError: If no file exists at the given vault-relative path.
        """
        full_path = self._vault_path / relative_path
        if not full_path.exists():
            raise FileNotFoundError(f"Note not found: {relative_path!r}")
        target = Path(relative_path)
        target_stem = target.stem
        target_no_ext = relative_path.removesuffix(".md")
        backlinks: list[str] = []

        for note_path in self.list_notes():
            note_rel = str(note_path.relative_to(self._vault_path))
            if note_rel == relative_path:
                continue
            try:
                raw = note_path.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s", note_path)
                continue
            note = self._parse_note(note_path, raw)
            for link in _WIKILINK_RE.findall(note.body):
                link = link.strip()
                if link == target_stem or link == target_no_ext:
                    backlinks.append(note_rel)
                    break

        return backlinks

    def __repr__(self) -> str:
        return f"ObsidianService(vault={self._vault_path!r})"
