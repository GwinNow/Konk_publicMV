from typing import List, Dict, Any
from datetime import datetime

from backend.services.storage_service import get_conn
from backend.store.auth.jwt_middleware import verify_jwt
from backend.store.auth.permissions import check_permission


# ============================================================
# CONFIG
# ============================================================

MAX_EDIT_BATCH = 10

ALLOWED_FIELDS = {
    "price",
    "brand",
    "category",
    "size",
    "weight",
    "item_name", 
}


# ============================================================
# VALIDATION
# ============================================================

def _validate_batch(edits: List[Dict[str, Any]]):

    if not isinstance(edits, list):
        raise ValueError("Edits must be a list.")

    if len(edits) == 0:
        raise ValueError("No edits provided.")

    if len(edits) > MAX_EDIT_BATCH:
        raise ValueError("Maximum 10 SKUs per edit.")

    for e in edits:
        if "sku_fingerprint" not in e:
            raise ValueError("Missing sku_fingerprint.")

        invalid_fields = set(e.keys()) - (ALLOWED_FIELDS | {"sku_fingerprint"})
        if invalid_fields:
            raise ValueError(f"Invalid editable fields: {invalid_fields}")


# ============================================================
# BUSINESS LOGIC (PURE)
# ============================================================

def apply_catalog_edits(
    *,
    supermarket_code: str,
    edits: List[Dict[str, Any]],
) -> Dict[str, Any]:

    _validate_batch(edits)

    updated = 0

    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:

                for edit in edits:

                    sku = edit["sku_fingerprint"]

                    fields = []
                    values = []

                    for field in ALLOWED_FIELDS:
                        if field in edit:
                            fields.append(f"{field} = %s")
                            values.append(edit[field])

                    if not fields:
                        continue

                    fields.append("normalized_at = %s")
                    values.append(datetime.utcnow())

                    values.append(supermarket_code)
                    values.append(sku)

                    cur.execute(
                        f"""
                        UPDATE bringit.prices_clean
                        SET {", ".join(fields)}
                        WHERE supermarket_code = %s
                          AND sku_fingerprint = %s
                        """,
                        values,
                    )

                    if cur.rowcount > 0:
                        updated += 1

    return {
        "status": "success",
        "updated_count": updated,
    }


# ============================================================
# HTTP ENDPOINT (SECURED)
# ============================================================

async def update_prices(request):

    token = request.headers.get("Authorization")

    if not token:
        raise ValueError("Missing Authorization header.")

    if token.startswith("Bearer "):
        token = token.split(" ", 1)[1]

    auth = verify_jwt(token)

    check_permission(auth["role"], "EDIT_CATALOG")

    supermarket_code = auth["supermarket_code"]

    data = await request.json()

    edits = data.get("edits")

    if edits is None:
        raise ValueError("Missing 'edits' in request body.")

    return apply_catalog_edits(
        supermarket_code=supermarket_code,
        edits=edits,
    )

# ============================================================
# Delete Logic to catalog
# ============================================================

async def delete_product(request, sku_fingerprint: str):

    token = request.headers.get("Authorization")

    if not token:
        raise ValueError("Missing Authorization header.")

    if token.startswith("Bearer "):
        token = token.split(" ", 1)[1]

    auth = verify_jwt(token)

    check_permission(auth["role"], "EDIT_CATALOG")

    supermarket_code = auth["supermarket_code"]

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM bringit.prices_clean
                WHERE supermarket_code = %s
                  AND sku_fingerprint = %s
                """,
                (supermarket_code, sku_fingerprint),
            )

            if cur.rowcount == 0:
                raise ValueError("SKU not found or not allowed.")

    return {
        "status": "success",
        "deleted_sku": sku_fingerprint,
    }