
"""
SmartBuy AI - MCP Server

MCP SDK: 1.x

Available tools:
1. search_products
2. compare_product_prices
3. inspect_listing_discounts
"""

import sys
import logging

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from services.product_search import ProductSearchService

from agents.price_comparison_agent import (
    create_price_comparison_agent
)

from agents.discount_agent import (
    create_discount_agent
)


# Configure logging to stderr.
# MCP communication uses stdout.

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format="%(levelname)s: %(message)s"
)

logger = logging.getLogger("SmartBuyMCP")

load_dotenv()

# Create MCP server
mcp = FastMCP("SmartBuy Shopping Tools")


# Initialize services and agents
search_service = ProductSearchService()

price_agent = create_price_comparison_agent()

discount_agent = create_discount_agent()


# -----------------------------------------
# TOOL 1: PRODUCT SEARCH
# -----------------------------------------

@mcp.tool()
def search_products(query: str) -> dict:
    """Search products using the SmartBuy RapidAPI service."""

    logger.info("Searching products: %s", query)

    products, source = search_service.search(query)

    return {
        "query": query,
        "source": source,
        "products": products,
        "errors": search_service.errors.copy()
    }


# -----------------------------------------
# TOOL 2: PRICE COMPARISON
# -----------------------------------------

@mcp.tool()
def compare_product_prices(query: str) -> dict:
    """Search products and compare prices across listings."""

    logger.info("Comparing product prices: %s", query)

    products, source = search_service.search(query)

    comparison_result = price_agent({
        "products": products
    })

    return {
        "query": query,
        "source": source,
        "comparison": comparison_result.get(
            "comparison", {}
        ),
        "agent_log": comparison_result.get(
            "agent_log", []
        ),
        "products": products,
        "errors": search_service.errors.copy()
    }


# -----------------------------------------
# TOOL 3: DISCOUNT INSPECTION
# -----------------------------------------

@mcp.tool()
def inspect_listing_discounts(query: str) -> dict:
    """Analyze product listings and calculate discounts."""

    logger.info("Inspecting product discounts: %s", query)

    products, source = search_service.search(query)

    discount_result = discount_agent({
        "products": products
    })

    return {
        "query": query,
        "source": source,
        "deals": discount_result.get(
            "discounts", []
        ),
        "agent_log": discount_result.get(
            "agent_log", []
        ),
        "errors": search_service.errors.copy()
    }


# -----------------------------------------
# START MCP SERVER
# -----------------------------------------

if __name__ == "__main__":

    logger.info("Starting SmartBuy MCP Server...")

    logger.info(
        "Registered tools: search_products, "
        "compare_product_prices, inspect_listing_discounts"
    )

    mcp.run()
