import re
from pathlib import Path
from typing import Any

import yaml

from obsidian_mcp.models.attachment import Attachment
from obsidian_mcp.models.note import Note
from obsidian_mcp.models.vault import BrokenLink, Vault
from obsidian_mcp.resources.config import logger, settings

_FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
_WIKILINK_RE = re.compile(r"\[\[([^\[\]|#]+?)(?:[|#][^\[\]]*)?\]\]")
_MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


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

    def update_frontmatter(self, relative_path: str, updates: dict[str, Any]) -> Note:
        """Merge-patch specific frontmatter keys without rewriting the body.

        Reads the existing frontmatter, applies `updates` on top (adding or
        replacing keys), then writes the result back. Keys whose value is
        ``None`` are removed from the frontmatter. The note body is preserved
        exactly as-is.

        Args:
            relative_path (str): Vault-relative path to the note,
                e.g. `"folder/my-note.md"`. Not nullable.
            updates (dict[str, Any]): Keys to add, update, or remove.
                Set a key to ``None`` to delete it from the frontmatter.

        Returns:
            Note: Parsed `Note` dataclass reflecting the updated frontmatter.

        Raises:
            FileNotFoundError: If no file exists at the given vault-relative path.
        """
        note = self.get_note(relative_path)
        fm = dict(note.frontmatter)
        for key, value in updates.items():
            if value is None:
                fm.pop(key, None)
            else:
                fm[key] = value
        return self.update_note(relative_path, note.body, frontmatter=fm)

    def list_tags(
        self,
        *,
        include_counts: bool = False,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> list[str] | dict[str, int]:
        """Return all unique tags across the vault, optionally with counts.

        Scans every note's tags (frontmatter + inline) and collects them.
        When `include_counts` is False, returns a sorted list of unique tag
        names. When True, returns a dict mapping each tag to the number of
        notes it appears in.

        Args:
            include_counts (bool, optional): When True, return a
                ``{tag: count}`` dict instead of a plain list. Defaults to False.
            exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
                Defaults to True.
            exclude_trash (bool, optional): Skip notes inside `.trash/`.
                Defaults to True.

        Returns:
            list[str] | dict[str, int]: Sorted list of unique tag strings, or
                a dict mapping tag -> note count when `include_counts` is True.

        Raises:
            FileNotFoundError: If the vault root does not exist (propagated
                from `list_notes`).
        """
        counts: dict[str, int] = {}
        for note_path in self.list_notes(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        ):
            try:
                raw = note_path.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s", note_path)
                continue
            note = self._parse_note(note_path, raw)
            for tag in note.tags:
                counts[tag] = counts.get(tag, 0) + 1

        if include_counts:
            return counts
        return sorted(counts.keys())

    def get_notes_by_tag(
        self,
        tag: str,
        *,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> list[Note]:
        """Return all notes that contain the given tag (frontmatter or inline).

        Convenience wrapper around `search_by_tag` for the single-tag case.
        Matching is case-insensitive.

        Args:
            tag (str): Tag name to search for (without leading `#`).
                Not nullable.
            exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
                Defaults to True.
            exclude_trash (bool, optional): Skip notes inside `.trash/`.
                Defaults to True.

        Returns:
            list[Note]: Notes that contain the tag, in vault sort order.

        Raises:
            FileNotFoundError: If the vault root does not exist (propagated
                from `list_notes`).
        """
        return self.search_by_tag(
            [tag],
            match_all=False,
            exclude_obsidian=exclude_obsidian,
            exclude_trash=exclude_trash,
        )

    def delete_note(self, relative_path: str, *, permanent: bool = False) -> None:
        """Delete a note by moving it to .trash/ or removing it permanently.

        When `permanent` is False (default), the note is moved into a `.trash/`
        directory at the vault root, preserving its relative directory structure.
        When `permanent` is True, the file is deleted from disk immediately.

        Args:
            relative_path (str): Vault-relative path to the note to delete,
                e.g. `"folder/my-note.md"`. Not nullable.
            permanent (bool, optional): When True, delete the file outright
                instead of moving it to .trash/. Defaults to False.

        Raises:
            FileNotFoundError: If no file exists at the given vault-relative path.
        """
        full_path = self._vault_path / relative_path
        if not full_path.exists():
            raise FileNotFoundError(f"Note not found: {relative_path!r}")
        if permanent:
            full_path.unlink()
        else:
            trash_dir = self._vault_path / ".trash"
            dest = trash_dir / relative_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            full_path.rename(dest)

    def move_note(self, relative_path: str, new_relative_path: str) -> Note:
        """Move or rename a note and update all vault wikilinks that reference it.

        The source note is moved to `new_relative_path`. Every other note in the
        vault is scanned for wikilinks pointing to the old location (by stem or
        path) and those links are rewritten to use the new stem or path.

        Args:
            relative_path (str): Current vault-relative path of the note,
                e.g. `"folder/old-name.md"`. Not nullable.
            new_relative_path (str): Destination vault-relative path,
                e.g. `"folder/new-name.md"`. Not nullable.

        Returns:
            Note: Parsed `Note` dataclass for the note at its new location.

        Raises:
            FileNotFoundError: If the source note does not exist.
            FileExistsError: If a note already exists at `new_relative_path`.
        """
        src = self._vault_path / relative_path
        if not src.exists():
            raise FileNotFoundError(f"Note not found: {relative_path!r}")
        dst = self._vault_path / new_relative_path
        if dst.exists():
            raise FileExistsError(f"Note already exists: {new_relative_path!r}")

        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)

        # Build the set of old link targets that resolve to this note
        old_target = Path(relative_path)
        old_stem = old_target.stem
        old_no_ext = relative_path.removesuffix(".md")

        new_target = Path(new_relative_path)
        new_stem = new_target.stem
        new_no_ext = new_relative_path.removesuffix(".md")

        def _rewrite_link(match: re.Match) -> str:
            inner = match.group(1).strip()
            # Preserve any alias or heading suffix after | or #
            suffix_match = re.search(r"([|#].*)$", match.group(0)[2:-2])
            suffix = suffix_match.group(0) if suffix_match else ""
            if inner == old_stem:
                return f"[[{new_stem}{suffix}]]"
            if inner == old_no_ext:
                return f"[[{new_no_ext}{suffix}]]"
            return match.group(0)

        for note_path in self.list_notes():
            note_rel = str(note_path.relative_to(self._vault_path))
            if note_rel == new_relative_path:
                continue
            try:
                raw = note_path.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s during move", note_path)
                continue
            updated = _WIKILINK_RE.sub(_rewrite_link, raw)
            if updated != raw:
                note_path.write_text(updated, encoding="utf-8")

        return self._parse_note(dst, dst.read_text(encoding="utf-8"))

    def search_by_tag(
        self,
        tags: list[str],
        *,
        match_all: bool = False,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> list[Note]:
        """Return all notes whose tags include one or more of the given tags.

        Each note's tags are the union of its frontmatter `tags` field and any
        inline `#tag` tokens in the body. Matching is case-insensitive.

        Args:
            tags (list[str]): Tag names to search for (without leading `#`).
                Not nullable. Must contain at least one entry.
            match_all (bool, optional): When True, only return notes that
                contain *all* of the specified tags. When False (default),
                return notes that contain *any* of the specified tags.
            exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
                Defaults to True.
            exclude_trash (bool, optional): Skip notes inside `.trash/`.
                Defaults to True.

        Returns:
            list[Note]: Notes whose tag set satisfies the match criterion,
                in the order they are discovered (vault sort order).

        Raises:
            FileNotFoundError: If the vault root does not exist (propagated
                from `list_notes`).
        """
        query_tags = {t.lower() for t in tags}
        results: list[Note] = []

        for note_path in self.list_notes(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        ):
            try:
                raw = note_path.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s", note_path)
                continue
            note = self._parse_note(note_path, raw)
            note_tags = {t.lower() for t in note.tags}
            if match_all:
                if query_tags <= note_tags:
                    results.append(note)
            else:
                if query_tags & note_tags:
                    results.append(note)

        return results

    def get_note_graph(
        self,
        relative_path: str = "",
        *,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> dict:
        """Return a graph of notes and wikilinks as nodes and edges.

        Scans all notes under the vault (or the given subdirectory) and builds
        a graph where each node represents a note and each edge represents a
        wikilink from one note to another. Links to notes that do not exist in
        the vault are included as dangling nodes.

        Args:
            relative_path (str, optional): Vault-relative subdirectory to
                scope the graph to. Defaults to "" (entire vault).
            exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
                Defaults to True.
            exclude_trash (bool, optional): Skip notes inside `.trash/`.
                Defaults to True.

        Returns:
            dict: A dictionary with:
                - `nodes` (list[dict]): Each dict has `id` (vault-relative path
                  or bare title for unresolved links) and `exists` (bool).
                - `edges` (list[dict]): Each dict has `source` (vault-relative
                  path of the linking note) and `target` (resolved or raw link
                  target id).

        Raises:
            FileNotFoundError: If `relative_path` does not exist (propagated
                from `list_notes`).
        """
        note_paths = self.list_notes(
            relative_path,
            exclude_obsidian=exclude_obsidian,
            exclude_trash=exclude_trash,
        )

        # Build a lookup from stem -> relative_path for resolution
        stem_to_rel: dict[str, str] = {}
        no_ext_to_rel: dict[str, str] = {}
        existing_rels: set[str] = set()
        for p in note_paths:
            rel = str(p.relative_to(self._vault_path))
            existing_rels.add(rel)
            stem_to_rel[p.stem] = rel
            no_ext_to_rel[rel.removesuffix(".md")] = rel

        nodes: dict[str, bool] = {rel: True for rel in existing_rels}
        edges: list[dict] = []

        for p in note_paths:
            source_rel = str(p.relative_to(self._vault_path))
            try:
                raw = p.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s", p)
                continue
            note = self._parse_note(p, raw)
            for link in _WIKILINK_RE.findall(note.body):
                link = link.strip()
                # Resolve link to a vault-relative path
                if link in no_ext_to_rel:
                    target_id = no_ext_to_rel[link]
                elif link in stem_to_rel:
                    target_id = stem_to_rel[link]
                else:
                    target_id = link
                    nodes.setdefault(target_id, False)
                edges.append({"source": source_rel, "target": target_id})

        return {
            "nodes": [{"id": nid, "exists": ex} for nid, ex in nodes.items()],
            "edges": edges,
        }

    def list_folders(
        self,
        relative_path: str = "",
        *,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> list[str]:
        """Return all subdirectory paths within the vault or a given sub-path.

        Recursively discovers every directory under the given base, returning
        paths relative to the vault root in sorted order.

        Args:
            relative_path (str, optional): Vault-relative base to search under.
                Defaults to "" (vault root).
            exclude_obsidian (bool, optional): Skip directories named
                `.obsidian`. Defaults to True.
            exclude_trash (bool, optional): Skip directories named `.trash`.
                Defaults to True.

        Returns:
            list[str]: Sorted vault-relative paths of every matching directory,
                e.g. `["projects", "projects/2025", "daily"]`.

        Raises:
            FileNotFoundError: If `relative_path` does not exist in the vault.
        """
        base = self._vault_path / relative_path if relative_path else self._vault_path
        if not base.exists():
            raise FileNotFoundError(f"Path not found in vault: {relative_path!r}")

        folders: list[str] = []
        for p in sorted(base.rglob("*")):
            if not p.is_dir():
                continue
            parts = p.relative_to(self._vault_path).parts
            if exclude_obsidian and ".obsidian" in parts:
                continue
            if exclude_trash and ".trash" in parts:
                continue
            folders.append(str(p.relative_to(self._vault_path)))
        return folders

    def find_broken_links(
        self,
        *,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> list[BrokenLink]:
        """Scan all vault notes for wikilinks that point to non-existent notes.

        A link is considered broken when its target cannot be resolved to any
        known note by stem (e.g. `[[my-note]]`) or by path without extension
        (e.g. `[[folder/my-note]]`).

        Args:
            exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
                Defaults to True.
            exclude_trash (bool, optional): Skip notes inside `.trash/`.
                Defaults to True.

        Returns:
            list[BrokenLink]: Every unresolvable link found, each carrying the
                `source` note path and the raw `target` string.

        Raises:
            FileNotFoundError: If the vault root does not exist.
        """
        note_paths = self.list_notes(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        )
        stem_index: set[str] = set()
        no_ext_index: set[str] = set()
        for p in note_paths:
            stem_index.add(p.stem)
            rel = str(p.relative_to(self._vault_path))
            no_ext_index.add(rel.removesuffix(".md"))

        broken: list[BrokenLink] = []
        for p in note_paths:
            source_rel = str(p.relative_to(self._vault_path))
            try:
                raw = p.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s", p)
                continue
            note = self._parse_note(p, raw)
            for link in _WIKILINK_RE.findall(note.body):
                link = link.strip()
                if link not in stem_index and link not in no_ext_index:
                    broken.append(BrokenLink(source=source_rel, target=link))

        return broken

    def find_orphans(
        self,
        *,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> list[Note]:
        """Return all notes that have no incoming wikilinks from other notes.

        Builds a set of all link targets across the vault in a single pass,
        then returns notes whose resolved path appears in no other note's links.

        Args:
            exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
                Defaults to True.
            exclude_trash (bool, optional): Skip notes inside `.trash/`.
                Defaults to True.

        Returns:
            list[Note]: Notes with zero incoming backlinks, in vault sort order.

        Raises:
            FileNotFoundError: If the vault root does not exist.
        """
        note_paths = self.list_notes(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        )

        # Build lookup maps for link resolution (same logic as get_note_graph)
        stem_to_rel: dict[str, str] = {}
        no_ext_to_rel: dict[str, str] = {}
        for p in note_paths:
            rel = str(p.relative_to(self._vault_path))
            stem_to_rel[p.stem] = rel
            no_ext_to_rel[rel.removesuffix(".md")] = rel

        # Collect every vault-relative path that is the target of at least one link
        linked_to: set[str] = set()
        parsed: dict[str, Note] = {}

        for p in note_paths:
            rel = str(p.relative_to(self._vault_path))
            try:
                raw = p.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s", p)
                continue
            note = self._parse_note(p, raw)
            parsed[rel] = note
            for link in _WIKILINK_RE.findall(note.body):
                link = link.strip()
                if link in no_ext_to_rel:
                    linked_to.add(no_ext_to_rel[link])
                elif link in stem_to_rel:
                    linked_to.add(stem_to_rel[link])

        return [
            parsed[rel]
            for p in note_paths
            if (rel := str(p.relative_to(self._vault_path))) in parsed
            and rel not in linked_to
        ]

    def get_vault_stats(
        self,
        *,
        exclude_obsidian: bool = True,
        exclude_trash: bool = True,
    ) -> Vault:
        """Return a snapshot of vault-level statistics and health metrics.

        Aggregates note count, folder count, unique tags, broken links, and
        orphan notes into a single `Vault` dataclass. Each sub-metric is
        computed via the corresponding service method so results are consistent.

        Args:
            exclude_obsidian (bool, optional): Skip notes/folders inside
                `.obsidian/`. Defaults to True.
            exclude_trash (bool, optional): Skip notes/folders inside `.trash/`.
                Defaults to True.

        Returns:
            Vault: Populated `Vault` dataclass with all health metrics.

        Raises:
            FileNotFoundError: If the vault root does not exist.
        """
        note_paths = self.list_notes(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        )
        folders = self.list_folders(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        )
        unique_tags = self.list_tags(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        )
        broken = self.find_broken_links(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        )
        orphans = self.find_orphans(
            exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
        )

        attachment_count = 0
        unused_attachment_paths: list[str] = []
        if self.settings.vault.attachment_path is not None:
            attachment_count = len(self.list_attachments())
            unused_attachment_paths = [
                a.relative_path for a in self.find_unused_attachments()
            ]

        return Vault(
            path=self._vault_path,
            note_count=len(note_paths),
            folder_count=len(folders),
            unique_tags=unique_tags,
            broken_links=broken,
            orphan_paths=[o.relative_path for o in orphans],
            attachment_count=attachment_count,
            unused_attachment_paths=unused_attachment_paths,
        )

    def _require_attachment_path(self) -> Path:
        """Return the configured attachment path or raise ValueError."""
        if self.settings.vault.attachment_path is None:
            raise ValueError(
                "attachment_path is not configured. "
                "Set OBSIDIAN_VAULT__ATTACHMENT_PATH to use attachment features."
            )
        return self.settings.vault.attachment_path

    def list_attachments(self, relative_path: str = "") -> list[Attachment]:
        """Return all attachment files under the attachment root or a subdirectory.

        Args:
            relative_path (str, optional): Path relative to the attachment root.
                Defaults to "" (entire attachment directory).

        Returns:
            list[Attachment]: Sorted list of Attachment instances.

        Raises:
            FileNotFoundError: If the subdirectory does not exist.
            ValueError: If attachment_path is not configured.
        """
        base_root = self._require_attachment_path()
        base = base_root / relative_path if relative_path else base_root
        if not base.exists():
            raise FileNotFoundError(f"Attachment path not found: {relative_path!r}")
        attachments: list[Attachment] = []
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            rel = str(p.relative_to(base_root))
            attachments.append(
                Attachment(
                    path=p,
                    relative_path=rel,
                    name=p.name,
                    suffix=p.suffix,
                    size=p.stat().st_size,
                )
            )
        return attachments

    def get_attachment_info(self, relative_path: str) -> Attachment:
        """Return metadata for a single attachment file.

        Args:
            relative_path (str): Path relative to the attachment root.

        Returns:
            Attachment: Metadata for the requested file.

        Raises:
            FileNotFoundError: If the file does not exist.
            ValueError: If attachment_path is not configured.
        """
        base_root = self._require_attachment_path()
        full_path = base_root / relative_path
        if not full_path.exists():
            raise FileNotFoundError(f"Attachment not found: {relative_path!r}")
        return Attachment(
            path=full_path,
            relative_path=relative_path,
            name=full_path.name,
            suffix=full_path.suffix,
            size=full_path.stat().st_size,
        )

    def find_unused_attachments(self) -> list[Attachment]:
        """Return attachments not referenced by any note in the vault.

        Scans all notes for wikilinks (``![[file.ext]]``) and markdown image
        links (``![alt](path/file.ext)``), then returns attachments whose
        filename is not mentioned by any note. Matching is case-insensitive.

        Returns:
            list[Attachment]: Attachments with no matching reference in any note.

        Raises:
            ValueError: If attachment_path is not configured.
        """
        self._require_attachment_path()
        attachments = self.list_attachments()

        referenced: set[str] = set()
        for note_path in self.list_notes():
            try:
                raw = note_path.read_text(encoding="utf-8")
            except OSError:
                logger.warning("Could not read %s", note_path)
                continue
            note = self._parse_note(note_path, raw)
            for link in _WIKILINK_RE.findall(note.body):
                referenced.add(Path(link.strip()).name.lower())
            for link in _MD_LINK_RE.findall(note.body):
                clean = link.split("?")[0].split("#")[0]
                referenced.add(Path(clean).name.lower())

        return [a for a in attachments if a.name.lower() not in referenced]

    def __repr__(self) -> str:
        return f"ObsidianService(vault={self._vault_path!r})"
