
import re
from collections import defaultdict


def normalize_title(title):
    text = (title or "").lower()
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    text = re.sub(
        r"\b(amazon|flipkart|buy|online|best price|deal|offer)\b",
        " ",
        text
    )
    return " ".join(text.split())


def get_currency(product):
    return (product.get("currency") or "UNKNOWN").upper()


def get_match_key(product):
    product_id = product.get("product_id")

    if product_id:
        return f"ID:{product_id}"

    return f"TITLE:{normalize_title(product.get('title', ''))}"


def create_price_comparison_agent():

    def price_comparison_agent(state: dict) -> dict:
        products = state.get("products", [])

        priced = [
            p for p in products
            if isinstance(p.get("price"), (int, float))
            and p["price"] > 0
        ]

        currency_groups = defaultdict(list)

        for product in priced:
            currency_groups[get_currency(product)].append(product)

        currency_comparisons = {}

        for currency, listings in currency_groups.items():
            currency_comparisons[currency] = {
                "lowest_price": min(p["price"] for p in listings),
                "highest_price": max(p["price"] for p in listings),
                "average_price": round(
                    sum(p["price"] for p in listings) / len(listings), 2
                ),
                "listing_count": len(listings)
            }

        groups = defaultdict(list)

        for product in products:
            key = get_match_key(product)
            groups[key].append(product)

        matched_groups = []

        for key, listings in groups.items():
            has_product_id = key.startswith("ID:")
            has_multiple = len(listings) > 1

            matched_groups.append({
                "match_key": key,
                "listings": listings,
                "match_confidence": (
                    "high" if has_multiple and has_product_id
                    else "possible" if has_multiple
                    else "unmatched"
                )
            })

        lowest_by_currency = {}

        for currency, listings in currency_groups.items():
            lowest_by_currency[currency] = min(
                listings,
                key=lambda p: p["price"]
            )

        lowest_price = None

        if len(currency_groups) == 1:
            only_currency = next(iter(currency_groups))
            lowest_price = currency_comparisons[only_currency]["lowest_price"]

        comparison = {
            "lowest_price": lowest_price,
            "lowest_by_currency": lowest_by_currency,
            "currency_comparisons": currency_comparisons,
            "priced_listing_count": len(priced),
            "groups": matched_groups
        }

        return {
            "comparison": comparison,
            "agent_log": [
                f"Price Comparison Agent: Compared {len(priced)} priced listings across {len(currency_groups)} currencies."
            ]
        }

    return price_comparison_agent
