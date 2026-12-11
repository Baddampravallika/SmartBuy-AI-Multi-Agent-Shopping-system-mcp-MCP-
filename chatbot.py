
import os
import json

from dotenv import load_dotenv
from groq import Groq

load_dotenv()


class GroqShoppingChatbot:

    def __init__(self):

        self.api_key = os.getenv("GROQ_API_KEY")

        self.model = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-120b"
)

        if not self.api_key:
            raise ValueError(
                "GROQ_API_KEY is missing. Add it to your .env file."
            )

        self.client = Groq(api_key=self.api_key)

    def prepare_product_context(
        self,
        products,
        budget,
        preference
    ):

        product_data = []

        for product in products[:20]:

            product_data.append({

                "title": product.get("title"),
                "brand": product.get("brand"),
                "store": product.get("store"),
                "price": product.get("price"),
                "currency": product.get("currency"),
                "rating": product.get("rating"),
                "reviews": product.get("review_count"),
                "discount": product.get("discount_percent"),
                "description": product.get("description"),
                "specifications": product.get("specifications"),
                "features": product.get("features"),
                "url": product.get("url")

            })

        context = {
            "selected_budget": budget,
            "selected_preference": preference,
            "available_products": product_data
        }

        return json.dumps(
            context,
            ensure_ascii=False,
            default=str
        )

    def get_response(
        self,
        user_message,
        chat_history,
        products,
        budget,
        preference
    ):

        product_context = self.prepare_product_context(
            products,
            budget,
            preference
        )

        system_prompt = f"""
You are SmartBuy AI, an intelligent shopping assistant.

Your purpose is to help users make better shopping decisions.

You can help with:

1. Product recommendations.
2. Price comparisons.
3. Best quality products.
4. Best rated products.
5. Lowest priced products.
6. Product specifications.
7. Discounts and offers.
8. Competitor product comparisons.
9. Budget-based recommendations.

CURRENT SHOPPING INFORMATION:

{product_context}

IMPORTANT RULES:

- Use the supplied product information when answering
  questions about current search results.
- Do not invent product prices, ratings, discounts,
  specifications, review counts or store availability.
- Respect the user's selected budget.
- Recommend only products within the selected budget
  when the user asks for budget-based recommendations.
- If product information is missing, say it is unavailable.
- Explain why you recommend a product.
- Distinguish customer ratings from actual product quality.
- If no products are available, ask the user to search first.
- Do not claim to have checked live store prices.
- Give simple, useful and clear answers.
- If the user asks a general question, answer normally.
"""

        messages = [
            {
                "role": "system",
                "content": system_prompt
            }
        ]

        # Keep recent conversation context.
        for message in chat_history[-10:]:

            messages.append({
                "role": message["role"],
                "content": message["content"]
            })

        messages.append({
            "role": "user",
            "content": user_message
        })

        response = self.client.chat.completions.create(

            model=self.model,

            messages=messages,

            temperature=0.4,

            max_completion_tokens=1200

        )

        return response.choices[0].message.content
