import re
def normalize_text(value):
    """Normalize text for brand and product matching."""
    return re.sub(r"[^a-z0-9]","",
        str(value or "").lower())


def get_product_brand(product):
    """Get brand from product data or infer it from its title."""
    brand = product.get("brand")

    if brand:
        return str(brand)

    return ""


def matches_preference(product, preferred_brand):
    """Match the user's preferred brand or model.
    Also checks the product title because some APIs
    do not provide a separate brand field."""
    if not preferred_brand:
        return True

    preference = normalize_text(preferred_brand)

    brand = normalize_text(product.get("brand", ""))
    title = normalize_text(product.get("title", ""))

    return (preference in brand or preference in title)


def get_rating(product):
    try:
        return float(product.get("rating") or 0)
    except (ValueError, TypeError):
        return 0


def get_price(product):
    try:
        price = float(product.get("price"))
        return price if price > 0 else None
    except (ValueError, TypeError):
        return None


def get_discount(product, discounts):
    """Find discount information for a product."""
    product_title = normalize_text(product.get("title"))

    for discount in discounts:

        discount_title = normalize_text(discount.get("title"))

        if product_title and product_title == discount_title:

            value = ( discount.get("discount_percentage")
                or discount.get("discount_percent")
                or 0)

            try:
                return float(value)
            except (ValueError, TypeError):
                return 0

    return 0


def get_specification_score(product):
    """Score the amount of specification information available."""
    score = 0

    features = product.get("features", [])
    specifications = product.get("specifications", {})

    if isinstance(features, list):
        score += len(features)

    if isinstance(specifications, dict):
        score += len(specifications)

    for key in ("variant", "model", "model_number"):
        if product.get(key):
            score += 1

    return score


def create_recommendation_agent():

    def recommendation_agent(state: dict) -> dict:

        products = state.get("products", []) or []

        discounts = state.get("discounts", []) or []

        budget = state.get("budget")

        priority = state.get("priority","Lowest final price")

        preferred_brand = state.get("preferred_brand")

        recommendations = []
        agent_log = []

    
        # 1. CHECK PRODUCTS

        if not products:

            return {
                "recommendations": [],
                "recommendation_message": "No products available for recommendation.",
                "agent_log": [
                    "Recommendation Agent: No products available."
                ]}

        agent_log.append(f"Recommendation Agent: Received {len(products)} products.")


        # 2. FILTER BY BRAND OR MODEL
        candidates = products

        if preferred_brand:

            brand_matches = [product
                for product in candidates
                if matches_preference(product, preferred_brand)]

            if not brand_matches:

                return {
                    "recommendations": [],
                    "recommendation_message": (
                        f"No products matched your preferred brand/model: "
                        f"{preferred_brand}. Other products are not being "
                        f"recommended as exact matches."
                    ),
                    "agent_log": agent_log + [
                        f"Recommendation Agent: No products matched '{preferred_brand}'."
                    ]}

            candidates = brand_matches

            agent_log.append(
                f"Recommendation Agent: Found {len(candidates)} "
                f"products matching '{preferred_brand}'.")

    
        # 3. FILTER BY BUDGET
        if budget is not None:
            try:
                budget = float(budget)
            except (ValueError, TypeError):
                budget = None

        if budget is not None and budget > 0:

            budget_candidates = []

            for product in candidates:

                price = get_price(product)

                currency = (product.get("currency") or "UNKNOWN").upper()

                # User budget is entered in INR.
                # Never compare INR budget against another currency.
                if currency != "INR":
                    continue

                if price is not None and price <= budget:
                    budget_candidates.append(product)

            candidates = budget_candidates

            agent_log.append(f"Recommendation Agent: {len(candidates)} "
                f"products are within the INR budget of ₹{budget:,.2f}.")

            if not candidates:

                return {
                    "recommendations": [],
                    "recommendation_message": (
                        "No matching products were found within your "
                        f"budget of ₹{budget:,.2f}. "
                        "Try increasing your budget or changing your search."
                    ),
                    "agent_log": agent_log + [
                        "Recommendation Agent: No eligible products within budget."
                    ]}

    
        # 4. REMOVE PRODUCTS WITHOUT VALID PRICES
        priced_candidates = [
            product
            for product in candidates
            if get_price(product) is not None]

        if not priced_candidates:

            return {
                "recommendations": [],
                "recommendation_message": (
                    "Matching products were found, but none had a "
                    "valid listed price."
                ),
                "agent_log": agent_log + [
                    "Recommendation Agent: No valid product prices."
                ]}

        # 5. APPLY PRIORITY
        priority_normalized = normalize_text(priority)

        if priority_normalized in (
            "lowestfinalprice",
            "lowestprice",
            "balanced"):

            # Group by currency to avoid comparing
            # INR, USD, EUR, etc. against each other.
            priced_candidates.sort(
                key=lambda p: (
                    p.get("currency", "UNKNOWN"),
                    get_price(p)
                ))

            reason = "Lowest listed price among eligible products."

        elif priority_normalized == "bestvalue":

            priced_candidates.sort(
                key=lambda p: (
                    -get_rating(p),
                    -get_discount(p, discounts),
                    get_price(p)
                ))

            reason = ("Selected using available rating, discount "
                "and listed-price information.")

        elif priority_normalized == "bestspecifications":

            priced_candidates.sort(
                key=lambda p: (
                    -get_specification_score(p),
                    -get_rating(p),
                    get_price(p)
                ))

            reason = ("Selected using available specification information, "
                "rating and listed price.")

        else:

            priced_candidates.sort(key=lambda p: get_price(p))

            reason = "Lowest listed price among eligible products."

    
        # 6. BUILD RECOMMENDATIONS
        for product in priced_candidates[:5]:

            recommendations.append({

                "title": product.get("title","Unknown product"),

                "brand": (product.get("brand") or "Not provided"),

                "price": get_price(product),

                "currency": (product.get("currency") or "UNKNOWN"),

                "store": (product.get("store") or product.get("source") or "Unknown store"),

                "source": product.get("source", "Unknown"),

                "url": product.get("url", ""),

                "rating": product.get("rating"),

                "variant": product.get("variant","Not specified"),

                "discount_percentage": get_discount(product, discounts),
                
                "reason": reason})

        # 7. FINAL OUTPUT
        agent_log.append(f"Recommendation Agent: Generated "
            f"{len(recommendations)} recommendations.")

        agent_log.append(f"Recommendation Agent: Applied priority '{priority}'.")

        return {"recommendations": recommendations,
            "recommendation_message": ("Recommendations generated using the requested "
                "brand/model, budget and priority."),"agent_log": agent_log}

    return recommendation_agent
