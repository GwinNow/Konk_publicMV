from typing import Set, Tuple
from backend.services.storage_service import get_conn


def get_catalog_state(supermarket_code: str) -> Tuple[Set[str], Set[str]]:
    """
    Returns:
      active_skus: set of sku_fingerprint currently active
      inactive_skus: set of sku_fingerprint currently inactive

    Determined from latest state in prices_clean.
    Read-only. No writes. No side effects.
    """

    active_skus: Set[str] = set()
    inactive_skus: Set[str] = set()

    sql = """
        SELECT
            sku_fingerprint,
            price
        FROM bringit.prices_clean
        WHERE supermarket_code = %s
    """

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (supermarket_code,))
            rows = cur.fetchall()

            for sku_fingerprint, price in rows:
                if price is None:
                    continue

                if price > 0:
                    active_skus.add(sku_fingerprint)
                else:
                    inactive_skus.add(sku_fingerprint)

    finally:
        conn.close()

    return active_skus, inactive_skus

def resolve_package_limit(supermarket_code: str) -> int:
    """
    Returns tier_max_rows for a supermarket.
    Single source of truth: bringit.supermarkets.tier_max_rows
    """

    from backend.services.storage_service import get_conn

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT tier_max_rows
                FROM bringit.supermarkets
                WHERE supermarket_code = %s
                """,
                (supermarket_code,)
            )
            row = cur.fetchone()

    if not row:
        raise ValueError(f"Unknown supermarket_code: {supermarket_code}")

    return int(row[0])
