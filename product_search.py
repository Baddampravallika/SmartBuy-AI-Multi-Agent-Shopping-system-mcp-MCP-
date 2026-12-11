import sys

# Use UTF-8 for console output, including the Indian Rupee symbol.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
import os
import re
import json
import requests

from dotenv import load_dotenv

from services.cache import (
    make_cache_key,
    get_cached_search,
    save_cached_search,
    init_cache
)

load_dotenv()


class ProductSearchService:

    def __init__(self):

        self.api_key = os.getenv("RAPIDAPI_KEY")

        self.api_host = os.getenv(
            "RAPIDAPI_HOST",
            "real-time-product-search.p.rapidapi.com"
        )

        self.url = f"https://{self.api_host}/search"

        self.details_url = (
            f"https://{self.api_host}/product-details"
        )

        self.details_limit = int(
            os.getenv("SMARTBUY_DETAILS_LIMIT", "5")
        )

        self.cache_ttl = max(
            0,
            int(os.getenv("SMARTBUY_CACHE_TTL", "900"))
        )

        # If selling price is less than 10% of MRP,
        # flag it for manual verification.
        self.suspicious_price_ratio = float(
            os.getenv("SMARTBUY_SUSPICIOUS_PRICE_RATIO", "0.10")
        )

        self.errors = []

        init_cache()

        self.headers = {
            "X-RapidAPI-Key": self.api_key or "",
            "X-RapidAPI-Host": self.api_host
        }

        print("SMARTBUY SERVICE:", __file__)

    # =========================================
    # PRICE PARSING
    # =========================================

    @staticmethod
    def parse_price(value):

        if value is None or isinstance(value, bool):
            return None

        if isinstance(value, (int, float)):

            price = float(value)

            return price if price > 0 else None

        value = str(value).strip()

        if not value:
            return None

        if "/mo" in value.lower():
            return None

        # Extract numeric price
        cleaned = re.sub(r"[^\d,.]", "", value)

        if not cleaned:
            return None

        cleaned = cleaned.replace(",", "")

        try:

            price = float(cleaned)

            return price if price > 0 else None

        except ValueError:

            return None

    # =========================================
    # CURRENCY DETECTION
    # =========================================

    @staticmethod
    def detect_currency(value):

        value = str(value or "").upper()

        if "₹" in value or "INR" in value:
            return "INR"

        if "$" in value or "USD" in value:
            return "USD"

        if "£" in value or "GBP" in value:
            return "GBP"

        if "€" in value or "EUR" in value:
            return "EUR"

        return "Unknown"

    # =========================================
    # EXTRACT PRODUCTS
    # =========================================

    @staticmethod
    def extract_products(data):

        if not isinstance(data, dict):
            return []

        product_data = data.get("data", data)

        if isinstance(product_data, dict):

            products = product_data.get("products", [])

            if isinstance(products, list):
                return products

        return []

    # =========================================
    # NORMALIZE KEYS
    # =========================================

    @staticmethod
    def normalize_key(key):

        return re.sub(
            r"[^a-z0-9]",
            "_",
            str(key).lower()
        ).strip("_")

    # =========================================
    # RECURSIVE FIELD SEARCH
    # =========================================

    @staticmethod
    def find_field(data, possible_names):

        possible_names = {
            ProductSearchService.normalize_key(name)
            for name in possible_names
        }

        if isinstance(data, dict):

            for key, value in data.items():

                normalized = (
                    ProductSearchService.normalize_key(key)
                )

                if normalized in possible_names:
                    return value

            for value in data.values():

                result = ProductSearchService.find_field(
                    value,
                    possible_names
                )

                if result is not None:
                    return result

        elif isinstance(data, list):

            for value in data:

                result = ProductSearchService.find_field(
                    value,
                    possible_names
                )

                if result is not None:
                    return result

        return None

    # =========================================
    # NORMALIZE FEATURES
    # =========================================

    @staticmethod
    def normalize_features(value):

        if value is None:
            return []

        if isinstance(value, str):
            return [value] if value.strip() else []

        if isinstance(value, dict):

            return [
                f"{key}: {val}"
                for key, val in value.items()
                if isinstance(val, (str, int, float))
            ]

        if isinstance(value, list):

            result = []

            for item in value:

                if isinstance(item, str):
                    result.append(item)

                elif isinstance(item, dict):

                    name = (
                        item.get("name")
                        or item.get("title")
                        or item.get("feature")
                        or item.get("key")
                    )

                    description = (
                        item.get("value")
                        or item.get("description")
                        or item.get("text")
                    )

                    if name and description:
                        result.append(f"{name}: {description}")

                    elif name:
                        result.append(str(name))

                    elif description:
                        result.append(str(description))

            return result

        return []

    # =========================================
    # NORMALIZE SPECIFICATIONS
    # =========================================

    @staticmethod
    def normalize_specifications(value):

        if not value:
            return {}

        if isinstance(value, dict):

            return {
                str(key): val
                for key, val in value.items()
                if isinstance(val, (str, int, float, bool, dict))
            }

        if isinstance(value, list):

            result = {}

            for item in value:

                if not isinstance(item, dict):
                    continue

                key = (
                    item.get("name")
                    or item.get("key")
                    or item.get("label")
                    or item.get("title")
                )

                val = (
                    item.get("value")
                    or item.get("description")
                    or item.get("text")
                )

                if key and val is not None:
                    result[str(key)] = val

            return result

        return {}

    # =========================================
    # UNWRAP DETAILS
    # =========================================

    @staticmethod
    def unwrap_details(data):

        if not isinstance(data, dict):
            return {}

        result = data.get("data", data)

        if isinstance(result, list):
            return result[0] if result else {}

        if isinstance(result, dict):
            return result

        return {}

    # =========================================
    # GET PRODUCT DETAILS
    # =========================================

    def get_product_details(self, product_id):

        if not product_id:
            return {}

        params = {
            "product_id": product_id,
            "country": "IN",
            "language": "en"
        }

        try:

            response = requests.get(
                self.details_url,
                headers=self.headers,
                params=params,
                timeout=30
            )

            print(
                "DETAILS API STATUS:",
                response.status_code
            )

            if response.status_code != 200:

                print(
                    "DETAILS API ERROR:",
                    response.text[:1000]
                )

                return {}

            result = response.json()

            if result.get("status") == "ERROR":

                print(
                    "DETAILS API ERROR:",
                    result.get("error", result.get("message"))
                )

                return {}

            details = self.unwrap_details(result)

            print("\nRAW PRODUCT DETAILS:")

            print(
                json.dumps(
                    details,
                    indent=2,
                    ensure_ascii=False,
                    default=str
                )[:5000]
            )

            return details

        except requests.exceptions.RequestException as exc:

            print("DETAILS REQUEST ERROR:", exc)
            return {}

        except ValueError as exc:

            print("DETAILS JSON ERROR:", exc)
            return {}

    # =========================================
    # EXTRACT DETAILS
    # =========================================

    def extract_details(self, details):

        if not details:

            return {
                "features": [],
                "specifications": {},
                "description": ""
            }

        features_data = self.find_field(
            details,
            {
                "features",
                "key_features",
                "product_features",
                "highlights",
                "about_product"
            }
        )

        specifications_data = self.find_field(
            details,
            {
                "specifications",
                "specs",
                "product_specs",
                "technical_details",
                "attributes",
                "product_information",
                "technical_specifications"
            }
        )

        description = self.find_field(
            details,
            {
                "product_description",
                "description",
                "long_description"
            }
        )

        features = self.normalize_features(features_data)

        specifications = self.normalize_specifications(
            specifications_data
        )

        if not features:

            features = self.normalize_features(
                self.find_field(details, {"about_product"})
            )

        if not specifications:

            specifications = self.normalize_specifications(
                self.find_field(details, {"product_information"})
            )

        if not isinstance(description, str):
            description = ""

        return {
            "features": features,
            "specifications": specifications,
            "description": description
        }

    # =========================================
    # PRICE VALIDATION
    # =========================================

    def validate_prices(self, price, original_price, title):

        status = "valid"

        if price is None:

            return None, None, 0, "missing_price"

        if original_price is not None:

            # Original price should be greater than selling price.
            if original_price <= price:

                print(
                    "INVALID MRP:",
                    title,
                    "Selling:",
                    price,
                    "Original:",
                    original_price
                )

                original_price = None

                status = "mrp_unavailable"

            else:

                ratio = price / original_price

                # Extremely large discounts need verification.
                # Do not show an unverified selling price.
                if ratio < self.suspicious_price_ratio:

                    print(
                        "SUSPICIOUS PRICE:",
                        title,
                        "Selling:",
                        price,
                        "Original:",
                        original_price
                    )

                    return (
                        None,
                        original_price,
                        0,
                        "price_needs_verification"
                    )

        discount = 0

        if (
            original_price is not None
            and original_price > price
        ):

            discount = round(
                (
                    (original_price - price)
                    / original_price
                ) * 100
            )

        return price, original_price, discount, status

    # =========================================
    # FORMAT PRODUCT
    # =========================================

    def format_product(self, item):

        title = (
            item.get("product_title")
            or item.get("name")
            or "Unknown Product"
        )

        # Keep original API fields for debugging.
        price_text = item.get("price")

        original_price_text = item.get("original_price")

        price = self.parse_price(price_text)

        original_price = self.parse_price(
            original_price_text
        )

        price, original_price, discount, price_status = (
            self.validate_prices(
                price,
                original_price,
                title
            )
        )

        # PRODUCT IMAGE

        photos = item.get("product_photos") or []

        image = None

        if isinstance(photos, list) and photos:

            first_image = photos[0]

            if isinstance(first_image, str):
                image = first_image

            elif isinstance(first_image, dict):

                image = (
                    first_image.get("url")
                    or first_image.get("src")
                )

        elif isinstance(photos, str):

            image = photos

        # STORE

        store = (
            item.get("store_name")
            or item.get("platform")
            or item.get("seller")
            or "Unknown Store"
        )

        return {

            "title": title,

            "brand": item.get("brand") or "Unknown",

            "price": price,

            "original_price": original_price,

            "currency": (
                self.detect_currency(price_text)
                if price_text is not None
                else self.detect_currency(item.get("currency"))
            ),

            "rating": item.get("product_rating"),

            "review_count": item.get(
                "product_num_reviews", 0
            ),

            "discount_percent": discount,

            "price_status": price_status,

            "raw_price": price_text,

            "raw_original_price": original_price_text,

            "features": [],

            "description": "",

            "specifications": {},

            "category": item.get("category"),

            "category_slug": item.get("subcategory"),

            "store": store,

            "seller": store,

            "url": (
                item.get("product_page_url")
                or item.get("deeplink")
                or item.get("product_link")
            ),

            "image": image,

            "variant": item.get("quantity"),

            "product_id": (
                item.get("product_id")
                or item.get("id")
            ),

            "platform": store,

            "source": "rapidapi",

            "availability": True,

            "condition": "New"
        }

    # =========================================
    # ENRICH PRODUCT
    # =========================================

    def enrich_product(self, product):

        product_id = product.get("product_id")

        if not product_id:
            return product

        print("\nENRICHING:", product.get("title"))

        details = self.get_product_details(product_id)

        if not details:
            return product

        extracted = self.extract_details(details)

        product["features"] = extracted["features"]

        product["specifications"] = (
            extracted["specifications"]
        )

        product["description"] = (
            extracted["description"]
        )

        if not product.get("image"):

            photos = self.find_field(
                details,
                {"product_photos", "images", "photos"}
            )

            if isinstance(photos, list) and photos:

                first = photos[0]

                if isinstance(first, str):
                    product["image"] = first

                elif isinstance(first, dict):

                    product["image"] = (
                        first.get("url")
                        or first.get("src")
                    )

        return product

    # =========================================
    # MAIN SEARCH WITH CACHING
    # =========================================

    def search(self, query):

        self.errors = []

        if not query or not query.strip():

            self.errors.append("Search query is empty.")

            return [], "error"

        normalized_query = query.strip()

        # VERSION 3: invalidates older cached search keys.

        cache_key = make_cache_key(
            normalized_query,
            {
                "api_host": self.api_host,
                "country": "IN",
                "language": "en",
                "details_limit": self.details_limit,
                "price_parser_version": 3,
                "validation_version": 3
            }
        )

        if self.cache_ttl > 0:

            cached_products = get_cached_search(cache_key)

            if cached_products is not None:

                print(
                    "SMARTBUY CACHE HIT:",
                    normalized_query
                )

                return cached_products, "cache"

        print(
            "SMARTBUY CACHE MISS:",
            normalized_query
        )

        products, source = self._search_live(
            normalized_query
        )

        if (
            source != "error"
            and products
            and self.cache_ttl > 0
        ):

            save_cached_search(
                cache_key,
                normalized_query,
                products,
                self.cache_ttl
            )

            print(
                "SMARTBUY CACHE SAVED:",
                normalized_query
            )

        return products, source

    # =========================================
    # LIVE RAPIDAPI SEARCH
    # =========================================

    def _search_live(self, query):

        self.errors = []

        if not self.api_key:

            self.errors.append(
                "RAPIDAPI_KEY is missing in .env"
            )

            return [], "error"

        params = {

            "q": query.strip(),

            "country": "IN",

            "language": "en",

            "page": 1,

            "limit": 30,

            "sort_by": "BEST_MATCH"
        }

        try:

            print("\n========== SMARTBUY SEARCH ==========")

            print("QUERY:", query)

            print("API HOST:", self.api_host)

            response = requests.get(
                self.url,
                headers=self.headers,
                params=params,
                timeout=30
            )

            print("API STATUS:", response.status_code)

            if response.status_code != 200:

                self.errors.append(
                    f"API Error {response.status_code}: "
                    f"{response.text[:1000]}"
                )

                return [], "error"

            result = response.json()

            if result.get("status") == "ERROR":

                self.errors.append(
                    str(result.get("error", result.get("message")))
                )

                return [], "error"

            raw_products = self.extract_products(result)

            print(
                "\n========== RAW API PRICE DEBUG =========="
            )

            for item in raw_products[:5]:

                if not isinstance(item, dict):
                    continue

                print("\nPRODUCT:", item.get("product_title"))

                print("PRICE:", repr(item.get("price")))

                print(
                    "ORIGINAL PRICE:",
                    repr(item.get("original_price"))
                )

                print("CURRENCY:", repr(item.get("currency")))

                print("STORE:", repr(item.get("store_name")))

                print(
                    "PRODUCT URL:",
                    repr(item.get("product_page_url"))
                )

            print(
                "\n=========================================="
            )

            print("RAW PRODUCTS:", len(raw_products))

            formatted_products = []

            seen_products = set()

            stores_found = set()

            for item in raw_products:

                if not isinstance(item, dict):
                    continue

                product = self.format_product(item)

                store = product.get("store", "Unknown Store")

                stores_found.add(store)

                identity = (
                    product.get("product_id"),
                    store,
                    product.get("price")
                )

                if identity in seen_products:
                    continue

                seen_products.add(identity)

                formatted_products.append(product)

            print(
                "STORES RETURNED BY API:",
                sorted(stores_found)
            )

            print(
                "FORMATTED PRODUCTS:",
                len(formatted_products)
            )

            if not formatted_products:

                self.errors.append(
                    "No products found in API response."
                )

                return [], "error"

            # ENRICH TOP PRODUCTS

            details_count = min(
                self.details_limit,
                len(formatted_products)
            )

            print(
                "\n========== FETCHING DETAILS =========="
            )

            for index in range(details_count):

                formatted_products[index] = (
                    self.enrich_product(
                        formatted_products[index]
                    )
                )

            # SUMMARY

            enriched_count = sum(
                1
                for product in formatted_products
                if (
                    product.get("features")
                    or product.get("specifications")
                    or product.get("description")
                )
            )

            print("\n========== SEARCH SUMMARY ==========")

            print("TOTAL PRODUCTS:", len(formatted_products))

            print("DETAILS REQUESTED:", details_count)

            print("PRODUCTS WITH DETAILS:", enriched_count)

            print(
                "PRODUCTS NEEDING PRICE VERIFICATION:",
                sum(
                    1 for product in formatted_products
                    if product.get("price_status")
                    == "price_needs_verification"
                )
            )

            print("====================================\n")

            return formatted_products, "rapidapi"

        except requests.exceptions.Timeout:

            self.errors.append(
                "RapidAPI request timed out."
            )

            return [], "error"

        except requests.exceptions.RequestException as exc:

            self.errors.append(
                f"Request failed: {str(exc)}"
            )

            return [], "error"

        except ValueError as exc:

            self.errors.append(
                f"Invalid API JSON response: {str(exc)}"
            )

            return [], "error"

        except Exception as exc:

            self.errors.append(
                f"Unexpected error: {str(exc)}"
            )

            print("UNEXPECTED ERROR:", exc)

            return [], "error"
