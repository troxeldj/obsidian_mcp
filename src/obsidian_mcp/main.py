from mcp.server.fastmcp import FastMCP

from obsidian_mcp.prompts.obsidian_prompts import clean_up_attachments, summarize_note
from obsidian_mcp.tools.obsidian_tools import (
    append_to_note,
    create_note,
    delete_note,
    find_broken_links,
    find_orphans,
    find_unused_attachments,
    get_attachment_info,
    get_backlinks,
    get_links,
    get_note,
    get_note_graph,
    get_notes_by_tag,
    get_vault_stats,
    list_attachments,
    list_folders,
    list_notes,
    list_tags,
    move_note,
    search_by_tag,
    search_notes,
    update_frontmatter,
    update_note,
)

mcp = FastMCP("obsidian-mcp")

mcp.tool()(list_notes)
mcp.tool()(get_note)
mcp.tool()(search_notes)
mcp.tool()(create_note)
mcp.tool()(append_to_note)
mcp.tool()(update_note)
mcp.tool()(update_frontmatter)
mcp.tool()(list_tags)
mcp.tool()(get_notes_by_tag)
mcp.tool()(get_vault_stats)
mcp.tool()(list_folders)
mcp.tool()(find_broken_links)
mcp.tool()(find_orphans)
mcp.tool()(delete_note)
mcp.tool()(move_note)
mcp.tool()(search_by_tag)
mcp.tool()(get_note_graph)
mcp.tool()(get_links)
mcp.tool()(get_backlinks)
mcp.tool()(list_attachments)
mcp.tool()(get_attachment_info)
mcp.tool()(find_unused_attachments)

mcp.prompt()(summarize_note)
mcp.prompt()(clean_up_attachments)


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
