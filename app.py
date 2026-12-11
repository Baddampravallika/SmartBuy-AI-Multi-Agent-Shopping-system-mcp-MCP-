
import streamlit as st
import pandas as pd

from services.mcp_client import search_products_mcp
from services.cache import cache_stats, clear_cache
from chatbot import GroqShoppingChatbot

from services.database import (
    init_db,
    save_search_results,
    get_search_history,
    get_products_by_search,
    get_product_count,
    get_search_count
)


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="SmartBuy AI",
    page_icon="🛍️",
    layout="wide"
)


# ==========================================
# INITIALIZE DATABASE AND SERVICES
# ==========================================

init_db()


@st.cache_resource
def get_chatbot_service():
    return GroqShoppingChatbot()


# ==========================================
# SESSION STATE
# ==========================================

if "products" not in st.session_state:
    st.session_state.products = []

if "search_id" not in st.session_state:
    st.session_state.search_id = None

if "search_query" not in st.session_state:
    st.session_state.search_query = ""

if "search_errors" not in st.session_state:
    st.session_state.search_errors = []

if "search_source" not in st.session_state:
    st.session_state.search_source = ""


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def format_price(price, currency="INR"):

    if price is None:
        return "Price unavailable"

    try:
        price = float(price)
    except (TypeError, ValueError):
        return "Price unavailable"

    symbols = {
        "INR": "₹",
        "USD": "$",
        "EUR": "€",
        "GBP": "£"
    }

    currency = currency or "INR"
    symbol = symbols.get(currency, currency + " ")

    return f"{symbol}{price:,.2f}"


def products_to_dataframe(products):

    rows = []

    for product in products:

        rows.append({
            "Product": product.get("title"),
            "Brand": product.get("brand"),
            "Store": product.get("store"),
            "Price": product.get("price"),
            "Currency": product.get("currency"),
            "Original Price": product.get("original_price"),
            "Discount (%)": product.get("discount_percent"),
            "Rating": product.get("rating"),
            "Reviews": product.get("review_count"),
            "Product URL": product.get("url")
        })

    return pd.DataFrame(rows)


def get_comparable_products(products):
    """
    Only compare products with the same currency.
    Different currencies must not be compared without conversion.
    """

    priced_products = []

    for product in products:

        price = product.get("price")

        if isinstance(price, (int, float)) and price > 0:
            priced_products.append(product)

    if not priced_products:
        return []

    currency_counts = {}

    for product in priced_products:

        currency = product.get("currency") or "INR"

        currency_counts[currency] = (
            currency_counts.get(currency, 0) + 1
        )

    common_currency = max(
        currency_counts,
        key=currency_counts.get
    )

    return [
        product for product in priced_products
        if (product.get("currency") or "INR") == common_currency
    ]


def normalize_mcp_result(result):
    """
    MCP client may return a list containing a dictionary,
    or a dictionary directly.
    """

    if isinstance(result, list):

        if not result:
            return {}

        result = result[0]

    if isinstance(result, dict):
        return result

    return {}


# ==========================================
# HEADER
# ==========================================

st.title("🛍️ SmartBuy AI")

st.caption(
    "Intelligent Multi-Agent Shopping and Price Comparison System"
)

st.divider()


# ==========================================
# DATABASE DASHBOARD
# ==========================================

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "Total Searches",
        get_search_count()
    )

with col2:
    st.metric(
        "Saved Products",
        get_product_count()
    )

with col3:
    st.metric(
        "Current Search Results",
        len(st.session_state.products)
    )

with col4:
    st.metric(
        "Cached Searches",
        cache_stats()["entries"]
    )


cache_col1, cache_col2 = st.columns([1, 5])

with cache_col1:

    if st.button(
        "Clear Search Cache",
        help="Delete cached API search responses; search history remains unchanged."
    ):

        clear_cache()

        st.success("Search cache cleared.")

        st.rerun()


st.divider()


# ==========================================
# PRODUCT SEARCH THROUGH MCP
# ==========================================

st.subheader("🔍 Search Products")

col1, col2 = st.columns([4, 1])

with col1:

    query = st.text_input(
        "Enter product name",
        placeholder="Example: Samsung smartphone"
    )

with col2:

    st.write("")

    search_button = st.button(
        "Search",
        type="primary",
        use_container_width=True
    )


