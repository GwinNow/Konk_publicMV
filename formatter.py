# ============================================================
# DETERMINISTIC FORMATTER (AUTHORITATIVE — FIXED)
# ============================================================

def _get(item, key, default=None):

    if hasattr(item, key):
        return getattr(item, key)

    if isinstance(item, dict):
        return item.get(key, default)

    return default


def format_items(items, currency):

    """
    STRICT formatter.

    Rules:
    - item_name + size/weight/volume + price ONLY
    - skip items without variant
    - deterministic output
    - stable indexing (no gaps)
    """

    lines = []
    idx = 1  # ✅ FIXED: stable indexing

    for item in items:

        name = _get(item, "item_name", "") or ""
        price = _get(item, "price", 0)

        # --------------------------------------------------
        # SAFE METADATA ACCESS (FIXED)
        # --------------------------------------------------

        meta = _get(item, "metadata", {})
        if not isinstance(meta, dict):
            meta = {}

        size = meta.get("size", "")
        weight = meta.get("weight", "")
        volume = meta.get("volume", "")

        # --------------------------------------------------
        # BUILD VARIANT (STRICT)
        # --------------------------------------------------

        variant_parts = []

        if size:
            variant_parts.append(size)

        if weight:
            variant_parts.append(weight)

        if volume:
            variant_parts.append(volume)

        variant = " ".join(variant_parts).strip()

        # --------------------------------------------------
        # HARD FILTER — NO VARIANT
        # --------------------------------------------------

        if not variant:
            continue

        # --------------------------------------------------
        # PRICE FORMAT
        # --------------------------------------------------

        try:
            price_str = f"{int(price):,}"
        except Exception:
            price_str = str(price)

        # --------------------------------------------------
        # CLEAN NAME + VARIANT (FIXED WHITESPACE)
        # --------------------------------------------------

        full_name = f"{name} {variant}".strip()

        # --------------------------------------------------
        # FINAL LINE (NO INDEX GAPS)
        # --------------------------------------------------

        lines.append(f"{idx}. {full_name} — {currency}{price_str}")
        idx += 1  # ✅ increment only after valid append

    # --------------------------------------------------
    # EMPTY CASE
    # --------------------------------------------------

    if not lines:
        return "No more items found. Try something else."

    return "\n".join(lines)