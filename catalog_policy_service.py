from typing import List, Tuple, Dict
from backend.models import NormalizedPriceRow


def apply_catalog_policies(
    *,
    supermarket_code: str,
    incoming_rows: List[NormalizedPriceRow],
    active_sku_before: int,
    tier_max_rows: int,
    existing_active_skus: set,
    existing_inactive_skus: set,
) -> Tuple[List[NormalizedPriceRow], Dict]:
    """
    Apply catalog policies:
    - Tier enforcement
    - Deactivate SKU (price == 0)
    - Reactivate SKU (inactive → active)
    - Add new SKU
    - Update existing active SKU

    NO database writes.
    NO notifications.
    """

    allowed_rows: List[NormalizedPriceRow] = []

    # Stats counters
    stats = {
        "updated_existing": 0,
        "added_new": 0,
        "reactivated": 0,
        "deactivated": 0,
        "skipped_due_to_tier": 0,
        "tier_max_rows": tier_max_rows,
        "active_sku_before": active_sku_before,
        "active_sku_after": active_sku_before,  # updated incrementally
    }

    active_sku_count = active_sku_before

    for row in incoming_rows:
        sku = row.sku_fingerprint
        price = row.price

        # -----------------------------
        # CASE 1: EXISTING ACTIVE SKU
        # -----------------------------
        if sku in existing_active_skus:
            if price == 0:
                # Deactivate
                allowed_rows.append(row)
                stats["deactivated"] += 1
                active_sku_count -= 1
                stats["active_sku_after"] = active_sku_count
            else:
                # Normal update
                allowed_rows.append(row)
                stats["updated_existing"] += 1

            continue

        # -----------------------------
        # CASE 2: EXISTING INACTIVE SKU
        # -----------------------------
        if sku in existing_inactive_skus:
            if price == 0:
                # Still inactive → ignore (no-op)
                continue

            # Reactivation consumes tier capacity
            if active_sku_count >= tier_max_rows:
                stats["skipped_due_to_tier"] += 1
                continue

            allowed_rows.append(row)
            stats["reactivated"] += 1
            active_sku_count += 1
            stats["active_sku_after"] = active_sku_count
            continue

        # -----------------------------
        # CASE 3: NEW SKU
        # -----------------------------
        if price == 0:
            # New SKU with zero price → ignore
            continue

        if active_sku_count >= tier_max_rows:
            stats["skipped_due_to_tier"] += 1
            continue

        allowed_rows.append(row)
        stats["added_new"] += 1
        active_sku_count += 1
        stats["active_sku_after"] = active_sku_count

    return allowed_rows, stats
