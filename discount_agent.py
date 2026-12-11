
def create_discount_agent():

    def discount_agent(state: dict) -> dict:

        products = state.get("products", [])

        discounts = []

        for product in products:

            price = product.get("price")
            original_price = product.get("original_price")

            discount_percentage = 0
            discount_amount = 0

            # Calculate discount only when both prices are valid.
            if (
                isinstance(price, (int, float))
                and isinstance(original_price, (int, float))
                and original_price > price > 0
            ):
                discount_amount = round(original_price - price, 2)

                discount_percentage = round(
                    (discount_amount / original_price) * 100, 2
                )

            discounts.append({
                "title": product.get("title", "Unknown"),
                "brand": product.get("brand", "Unknown"),
                "platform": product.get("source", "Unknown"),
                "price": price,
                "original_price": original_price,
                "currency": product.get("currency", "UNKNOWN"),
                "discount_amount": discount_amount,
                "discount_percentage": discount_percentage,
                "has_discount": discount_percentage > 0,
                "url": product.get("url", "")
            })

        discounts.sort(
            key=lambda item: item["discount_percentage"],
            reverse=True
        )

        return {
            "discounts": discounts,
            "agent_log": [
                f"Discount Agent: Analyzed {len(products)} products and found "
                f"{sum(1 for d in discounts if d['has_discount'])} discounted listings."
            ]
        }

    return discount_agent