if search_button:

    if not query.strip():

        st.warning("Please enter a product name.")

    else:

        with st.spinner("Searching products through MCP..."):

            try:

                # Call MCP client.
                # MCP client launches the MCP server and invokes
                # the search_products tool.

                mcp_response = search_products_mcp(query.strip())

                # Normalize MCP response.
                result = normalize_mcp_result(mcp_response)

                products = result.get("products", [])

                source = result.get("source", "mcp")

                errors = result.get("errors", [])

                if not isinstance(products, list):
                    products = []

                if not isinstance(errors, list):
                    errors = [str(errors)]

                # Save search results in SQLite.
                status = "success" if products else "empty"

                search_id = save_search_results(
                    query=query.strip(),
                    products=products,
                    source=source,
                    status=status
                )

                # Update Streamlit session state.
                st.session_state.products = products

                st.session_state.search_id = search_id

                st.session_state.search_query = query.strip()

                st.session_state.search_source = source

                st.session_state.search_errors = errors

                if products:

                    if source == "cache":
                        cache_label = " (loaded from cache)"
                    else:
                        cache_label = " (retrieved through MCP)"

                    st.success(
                        f"Found {len(products)} products{cache_label}. "
                        f"Search ID: {search_id}"
                    )

                else:

                    st.warning("No products found.")

                    if errors:

                        for error in errors:
                            st.error(error)

                    else:

                        st.info(
                            "The product search returned no results. "
                            "Please try another product name."
                        )

            except Exception as error:

                st.session_state.products = []

                st.session_state.search_errors = [str(error)]

                st.session_state.search_source = "error"

                st.error(f"MCP search failed: {error}")


# ==========================================
# CURRENT PRODUCTS
# ==========================================

products = st.session_state.products


# ==========================================
# DISPLAY SEARCH SOURCE AND ERRORS
# ==========================================

if products:

    st.caption(
        f"Search source: {st.session_state.search_source}"
    )

elif st.session_state.search_errors:

    st.warning(
        "Product search is currently unavailable. "
        "Check the error details above."
    )


# ==========================================
# BUDGET SELECTION
# ==========================================

budget_range = st.selectbox(
    "💰 Select Your Budget Range",
    [
        "No specific budget",
        "Under ₹5,000",
        "₹5,000 – ₹10,000",
        "₹10,000 – ₹20,000",
        "₹20,000 – ₹50,000",
        "₹50,000 – ₹1,00,000",
        "Above ₹1,00,000"
    ]
)


# ==========================================
# TABS
# ==========================================

tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([

    "🛍️ Products",

    "💰 Price Comparison",

    "🏷️ Competitors",

    "🎯 Discounts",

    "⭐ Recommendations",

    "📚 Search History",

    "🤖 AI Shopping Chat"

])


# ==========================================
# TAB 1: PRODUCTS
# ==========================================

with tab1:

    st.subheader("Product Results")

    if products:

        st.write(
            f"Results for: **{st.session_state.search_query}**"
        )

        for index, product in enumerate(products):

            with st.container(border=True):

                col1, col2 = st.columns([1, 3])

                with col1:

                    image_url = product.get("image")

                    if image_url:

                        try:

                            st.image(
                                image_url,
                                use_container_width=True
                            )

                        except Exception:

                            st.caption("Image unavailable")

                    else:

                        st.caption("No product image")

                with col2:

                    st.markdown(
                        f"**{product.get('title', 'Unknown Product')}**"
                    )

                    st.write(
                        f"Store: {product.get('store', 'Unknown')}"
                    )

                    st.write(
                        "Price: "
                        + format_price(
                            product.get("price"),
                            product.get("currency", "INR")
                        )
                    )

                    if product.get("original_price") is not None:

                        st.write(
                            "Original Price: "
                            + format_price(
                                product.get("original_price"),
                                product.get("currency", "INR")
                            )
                        )

                    st.write(
                        f"Discount: {product.get('discount_percent', 0)}%"
                    )

                    st.write(
                        f"Rating: {product.get('rating', 'N/A')}"
                    )

                    if product.get("url"):

                        st.link_button(
                            "View Product",
                            product["url"]
                        )

    else:

        st.info("Search for a product to see results.")


# ==========================================
# TAB 2: PRICE COMPARISON
# ==========================================

with tab2:

    st.subheader("💰 Price Comparison")

    if products:

        comparable = get_comparable_products(products)

        if comparable:

            sorted_products = sorted(
                comparable,
                key=lambda x: x["price"]
            )

            cheapest = sorted_products[0]

            col1, col2 = st.columns(2)

            with col1:

                st.metric(
                    "Lowest Price",
                    format_price(
                        cheapest["price"],
                        cheapest.get("currency", "INR")
                    )
                )

            with col2:

                st.metric(
                    "Lowest Price Store",
                    cheapest.get("store", "Unknown")
                )

            comparison_df = pd.DataFrame([

                {
                    "Product": p.get("title"),
                    "Store": p.get("store"),
                    "Price": p.get("price"),
                    "Currency": p.get("currency"),
                    "Rating": p.get("rating"),
                    "Product URL": p.get("url")
                }

                for p in sorted_products

            ])

            st.dataframe(
                comparison_df,
                use_container_width=True,
                hide_index=True
            )

            st.caption(
                "Only products with the same currency are compared. "
                "This does not establish that differently named listings "
                "are identical products."
            )

        else:

            st.info("No products with valid prices found.")

    else:

        st.info("Search for products first.")


# ==========================================
# TAB 3: COMPETITOR ANALYSIS
# ==========================================

