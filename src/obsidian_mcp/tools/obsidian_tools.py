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
