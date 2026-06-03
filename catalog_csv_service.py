import os
import csv


# =====================================================
# CONFIG
# =====================================================
CATALOG_DIR = "catalogs"


# =====================================================
# MAIN ENTRY
# =====================================================
def generate_catalog_csv(supermarket_code: str) -> None:
    """
    Export full prices_clean → CSV (no filtering, no logic).
    Overwrites file every time.
    """

    rows = _fetch_prices_clean(supermarket_code)

    _ensure_catalog_dir()

    file_path = os.path.join(CATALOG_DIR, f"{supermarket_code}.csv")

    _write_csv(file_path, rows)


# =====================================================
# INTERNAL: FETCH
# =====================================================
def _fetch_prices_clean(supermarket_code: str):
    """
    Read ALL rows from prices_clean for a supermarket.
    No filtering.
    """

    # ✅ FIX: lazy import to avoid circular dependency
    from backend.services.storage_service import get_conn

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    sku_fingerprint,
                    item_name,
                    brand,
                    size,
                    weight,
                    category,
                    price,
                    currency,
                    image,
                    normalized_at
                FROM bringit.prices_clean
                WHERE supermarket_code = %s
                ORDER BY item_name ASC;
                """,
                (supermarket_code,),
            )

            rows = cur.fetchall()

    return rows


# =====================================================
# INTERNAL: WRITE CSV
# =====================================================
def _write_csv(file_path: str, rows) -> None:
    """
    Overwrite CSV file with full dataset.
    """

    with open(file_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        # Header
        writer.writerow([
            "sku_fingerprint",
            "item_name",
            "brand",
            "size",
            "weight",
            "category",
            "price",
            "currency",
            "image",
            "normalized_at",
        ])

        # Rows
        for r in rows:
            writer.writerow([
                r[0],  # sku_fingerprint
                r[1],  # item_name
                r[2],  # brand
                r[3],  # size
                r[4],  # weight
                r[5],  # category
                r[6],  # price
                r[7],  # currency
                r[8],  # image
                r[9],  # normalized_at
            ])


# =====================================================
# INTERNAL: DIR SETUP
# =====================================================
def _ensure_catalog_dir():
    if not os.path.exists(CATALOG_DIR):
        os.makedirs(CATALOG_DIR)