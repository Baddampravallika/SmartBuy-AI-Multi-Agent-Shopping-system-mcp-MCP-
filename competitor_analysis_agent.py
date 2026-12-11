
def create_competitor_analysis_agent():

    def competitor_analysis_agent(state: dict) -> dict:

        products = state.get("products", [])

        if not products:
            return {
                "competitors": [],
                "competitor_summary": {
                    "total_products": 0,
                    "total_brands": 0,
                    "brands": []
                },
                "agent_log": [
                    "Competitor Analysis Agent: No products available."
                ]
            }

        competitors = []

        for product in products:
            competitors.append({
                "title": product.get("title", "Unknown"),
                "brand": product.get("brand", "Unknown"),
                "price": product.get("price"),
                "currency": product.get("currency", "UNKNOWN"),
                "rating": product.get("rating"),
                # "features": product.get("features", []),
                # "specifications": product.get("specifications", {}),
                "platform": product.get("source", "Unknown"),
                "url": product.get("url", "")
            })

        brands = sorted(set(
            p["brand"]
            for p in competitors
            if p["brand"] != "Unknown"
        ))

        competitor_summary = {
            "total_products": len(competitors),
            "total_brands": len(brands),
            "brands": brands
        }

        return {
            "competitors": competitors,
            "competitor_summary": competitor_summary,
            "agent_log": [
                f"Competitor Analysis Agent: Analyzed {len(competitors)} products across {len(brands)} brands."
            ]
        }

    return competitor_analysis_agent
