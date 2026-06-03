from backend.services.analytics.ai_reasoning.llm.mistral_adapter import generate
import re


# ============================================================
# SAFE PARSER
# ============================================================

def _safe_parse_indexes(text):

    if not text:
        return []

    nums = re.findall(r"\d+", text)

    return [int(n) for n in nums]


# ============================================================
# EXTRACT BRANDS FROM CATALOG
# ============================================================

def _extract_brands(catalog_items):

    brands = set()

    for item in catalog_items:

        meta = getattr(item, "metadata", {}) or {}

        brand = (meta.get("brand") or "").strip().lower()

        if brand:
            brands.add(brand)

    return brands


# ============================================================
# FAST RESOLVE (STRICT + BRAND AWARE)
# ============================================================

def _fast_resolve(user_text, catalog_items, limit=30):

    user_text = (user_text or "").lower().strip()

    if not user_text:
        return []

    words = user_text.split()

    # --------------------------------------------------------
    # BLOCK VAGUE QUERIES
    # --------------------------------------------------------

    BLOCK_WORDS = {
        "all", "search", "show", "items", "products", "available"
    }

    if len(words) > 2:
        return []

    if any(w in BLOCK_WORDS for w in words):
        return []

    # --------------------------------------------------------
    # BRAND DETECTION (FROM CATALOG)
    # --------------------------------------------------------

    brands = _extract_brands(catalog_items)

    if user_text in brands:

        results = []

        for item in catalog_items:

            meta = getattr(item, "metadata", {}) or {}
            brand = (meta.get("brand") or "").lower()

            if brand == user_text:
                results.append(item)

        return results[:limit]

    # --------------------------------------------------------
    # NORMAL MATCH
    # --------------------------------------------------------

    scored = []

    for item in catalog_items:

        meta = getattr(item, "metadata", {}) or {}

        name = (getattr(item, "item_name", "") or "").lower()
        brand = (meta.get("brand") or "").lower()
        category = (getattr(item, "category", "") or "").lower()

        text = f"{name} {brand} {category}"

        score = 0

        if user_text in text:
            score += 5

        for w in words:
            if w in text:
                score += 2

        if score > 0:
            scored.append((score, item))

    if not scored:
        return []

    scored.sort(key=lambda x: x[0], reverse=True)

    if scored[0][0] < 4:
        return []

    return [i for _, i in scored[:limit]]


# ============================================================
# ADVISORY BRAIN
# ============================================================

def advisory_brain(user_text, catalog_items, k=30):

    if not catalog_items:
        return []

    user_text = (user_text or "").strip()

    # ============================================================
    # FAST PATH
    # ============================================================

    fast_results = _fast_resolve(user_text, catalog_items, limit=k)

    if fast_results:
        return fast_results[:k]

    # ============================================================
    # BUILD COMPRESSED CATALOG
    # ============================================================

    lines = []

    for i, item in enumerate(catalog_items):

        meta = getattr(item, "metadata", {}) or {}

        name = (getattr(item, "item_name", "") or "").strip()
        brand = (meta.get("brand") or "").strip()
        category = (getattr(item, "category", "") or "").strip()

        parts = [name]

        if brand and brand.lower() not in name.lower():
            parts.append(brand)

        if category:
            parts.append(category)

        line = f"{i}. " + " ".join(parts)

        lines.append(line)

    catalog_block = "\n".join(lines)

    # ============================================================
    # IMPROVED PROMPT (STRICT CATEGORY + BRAND)
    # ============================================================

    prompt = f"""
You are selecting relevant supermarket items.

User query:
{user_text}

Items:
{catalog_block}

INSTRUCTIONS:

1. Identify intent:
   - BRAND (e.g. Nestle, Maggi)
   - PRODUCT TYPE (e.g. milk, soap)
   - USE CASE (e.g. breakfast, cooking)

2. Apply STRICT filtering:

IF BRAND:
- ONLY return items of that brand
- DO NOT include any other brand

IF PRODUCT TYPE:
- ONLY return that product type

IF USE CASE:
- ONLY return strongly relevant items

3. NEVER include unrelated items

4. Prefer strong matches only

OUTPUT:
- Return ONLY a JSON array of indexes
- Example: [1, 5, 10]
- Max {k}
- No explanation
"""

    # ============================================================
    # LLM CALL
    # ============================================================

    response = generate(
        prompt=prompt,
        max_output_tokens=80,
        temperature=0.0,
    )

    text = (response.get("text") or "").strip()

    # ============================================================
    # SAFE PARSE
    # ============================================================

    indexes = _safe_parse_indexes(text)

    indexes = [
        i for i in indexes
        if 0 <= i < len(catalog_items)
    ]

    if not indexes:
        return []

    selected = [catalog_items[i] for i in indexes]

    # ============================================================
    # FINAL CLEAN FILTER (EXTRA SAFETY)
    # ============================================================

    query_lower = user_text.lower()

    filtered = []

    for item in selected:

        meta = getattr(item, "metadata", {}) or {}

        text = " ".join([
            getattr(item, "item_name", "") or "",
            meta.get("brand", "") or "",
            getattr(item, "category", "") or "",
        ]).lower()

        if query_lower in text:
            filtered.append(item)

    if filtered:
        return filtered[:k]

    return selected[:k]