with tab3:

    st.subheader("🏷️ Competitor Products")

    if products:

        competitor_df = pd.DataFrame([

            {
                "Product": p.get("title"),
                "Store": p.get("store"),
                "Price": p.get("price"),
                "Currency": p.get("currency"),
                "Rating": p.get("rating")
            }

            for p in products

        ])

        st.dataframe(
            competitor_df,
            use_container_width=True,
            hide_index=True
        )

        brands = sorted({

            str(p.get("brand"))

            for p in products

            if p.get("brand") and p.get("brand") != "Unknown"

        })

        st.write("**Brands found:**")

        if brands:

            st.write(", ".join(brands))

        else:

            st.info("Brand information is unavailable.")

        st.caption(
            "These are products returned by the API. "
            "They are not necessarily verified equivalent alternatives."
        )

    else:

        st.info("Search for products first.")


# ==========================================
# TAB 4: DISCOUNT ANALYSIS
# ==========================================

with tab4:

    st.subheader("🎯 Discount Analysis")

    if products:

        discounted_products = [

            p for p in products

            if (p.get("discount_percent") or 0) > 0

        ]

        if discounted_products:

            discounted_products.sort(
                key=lambda x: x.get("discount_percent", 0),
                reverse=True
            )

            discount_df = pd.DataFrame([

                {
                    "Product": p.get("title"),
                    "Store": p.get("store"),
                    "Price": p.get("price"),
                    "Currency": p.get("currency"),
                    "Original Price": p.get("original_price"),
                    "Discount (%)": p.get("discount_percent")
                }

                for p in discounted_products

            ])

            st.dataframe(
                discount_df,
                use_container_width=True,
                hide_index=True
            )

            best_discount = discounted_products[0]

            st.success(
                f"Highest calculated discount: "
                f"{best_discount.get('discount_percent')}% "
                f"on {best_discount.get('title')}"
            )

        else:

            st.info(
                "No verified original-price comparison "
                "was available for these products."
            )

    else:

        st.info("Search for products first.")


# ==========================================
# TAB 5: RECOMMENDATIONS
# ==========================================

with tab5:

    st.subheader("⭐ Product Recommendations")

    if products:

        comparable = get_comparable_products(products)

        if comparable:

            # Simple baseline ranking.
            # This is not an LLM or LangGraph recommendation agent.

            recommended = sorted(

                comparable,

                key=lambda p: (

                    -(float(p.get("rating") or 0)),

                    p.get("price")

                )

            )

            for product in recommended[:5]:

                with st.container(border=True):

                    st.markdown(
                        f"**{product.get('title')}**"
                    )

                    st.write(
                        f"Store: {product.get('store')}"
                    )

                    st.write(
                        "Price: "
                        + format_price(
                            product.get("price"),
                            product.get("currency", "INR")
                        )
                    )

                    st.write(
                        f"Rating: {product.get('rating', 'N/A')}"
                    )

                    if product.get("url"):

                        st.link_button(
                            "View Product",
                            product["url"]
                        )

        else:

            st.info("No products with comparable prices found.")

    else:

        st.info("Search for products first.")


# ==========================================
# TAB 6: SEARCH HISTORY
# ==========================================

with tab6:

    st.subheader("📚 Previous Searches")

    history = get_search_history(limit=50)

    if history:

        history_options = {

            (
                f"#{row['search_id']} | "
                f"{row['query']} | "
                f"{row['created_at']} | "
                f"{row['result_count']} products"
            ): row["search_id"]

            for row in history

        }

        selected_search = st.selectbox(
            "Select a previous search",
            options=list(history_options.keys())
        )

        if selected_search:

            selected_id = history_options[selected_search]

            saved_products = get_products_by_search(
                selected_id
            )

            st.write(
                f"**Saved products:** {len(saved_products)}"
            )

            if saved_products:

                history_df = pd.DataFrame(saved_products)

                st.dataframe(
                    history_df,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.info("No products were saved for this search.")

    else:

        st.info("No search history available yet.")


# ==========================================
# TAB 7: AI SHOPPING CHATBOT
# ==========================================

with tab7:

    st.subheader("🤖 SmartBuy AI Chatbot")

    st.caption(
        "Ask anything about products, prices, "
        "features and recommendations."
    )

    if "chat_messages" not in st.session_state:

        st.session_state.chat_messages = []

    if st.button("Clear Chat"):

        st.session_state.chat_messages = []

        st.rerun()

    for message in st.session_state.chat_messages:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

    user_prompt = st.chat_input(
        "Ask SmartBuy AI anything..."
    )

    if user_prompt:

        st.session_state.chat_messages.append({
            "role": "user",
            "content": user_prompt
        })

        with st.chat_message("user"):

            st.markdown(user_prompt)

        with st.chat_message("assistant"):

            with st.spinner("Thinking..."):

                try:

                    chatbot_service = get_chatbot_service()

                    answer = chatbot_service.get_response(

                        user_message=user_prompt,

                        chat_history=st.session_state.chat_messages[:-1],

                        products=products,

                        budget=budget_range,

                        preference="General recommendations"

                    )

                    st.markdown(answer)

                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": answer
                    })

                except Exception as error:

                    st.error(f"Chatbot error: {error}")


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "SmartBuy AI | Multi-Agent Shopping Intelligence "
    "| Powered by MCP, RapidAPI, SQLite, Groq and Streamlit"
)
