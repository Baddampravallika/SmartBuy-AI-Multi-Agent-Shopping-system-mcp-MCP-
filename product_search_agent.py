
def create_product_search_agent(search_service):

    def product_search_agent(state: dict) -> dict:

        query = state.get("query", "").strip()

        preferred_brand = (state.get("preferred_brand") or "").strip()

        if not query:

            return {
                "products": [],
                "search_source": "error",
                "search_errors": ["Search query is empty."],
                "agent_log": [
                    "Product Search Agent: Missing query."
                ],
            }

        # Include preferred brand/model in live search query.
        search_query = query

        if preferred_brand:

            search_query = (f"{preferred_brand} {query}")

        try:

            products, source = search_service.search(search_query)

            errors = list(getattr(search_service, "errors", []))

            return {
                "products": products,
                "search_source": source,
                "search_errors": errors,
                "agent_log": [(
                        "Product Search Agent: Retrieved "
                        f"{len(products)} listings using {source}. "
                        f"Search query: {search_query}"
                    )],}

        except Exception as exc:

            return {
                "products": [],
                "search_source": "error",
                "search_errors": [str(exc)],
                "agent_log": [
                    f"Product Search Agent failed: {exc}"
                ],
            }

    return product_search_agent
