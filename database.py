
import sqlite3
from pathlib import Path


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

DB_PATH = (
    Path(__file__).resolve().parent.parent
    / "smartbuy.db"
)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    conn = sqlite3.connect(
        DB_PATH,
        timeout=30
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    return conn


# ==========================================
# INITIALIZE DATABASE
# ==========================================

def init_db():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS search_history (

                search_id INTEGER PRIMARY KEY AUTOINCREMENT,

                query TEXT NOT NULL,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                result_count INTEGER DEFAULT 0,

                source TEXT,

                status TEXT

            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                search_id INTEGER NOT NULL,

                product_id TEXT,

                title TEXT NOT NULL,

                brand TEXT,

                price REAL,

                currency TEXT,

                original_price REAL,

                discount_percent REAL,

                rating REAL,

                review_count INTEGER DEFAULT 0,

                store TEXT,

                url TEXT,

                image TEXT,

                FOREIGN KEY (search_id)

                REFERENCES search_history(search_id)

                ON DELETE CASCADE

            )
        """)

        # Database indexes
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_products_search_id
            ON products(search_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_products_title
            ON products(title)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_search_created
            ON search_history(created_at)
        """)


# ==========================================
# SAVE SEARCH RESULTS
# ==========================================

def save_search_results(
    query,
    products,
    source="rapidapi",
    status="success"
):

    conn = get_connection()

    try:

        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO search_history (
                query,
                result_count,
                source,
                status
            )
            VALUES (?, ?, ?, ?)
        """, (
            query,
            len(products),
            source,
            status
        ))

        search_id = cursor.lastrowid

        seen_products = set()

        for product in products:

            product_id = str(
                product.get("product_id") or ""
            ).strip()

            title = (
                product.get("title")
                or "Unknown Product"
            )

            store = (
                product.get("store")
                or "Unknown"
            )

            if product_id:

                unique_key = product_id.lower()

            else:

                unique_key = (
                    title.strip().lower(),
                    store.strip().lower()
                )

            if unique_key in seen_products:
                continue

            seen_products.add(unique_key)

            cursor.execute("""
                INSERT INTO products (

                    search_id,
                    product_id,
                    title,
                    brand,
                    price,
                    currency,
                    original_price,
                    discount_percent,
                    rating,
                    review_count,
                    store,
                    url,
                    image

                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (

                search_id,

                product_id,

                title,

                product.get("brand"),

                product.get("price"),

                product.get("currency"),

                product.get("original_price"),

                product.get("discount_percent"),

                product.get("rating"),

                product.get("review_count", 0),

                store,

                product.get("url"),

                product.get("image")

            ))

        # Update actual saved product count
        cursor.execute("""
            UPDATE search_history
            SET result_count = ?
            WHERE search_id = ?
        """, (
            len(seen_products),
            search_id
        ))

        conn.commit()

        return search_id

    except Exception:

        conn.rollback()

        raise

    finally:

        conn.close()


# ==========================================
# GET SEARCH HISTORY
# ==========================================

def get_search_history(limit=50):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM search_history
            ORDER BY search_id DESC
            LIMIT ?
        """, (limit,)).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# ==========================================
# GET PRODUCTS BY SEARCH ID
# ==========================================

def get_products_by_search(search_id):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM products
            WHERE search_id = ?

            ORDER BY
                CASE
                    WHEN price IS NULL THEN 1
                    ELSE 0
                END,
                price ASC

        """, (search_id,)).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# ==========================================
# GET ALL SAVED PRODUCTS
# ==========================================

def get_all_products():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM products
            ORDER BY id DESC
        """).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# ==========================================
# GET SEARCH DETAILS
# ==========================================

def get_search_by_id(search_id):

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT *
            FROM search_history
            WHERE search_id = ?
        """, (search_id,)).fetchone()

        return dict(row) if row else None

    finally:

        conn.close()


# ==========================================
# GET PRODUCT COUNT
# ==========================================

def get_product_count():

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT COUNT(*) AS total
            FROM products
        """).fetchone()

        return row["total"]

    finally:

        conn.close()


# ==========================================
# GET SEARCH COUNT
# ==========================================

def get_search_count():

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT COUNT(*) AS total
            FROM search_history
        """).fetchone()

        return row["total"]

    finally:

        conn.close()


# ==========================================
# GET CHEAPEST PRODUCTS
# ==========================================

def get_cheapest_products(
    search_id,
    limit=10
):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM products
            WHERE search_id = ?
            AND price IS NOT NULL

            ORDER BY price ASC

            LIMIT ?
        """, (
            search_id,
            limit
        )).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# ==========================================
# DELETE SEARCH HISTORY
# ==========================================

def delete_search(search_id):

    conn = get_connection()

    try:

        cursor = conn.execute("""
            DELETE FROM search_history
            WHERE search_id = ?
        """, (search_id,))

        conn.commit()

        return cursor.rowcount > 0

    finally:

        conn.close()


# ==========================================
# GET PRODUCTS BY BRAND
# ==========================================

def get_products_by_brand(brand):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM products
            WHERE LOWER(brand) = LOWER(?)
            ORDER BY price ASC
        """, (brand,)).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# ==========================================
# GET PRODUCTS BY STORE
# ==========================================

def get_products_by_store(store):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM products
            WHERE LOWER(store) = LOWER(?)
            ORDER BY price ASC
        """, (store,)).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()
