
import asyncio
import json

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call_mcp_tool(tool_name, arguments):

    # Configure the MCP server process
    server_params = StdioServerParameters(
        command="python",
        args=["mcp_server.py"]
    )

    # Connect to the MCP server
    async with stdio_client(server_params) as (read, write):

        # Create client session
        async with ClientSession(read, write) as session:

            # Initialize MCP connection
            await session.initialize()

            # Discover available tools
            tools = await session.list_tools()

            available_tools = [
                tool.name for tool in tools.tools
            ]

            if tool_name not in available_tools:
                raise ValueError(
                    f"MCP tool not found: {tool_name}"
                )

            # Invoke requested MCP tool
            result = await session.call_tool(
                tool_name,
                arguments=arguments
            )

            # Return structured result if available
            if result.structuredContent is not None:
                return result.structuredContent

            # Otherwise parse text response
            output = []

            for item in result.content:
                if hasattr(item, "text"):
                    try:
                        output.append(json.loads(item.text))
                    except json.JSONDecodeError:
                        output.append(item.text)

            return output


def run_mcp_tool(tool_name, arguments):

    return asyncio.run(
        call_mcp_tool(tool_name, arguments)
    )


def search_products_mcp(query):

    return run_mcp_tool(
        "search_products",
        {"query": query}
    )


def compare_prices_mcp(query):

    return run_mcp_tool(
        "compare_product_prices",
        {"query": query}
    )


def inspect_discounts_mcp(query):

    return run_mcp_tool(
        "inspect_listing_discounts",
        {"query": query}
    )
