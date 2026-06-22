from mcp.types import TextContent

from obsidian_mcp.tools.obsidian_tools import get_note


def summarize_note(path: str) -> list[TextContent]:
    """Build a structured summarization prompt for an Obsidian note.

    Fetches the note at the given path, assembles it into a formatted text
    block (title, body, and tags), and returns a list of `TextContent` messages
    instructing the LLM to produce a TL;DR, key-point bullets, and any action
    items or decisions present in the note.

    Args:
        path (str): Vault-relative path to the note to summarize,
            e.g. `"folder/my-note.md"`. Not nullable.

    Returns:
        list[TextContent]: A single-element list containing a `TextContent`
            message of type `"text"` with the full summarization prompt
            and embedded note content ready to be sent to an LLM.

    Raises:
        FileNotFoundError: If no note exists at the given vault-relative path.
    """
    note = get_note(path)

    note_block = f"# {note['title']}\n\n{note['body']}"
    if note["tags"]:
        note_block += f"\n\nTags: {', '.join(note['tags'])}"

    return [
        TextContent(
            type="text",
            text=(
                f"Please summarize the following Obsidian note.\n\n"
                f"Provide:\n"
                f"- A 1-2 sentence TL;DR\n"
                f"- Key points as a bullet list\n"
                f"- Any action items or decisions noted\n\n"
                f"---\n\n"
                f"{note_block}"
            ),
        )
    ]
