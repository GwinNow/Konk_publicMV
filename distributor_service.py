# =====================================================
# Public Distributor & Inventory Analytics
# READ-ONLY — FREE-FORM, CROSS-FIELD, FUZZY-SAFE
# =====================================================

from typing import Optional, Dict, Any, List
from backend.services.storage_service import get_conn


# -----------------------------------------------------
# Tokenization
# -----------------------------------------------------

def _tokenize(text: Optional[str]) -> List[str]:
    """
    Free-form tokenization.
    - Case-insensitive
    - No prohibitions
    - Empty allowed
    """
    if not text:
        return []
    return [t.lower() for t in text.strip().split() if t.strip()]


# -----------------------------------------------------
# AND-across-tokens / OR-across-columns builder
# -----------------------------------------------------

def _build_and_conditions(
    tokens: List[str],
    columns: List[str],
    numeric_columns: List[str],
    params: Dict[str, Any],
) -> str:
    """
    Each token must match at least one column.
    Text columns: LOWER(col) LIKE %token%
    Numeric columns: CAST(col AS TEXT) LIKE %token%
    """

    if not tokens:
        return ""

    clauses = []

    for i, token in enumerate(tokens):
        key = f"t{i}"
        params[key] = f"%{token}%"

        text_ors = [
            f"LOWER({col}) LIKE %({key})s"
            for col in columns
        ]

        numeric_ors = [
            f"CAST({col} AS TEXT) LIKE %({key})s"
            for col in numeric_columns
        ]

        ors = text_ors + numeric_ors
        clauses.append(f"({' OR '.join(ors)})")

    return " AND " + " AND ".join(clauses)


# =====================================================
# DISTRIBUTOR SEARCH
# =====================================================

def search_distributors(
    *,
    supermarket_code: str,
    manufacturer_name: str,
    search: Optional[str] = None,
    distributor_code: Optional[str] = None,
    distributor_name: Optional[str] = None,
    country: Optional[str] = None,
    state_province: Optional[str] = None,
    city: Optional[str] = None,
) -> List[dict]:
    """
    Free-form distributor analytics.
    """

    tokens = _tokenize(search)

    sql = """
        SELECT
            distributor_code,
            distributor_name,
            country,
            state_province,
            city,
            address,
            email,
            phone,
            status
        FROM bringit.public_distributors
        WHERE supermarket_code = %(supermarket_code)s
          AND manufacturer_name = %(manufacturer_name)s
    """

    params: Dict[str, Any] = {
        "supermarket_code": supermarket_code,
        "manufacturer_name": manufacturer_name,
    }

    # Optional exact filters (backward compatible)
    exacts = {
        "distributor_code": distributor_code,
        "distributor_name": distributor_name,
        "country": country,
        "state_province": state_province,
        "city": city,
    }

    for col, val in exacts.items():
        if val is not None:
            sql += f" AND LOWER({col}) = LOWER(%({col})s)"
            params[col] = val

    sql += _build_and_conditions(
        tokens=tokens,
        columns=[
            "distributor_name",
            "country",
            "state_province",
            "city",
        ],
        numeric_columns=[],
        params=params,
    )

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [c.name for c in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


# =====================================================
# INVENTORY SEARCH
# =====================================================

def search_inventory(
    *,
    supermarket_code: str,
    manufacturer_name: str,
    search: Optional[str] = None,
    product_name: Optional[str] = None,
    manufacturer_price: Optional[float] = None,
    distributor_price: Optional[float] = None,
    retail_price: Optional[float] = None,
    currency: Optional[str] = None,
) -> List[dict]:
    """
    Free-form inventory analytics.

    Cross-field search across:
    - product_name
    - currency
    - status
    - manufacturer_price
    - distributor_price
    - retail_price
    """

    tokens = _tokenize(search)

    sql = """
        SELECT
            product_name,
            available_quantity,
            manufacturer_price,
            distributor_price,
            retail_price,
            currency,
            status,
            last_updated
        FROM bringit.public_inventory
        WHERE supermarket_code = %(supermarket_code)s
          AND manufacturer_name = %(manufacturer_name)s
    """

    params: Dict[str, Any] = {
        "supermarket_code": supermarket_code,
        "manufacturer_name": manufacturer_name,
    }

    # Optional exact filters (still supported)
    exacts = {
        "product_name": product_name,
        "currency": currency,
        "manufacturer_price": manufacturer_price,
        "distributor_price": distributor_price,
        "retail_price": retail_price,
    }

    for col, val in exacts.items():
        if val is not None:
            sql += f" AND LOWER({col}) = LOWER(%({col})s)"
            params[col] = val

    sql += _build_and_conditions(
        tokens=tokens,
        columns=[
            "product_name",
            "currency",
            "status",
        ],
        numeric_columns=[
            "manufacturer_price",
            "distributor_price",
            "retail_price",
        ],
        params=params,
    )

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [c.name for c in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
