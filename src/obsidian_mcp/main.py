from mcp.server.fastmcp import FastMCP

from obsidian_mcp.prompts.obsidian_prompts import summarize_note
from obsidian_mcp.tools.obsidian_tools import (
    append_to_note,
    create_note,
    get_backlinks,
    get_links,
    get_note,
    list_notes,
    search_notes,
    update_note,
)

mcp = FastMCP("obsidian-mcp")

mcp.tool()(list_notes)
mcp.tool()(get_note)
mcp.tool()(search_notes)
mcp.tool()(create_note)
mcp.tool()(append_to_note)
mcp.tool()(update_note)
mcp.tool()(get_links)
mcp.tool()(get_backlinks)

mcp.prompt()(summarize_note)


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
