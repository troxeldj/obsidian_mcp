from obsidian_mcp.services.obsidian_service import ObsidianService

_service = ObsidianService()


def list_notes(
    relative_path: str = "",
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> list[str]:
    """List all notes in the vault or a subdirectory.

    Delegates to `ObsidianService.list_notes` and converts the returned
    absolute `Path` objects to vault-relative string paths.

    Args:
        relative_path (str, optional): Vault-relative folder to search.
            Pass an empty string to list from the vault root.
            Defaults to "".
        exclude_obsidian (bool, optional): When True, omit notes inside
            the `.obsidian/` directory. Defaults to True.
        exclude_trash (bool, optional): When True, omit notes inside
            the `.trash/` directory. Defaults to True.

    Returns:
        list[str]: Sorted list of vault-relative note paths as strings,
            e.g. `["folder/my-note.md", "note.md"]`.

    Raises:
        FileNotFoundError: If `relative_path` does not exist within the vault.
    """
    paths = _service.list_notes(
        relative_path, exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
    )
    return [str(p.relative_to(_service._vault_path)) for p in paths]


def get_note(relative_path: str) -> dict:
    """Read and return a note's content and metadata by its vault-relative path.

    Args:
        relative_path (str): Vault-relative path to the note,
            e.g. `"folder/my-note.md"`. Not nullable.

    Returns:
        dict: A dictionary with the following keys:
            - `path` (str): Vault-relative path to the note.
            - `title` (str): Title from frontmatter, or the file stem if absent.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Parsed YAML frontmatter key-value pairs.
            - `body` (str): Note body text with the frontmatter block removed.

    Raises:
        FileNotFoundError: If no file exists at the given vault-relative path.
    """
    note = _service.get_note(relative_path)
    return {
        "path": note.relative_path,
        "title": note.title,
        "tags": note.tags,
        "frontmatter": note.frontmatter,
        "body": note.body,
    }


def search_notes(
    query: str,
    case_sensitive: bool = False,
    include_frontmatter: bool = True,
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> list[dict]:
    """Search all vault notes for a literal query string.

    Returns matching notes alongside the specific lines that contain the query,
    up to the configured `search.max_results` limit.

    Args:
        query (str): Literal text to search for. Not nullable.
        case_sensitive (bool, optional): When True, the match is
            case-sensitive. Defaults to False.
        include_frontmatter (bool, optional): When True, the raw file
            content (including the frontmatter block) is searched. When
            False, only the note body is searched. Defaults to True.
        exclude_obsidian (bool, optional): Skip files inside `.obsidian/`.
            Defaults to True.
        exclude_trash (bool, optional): Skip files inside `.trash/`.
            Defaults to True.

    Returns:
        list[dict]: Each dict represents a matching note and contains:
            - `path` (str): Vault-relative path to the note.
            - `title` (str): Note title.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `matching_lines` (list[str]): Lines from the note that
              contain the query string.

    Raises:
        FileNotFoundError: If the vault root does not exist.
    """
    results = _service.search_notes(
        query,
        case_sensitive=case_sensitive,
        include_frontmatter=include_frontmatter,
        exclude_obsidian=exclude_obsidian,
        exclude_trash=exclude_trash,
    )
    return [
        {
            "path": note.relative_path,
            "title": note.title,
            "tags": note.tags,
            "matching_lines": matching_lines,
        }
        for note, matching_lines in results
    ]


def create_note(
    relative_path: str,
    body: str,
    frontmatter: dict | None = None,
) -> dict:
    """Create a new note at the given vault-relative path.

    Args:
        relative_path (str): Vault-relative path for the new note,
            e.g. `"folder/my-note.md"`. Not nullable.
        body (str): Body text of the note. Not nullable.
        frontmatter (dict | None, optional): Key-value pairs to write as a
            YAML frontmatter block. Pass `None` or an empty dict to create
            the note without frontmatter. Defaults to None.

    Returns:
        dict: A dictionary with the following keys reflecting the new note:
            - `path` (str): Vault-relative path to the note.
            - `title` (str): Title from frontmatter, or the file stem.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Parsed YAML frontmatter key-value pairs.
            - `body` (str): Note body text.

    Raises:
        FileExistsError: If a note already exists at `relative_path`.
    """
    note = _service.create_note(relative_path, body, frontmatter)
    return {
        "path": note.relative_path,
        "title": note.title,
        "tags": note.tags,
        "frontmatter": note.frontmatter,
        "body": note.body,
    }


def append_to_note(relative_path: str, content: str) -> dict:
    """Append text to the end of an existing note without overwriting it.

    Args:
        relative_path (str): Vault-relative path to the target note,
            e.g. `"folder/my-note.md"`. Not nullable.
        content (str): Text to append. Not nullable.

    Returns:
        dict: A dictionary with the following keys reflecting the updated note:
            - `path` (str): Vault-relative path to the note.
            - `title` (str): Title from frontmatter, or the file stem.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Parsed YAML frontmatter key-value pairs.
            - `body` (str): Full note body text after appending.

    Raises:
        FileNotFoundError: If no note exists at the given vault-relative path.
    """
    note = _service.append_to_note(relative_path, content)
    return {
        "path": note.relative_path,
        "title": note.title,
        "tags": note.tags,
        "frontmatter": note.frontmatter,
        "body": note.body,
    }


def update_note(
    relative_path: str,
    body: str,
    frontmatter: dict | None = None,
) -> dict:
    """Overwrite the body of an existing note, optionally replacing its frontmatter.

    When `frontmatter` is `None`, the note's existing frontmatter is preserved.
    When `frontmatter` is an empty dict, any existing frontmatter is removed.
    When a non-empty dict is provided, it replaces the existing frontmatter.

    Args:
        relative_path (str): Vault-relative path to the target note,
            e.g. `"folder/my-note.md"`. Not nullable.
        body (str): New body text to write. Not nullable.
        frontmatter (dict | None, optional): Replacement frontmatter.
            `None` preserves existing frontmatter; an empty dict removes it;
            a non-empty dict replaces it. Defaults to None.

    Returns:
        dict: A dictionary with the following keys reflecting the updated note:
            - `path` (str): Vault-relative path to the note.
            - `title` (str): Title from frontmatter, or the file stem.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Parsed YAML frontmatter key-value pairs.
            - `body` (str): Note body text after update.

    Raises:
        FileNotFoundError: If no note exists at the given vault-relative path.
    """
    note = _service.update_note(relative_path, body, frontmatter)
    return {
        "path": note.relative_path,
        "title": note.title,
        "tags": note.tags,
        "frontmatter": note.frontmatter,
        "body": note.body,
    }


def get_links(relative_path: str) -> list[str]:
    """Return all outgoing wikilink targets from a note's body.

    Parses Obsidian-style `[[target]]`, `[[target|alias]]`, and
    `[[target#heading]]` syntax, returning only the target portion.

    Args:
        relative_path (str): Vault-relative path to the note,
            e.g. `"folder/my-note.md"`. Not nullable.

    Returns:
        list[str]: Wikilink targets in the order they appear in the note body,
            e.g. `["other-note", "folder/another"]`. Returns an empty list
            if the note contains no wikilinks.

    Raises:
        FileNotFoundError: If no file exists at the given vault-relative path.
    """
    return _service.get_links(relative_path)


def update_frontmatter(relative_path: str, updates: dict) -> dict:
    """Merge-patch specific frontmatter keys without rewriting the body.

    Keys present in `updates` are added or replaced in the existing frontmatter.
    Set a key to ``None`` to remove it. The note body is preserved unchanged.

    Args:
        relative_path (str): Vault-relative path to the note,
            e.g. `"folder/my-note.md"`. Not nullable.
        updates (dict): Keys to add, update, or remove. Set a key to ``None``
            to delete it from the frontmatter.

    Returns:
        dict: A dictionary reflecting the updated note:
            - `path` (str): Vault-relative path.
            - `title` (str): Note title.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Updated frontmatter key-value pairs.
            - `body` (str): Note body text (unchanged).

    Raises:
        FileNotFoundError: If no file exists at the given vault-relative path.
    """
    note = _service.update_frontmatter(relative_path, updates)
    return {
        "path": note.relative_path,
        "title": note.title,
        "tags": note.tags,
        "frontmatter": note.frontmatter,
        "body": note.body,
    }


def list_tags(
    include_counts: bool = False,
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> list[str] | dict[str, int]:
    """Return all unique tags across the vault, optionally with note counts.

    Args:
        include_counts (bool, optional): When True, return a ``{tag: count}``
            dict instead of a plain sorted list. Defaults to False.
        exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
            Defaults to True.
        exclude_trash (bool, optional): Skip notes inside `.trash/`.
            Defaults to True.

    Returns:
        list[str] | dict[str, int]: Sorted list of unique tag strings, or a
            dict mapping tag -> note count when `include_counts` is True.

    Raises:
        FileNotFoundError: If the vault root does not exist.
    """
    return _service.list_tags(
        include_counts=include_counts,
        exclude_obsidian=exclude_obsidian,
        exclude_trash=exclude_trash,
    )


def get_notes_by_tag(
    tag: str,
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> list[dict]:
    """Return all notes that contain the given tag (frontmatter or inline).

    Matching is case-insensitive.

    Args:
        tag (str): Tag name to search for (without leading `#`). Not nullable.
        exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
            Defaults to True.
        exclude_trash (bool, optional): Skip notes inside `.trash/`.
            Defaults to True.

    Returns:
        list[dict]: Each dict represents a matching note and contains:
            - `path` (str): Vault-relative path.
            - `title` (str): Note title.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Parsed YAML frontmatter key-value pairs.
            - `body` (str): Note body text.

    Raises:
        FileNotFoundError: If the vault root does not exist.
    """
    notes = _service.get_notes_by_tag(
        tag,
        exclude_obsidian=exclude_obsidian,
        exclude_trash=exclude_trash,
    )
    return [
        {
            "path": note.relative_path,
            "title": note.title,
            "tags": note.tags,
            "frontmatter": note.frontmatter,
            "body": note.body,
        }
        for note in notes
    ]


def delete_note(relative_path: str, permanent: bool = False) -> None:
    """Delete a note by moving it to .trash/ or removing it permanently.

    When `permanent` is False (default), the note is moved into a `.trash/`
    directory at the vault root. When `permanent` is True, the file is deleted
    from disk immediately.

    Args:
        relative_path (str): Vault-relative path to the note to delete,
            e.g. `"folder/my-note.md"`. Not nullable.
        permanent (bool, optional): When True, delete the file outright
            instead of moving it to .trash/. Defaults to False.

    Raises:
        FileNotFoundError: If no file exists at the given vault-relative path.
    """
    _service.delete_note(relative_path, permanent=permanent)


def move_note(relative_path: str, new_relative_path: str) -> dict:
    """Move or rename a note and update all vault wikilinks that reference it.

    Args:
        relative_path (str): Current vault-relative path of the note,
            e.g. `"folder/old-name.md"`. Not nullable.
        new_relative_path (str): Destination vault-relative path,
            e.g. `"folder/new-name.md"`. Not nullable.

    Returns:
        dict: A dictionary reflecting the note at its new location:
            - `path` (str): New vault-relative path.
            - `title` (str): Note title.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Parsed YAML frontmatter key-value pairs.
            - `body` (str): Note body text.

    Raises:
        FileNotFoundError: If the source note does not exist.
        FileExistsError: If a note already exists at `new_relative_path`.
    """
    note = _service.move_note(relative_path, new_relative_path)
    return {
        "path": note.relative_path,
        "title": note.title,
        "tags": note.tags,
        "frontmatter": note.frontmatter,
        "body": note.body,
    }


def search_by_tag(
    tags: list[str],
    match_all: bool = False,
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> list[dict]:
    """Return all notes whose tags include one or more of the given tags.

    Matching is case-insensitive and covers both frontmatter and inline tags.

    Args:
        tags (list[str]): Tag names to search for (without leading `#`).
            Not nullable.
        match_all (bool, optional): When True, only return notes that contain
            *all* of the specified tags. When False (default), return notes
            that contain *any* of the specified tags.
        exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
            Defaults to True.
        exclude_trash (bool, optional): Skip notes inside `.trash/`.
            Defaults to True.

    Returns:
        list[dict]: Each dict represents a matching note and contains:
            - `path` (str): Vault-relative path.
            - `title` (str): Note title.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Parsed YAML frontmatter key-value pairs.
            - `body` (str): Note body text.

    Raises:
        FileNotFoundError: If the vault root does not exist.
    """
    notes = _service.search_by_tag(
        tags,
        match_all=match_all,
        exclude_obsidian=exclude_obsidian,
        exclude_trash=exclude_trash,
    )
    return [
        {
            "path": note.relative_path,
            "title": note.title,
            "tags": note.tags,
            "frontmatter": note.frontmatter,
            "body": note.body,
        }
        for note in notes
    ]


def get_note_graph(
    relative_path: str = "",
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> dict:
    """Return a graph of notes and wikilinks as nodes and edges.

    Args:
        relative_path (str, optional): Vault-relative subdirectory to scope the
            graph to. Defaults to "" (entire vault).
        exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
            Defaults to True.
        exclude_trash (bool, optional): Skip notes inside `.trash/`.
            Defaults to True.

    Returns:
        dict: A dictionary with:
            - `nodes` (list[dict]): Each dict has `id` (vault-relative path or
              bare title for unresolved links) and `exists` (bool).
            - `edges` (list[dict]): Each dict has `source` (vault-relative path
              of the linking note) and `target` (resolved or raw link target id).

    Raises:
        FileNotFoundError: If `relative_path` does not exist in the vault.
    """
    return _service.get_note_graph(
        relative_path,
        exclude_obsidian=exclude_obsidian,
        exclude_trash=exclude_trash,
    )


def list_folders(
    relative_path: str = "",
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> list[str]:
    """Return all subdirectory paths within the vault or a given sub-path.

    Args:
        relative_path (str, optional): Vault-relative base to search under.
            Defaults to "" (vault root).
        exclude_obsidian (bool, optional): Skip `.obsidian/` directories.
            Defaults to True.
        exclude_trash (bool, optional): Skip `.trash/` directories.
            Defaults to True.

    Returns:
        list[str]: Sorted vault-relative paths of every matching directory.

    Raises:
        FileNotFoundError: If `relative_path` does not exist in the vault.
    """
    return _service.list_folders(
        relative_path,
        exclude_obsidian=exclude_obsidian,
        exclude_trash=exclude_trash,
    )


def find_broken_links(
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> list[dict]:
    """Scan all vault notes for wikilinks that point to non-existent notes.

    Args:
        exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
            Defaults to True.
        exclude_trash (bool, optional): Skip notes inside `.trash/`.
            Defaults to True.

    Returns:
        list[dict]: Each dict represents a broken link and contains:
            - `source` (str): Vault-relative path of the note with the link.
            - `target` (str): The raw wikilink target that could not be resolved.

    Raises:
        FileNotFoundError: If the vault root does not exist.
    """
    broken = _service.find_broken_links(
        exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
    )
    return [{"source": b.source, "target": b.target} for b in broken]


def find_orphans(
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> list[dict]:
    """Return all notes that have no incoming wikilinks from other notes.

    Args:
        exclude_obsidian (bool, optional): Skip notes inside `.obsidian/`.
            Defaults to True.
        exclude_trash (bool, optional): Skip notes inside `.trash/`.
            Defaults to True.

    Returns:
        list[dict]: Each dict represents an orphan note and contains:
            - `path` (str): Vault-relative path.
            - `title` (str): Note title.
            - `tags` (list[str]): Combined frontmatter and inline tags.
            - `frontmatter` (dict): Parsed YAML frontmatter key-value pairs.
            - `body` (str): Note body text.

    Raises:
        FileNotFoundError: If the vault root does not exist.
    """
    notes = _service.find_orphans(
        exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
    )
    return [
        {
            "path": note.relative_path,
            "title": note.title,
            "tags": note.tags,
            "frontmatter": note.frontmatter,
            "body": note.body,
        }
        for note in notes
    ]


def get_vault_stats(
    exclude_obsidian: bool = True,
    exclude_trash: bool = True,
) -> dict:
    """Return a snapshot of vault-level statistics and health metrics.

    Args:
        exclude_obsidian (bool, optional): Skip notes/folders inside
            `.obsidian/`. Defaults to True.
        exclude_trash (bool, optional): Skip notes/folders inside `.trash/`.
            Defaults to True.

    Returns:
        dict: A dictionary with:
            - `note_count` (int): Total number of notes.
            - `folder_count` (int): Total number of subdirectories.
            - `tag_count` (int): Number of unique tags.
            - `unique_tags` (list[str]): All distinct tags, sorted.
            - `broken_link_count` (int): Number of unresolvable wikilinks.
            - `broken_links` (list[dict]): Each with `source` and `target`.
            - `orphan_count` (int): Number of notes with no incoming links.
            - `orphan_paths` (list[str]): Vault-relative paths of orphan notes.

    Raises:
        FileNotFoundError: If the vault root does not exist.
    """
    vault = _service.get_vault_stats(
        exclude_obsidian=exclude_obsidian, exclude_trash=exclude_trash
    )
    return {
        "note_count": vault.note_count,
        "folder_count": vault.folder_count,
        "tag_count": vault.tag_count,
        "unique_tags": vault.unique_tags,
        "broken_link_count": vault.broken_link_count,
        "broken_links": [
            {"source": b.source, "target": b.target} for b in vault.broken_links
        ],
        "orphan_count": vault.orphan_count,
        "orphan_paths": vault.orphan_paths,
        "attachment_count": vault.attachment_count,
        "unused_attachment_count": vault.unused_attachment_count,
        "unused_attachment_paths": vault.unused_attachment_paths,
    }


def _attachment_to_dict(a) -> dict:
    return {"path": a.relative_path, "name": a.name, "suffix": a.suffix, "size": a.size}


def list_attachments(relative_path: str = "") -> list[dict]:
    """List all attachment files under the attachment root or a subdirectory.

    Args:
        relative_path (str, optional): Path relative to the attachment root.
            Defaults to "" (entire attachment directory).

    Returns:
        list[dict]: Each dict contains ``path``, ``name``, ``suffix``, ``size``.

    Raises:
        FileNotFoundError: If the subdirectory does not exist.
        ValueError: If attachment_path is not configured.
    """
    return [_attachment_to_dict(a) for a in _service.list_attachments(relative_path)]


def get_attachment_info(relative_path: str) -> dict:
    """Return metadata for a single attachment file.

    Args:
        relative_path (str): Path relative to the attachment root.

    Returns:
        dict: Contains ``path``, ``name``, ``suffix``, ``size``.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If attachment_path is not configured.
    """
    return _attachment_to_dict(_service.get_attachment_info(relative_path))


def find_unused_attachments() -> list[dict]:
    """Return attachments not referenced by any note in the vault.

    Returns:
        list[dict]: Each dict contains ``path``, ``name``, ``suffix``, ``size``.

    Raises:
        ValueError: If attachment_path is not configured.
    """
    return [_attachment_to_dict(a) for a in _service.find_unused_attachments()]


def get_backlinks(relative_path: str) -> list[str]:
    """Return all notes in the vault that contain a wikilink to the given note.

    A note is considered a backlink source when it contains a wikilink whose
    target matches the given note by stem (e.g. `[[my-note]]`) or by
    extension-less path (e.g. `[[folder/my-note]]`).

    Args:
        relative_path (str): Vault-relative path to the target note,
            e.g. `"folder/my-note.md"`. Not nullable.

    Returns:
        list[str]: Vault-relative paths of notes that link to the target note.
            Returns an empty list if no backlinks are found.

    Raises:
        FileNotFoundError: If no file exists at the given vault-relative path.
    """
    return _service.get_backlinks(relative_path)
