# backend/services/analytics_service.py

"""
Analytics Service — Comparative Price History (READ-ONLY)

This service provides bounded, factual price comparisons derived from:
- bringit.prices_clean   (current state)
- bringit.prices_history (immutable change log)

It DOES NOT:
- expose raw event timelines (except admin paths later)
- mutate data
- run AI
- depend on catalog_service

Comparisons supported:
1. Today vs 7 / 30 / 60 / 90 days ago
2. Price at time T1 vs price at time T2
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any

from backend.services.storage_service import get_conn


# =====================================================
# INTERNAL — resolve price at or before a timestamp
# =====================================================
def _resolve_price_at_or_before(
    supermarket_code: str,
    sku_fingerprint: str,
    at_time: datetime,
) -> Optional[Dict[str, Any]]:
    """
    Resolve the most recent known price <= at_time.

    Resolution order:
- prices_clean (if normalized_at <= at_time)
- prices_history (latest PRICE_CHANGED <= at_time)

    Returns:
    {
      "price": Decimal,
      "currency": str,
      "resolved_at": datetime
    }
    or None if no price existed yet.
    """

    with get_conn() as conn:
        with conn.cursor() as cur:

            # 1. Current state check
            cur.execute(
                """
                SELECT
                    price,
                    currency,
                    normalized_at
                FROM bringit.prices_clean
                WHERE supermarket_code = %s
                  AND sku_fingerprint = %s
                  AND normalized_at <= %s
                  AND price > 0
                  AND currency IS NOT NULL;
                """,
                (supermarket_code, sku_fingerprint, at_time),
            )

            row = cur.fetchone()
            if row:
                return {
                    "price": row[0],
                    "currency": row[1],
                    "resolved_at": row[2],
                }

            # 2. Historical fallback
            cur.execute(
                """
                SELECT
                    (payload->>'new_price')::numeric AS price,
                    payload->>'currency'            AS currency,
                    changed_at
                FROM bringit.prices_history
                WHERE supermarket_code = %s
                  AND payload->>'sku_fingerprint' = %s
                  AND changed_at <= %s
                  AND event_type = 'PRICE_CHANGED'
                ORDER BY changed_at DESC
                LIMIT 1;
                """,
                (supermarket_code, sku_fingerprint, at_time),
            )

            row = cur.fetchone()
            if not row:
                return None

            return {
                "price": row[0],
                "currency": row[1],
                "resolved_at": row[2],
            }


# =====================================================
# INTERNAL — trend computation
# =====================================================
def _trend(past: Optional[float], current: Optional[float]) -> str:
    if past is None or current is None:
        return "UNKNOWN"
    if current > past:
        return "UP"
    if current < past:
        return "DOWN"
    return "SAME"


# =====================================================
# 1. SKU FIXED-WINDOW COMPARISON
# =====================================================
def get_sku_price_window_comparison(
    supermarket_code: str,
    sku_fingerprint: str,
) -> Dict[str, Any]:
    """
    Compare current price with prices at:
    - 7, 30, 60, 90 days ago

    Output is safe for:
    - Shoppers
    - Bots
    - Supermarkets
    """

    now = datetime.utcnow()

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    item_name,
                    price,
                    currency,
                    normalized_at
                FROM bringit.prices_clean
                WHERE supermarket_code = %s
                  AND sku_fingerprint = %s
                  AND price > 0
                  AND currency IS NOT NULL;
                """,
                (supermarket_code, sku_fingerprint),
            )

            row = cur.fetchone()
            if not row:
                return {
                    "sku_fingerprint": sku_fingerprint,
                    "available": False,
                }

            item_name, current_price, currency, normalized_at = row

    windows = {
        "7d": now - timedelta(days=7),
        "30d": now - timedelta(days=30),
        "60d": now - timedelta(days=60),
        "90d": now - timedelta(days=90),
    }

    history = {}
    for key, ts in windows.items():
        resolved = _resolve_price_at_or_before(
            supermarket_code,
            sku_fingerprint,
            ts,
        )
        history[key] = resolved["price"] if resolved else None

    return {
        "sku_fingerprint": sku_fingerprint,
        "item_name": item_name,
        "currency": currency,
        "current_price": float(current_price),

        "price_7d_ago": history["7d"],
        "price_30d_ago": history["30d"],
        "price_60d_ago": history["60d"],
        "price_90d_ago": history["90d"],

        "trend_7d": _trend(history["7d"], current_price),
        "trend_30d": _trend(history["30d"], current_price),
        "trend_60d": _trend(history["60d"], current_price),
        "trend_90d": _trend(history["90d"], current_price),
    }


# =====================================================
# 2. SKU TIME-RANGE COMPARISON (T1 vs T2)
# =====================================================
def get_sku_price_time_range_comparison(
    supermarket_code: str,
    sku_fingerprint: str,
    t1: datetime,
    t2: datetime,
) -> Dict[str, Any]:
    """
    Compare price at time T1 vs price at time T2.

    Deterministic rules:
    - Resolve most recent price <= timestamp
    - No interpolation
    - No guessing
    """

    p1 = _resolve_price_at_or_before(supermarket_code, sku_fingerprint, t1)
    p2 = _resolve_price_at_or_before(supermarket_code, sku_fingerprint, t2)

    if not p1 or not p2:
        return {
            "sku_fingerprint": sku_fingerprint,
            "t1": t1.isoformat(),
            "t2": t2.isoformat(),
            "available": False,
        }

    price1 = float(p1["price"])
    price2 = float(p2["price"])

    absolute_change = price2 - price1
    percentage_change = (
        (absolute_change / price1) * 100 if price1 else None
    )

    return {
        "sku_fingerprint": sku_fingerprint,
        "currency": p2["currency"],

        "t1": t1.isoformat(),
        "price_t1": price1,

        "t2": t2.isoformat(),
        "price_t2": price2,

        "trend": _trend(price1, price2),
        "absolute_change": absolute_change,
        "percentage_change": percentage_change,
    }

# =====================================================
# 3. AGGREGATE ANALYTICS — SKU PRICE VOLATILITY
# =====================================================
def get_sku_price_volatility(
    supermarket_code: str,
    days: int = 30,
) -> list[dict]:
    """
    Aggregate price volatility per SKU.

    Metrics:
    - total price changes in window
    - increases vs decreases
    - days since last change

    Intended for supermarket sales & pricing decisions.
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH changes AS (
                    SELECT
                        payload->>'sku_fingerprint' AS sku_fingerprint,
                        (payload->>'old_price')::numeric AS old_price,
                        (payload->>'new_price')::numeric AS new_price,
                        changed_at
                    FROM bringit.prices_history
                    WHERE supermarket_code = %s
                      AND event_type = 'PRICE_CHANGED'
                      AND changed_at >= now() - (%s || ' days')::interval
                ),
                agg AS (
                    SELECT
                        sku_fingerprint,
                        COUNT(*)                         AS change_count,
                        COUNT(*) FILTER (WHERE new_price > old_price) AS increase_count,
                        COUNT(*) FILTER (WHERE new_price < old_price) AS decrease_count,
                        MAX(changed_at)                  AS last_change_at
                    FROM changes
                    GROUP BY sku_fingerprint
                )
                SELECT
                    a.sku_fingerprint,
                    pc.item_name,
                    pc.category,
                    a.change_count,
                    a.increase_count,
                    a.decrease_count,
                    EXTRACT(DAY FROM (now() - a.last_change_at))::int AS days_since_last_change
                FROM agg a
                JOIN bringit.prices_clean pc
                  ON pc.supermarket_code = %s
                 AND pc.sku_fingerprint = a.sku_fingerprint
                WHERE pc.price > 0
                ORDER BY a.change_count DESC;
                """,
                (supermarket_code, days, supermarket_code),
            )

            rows = cur.fetchall()

    return [
        {
            "sku_fingerprint": r[0],
            "item_name": r[1],
            "category": r[2],
            "price_change_count": r[3],
            "increase_count": r[4],
            "decrease_count": r[5],
            "days_since_last_change": r[6],
            "volatility": (
                "HIGH" if r[3] >= 5 else
                "MEDIUM" if r[3] >= 2 else
                "LOW"
            ),
        }
        for r in rows
    ]

# =====================================================
# 4. AGGREGATE ANALYTICS — CATEGORY VOLATILITY
# =====================================================
def get_category_price_volatility(
    supermarket_code: str,
    days: int = 30,
) -> list[dict]:
    """
    Aggregate price volatility per category.

    Answers:
    - Which categories are unstable?
    - Where should discounts or reviews focus?
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH changes AS (
                    SELECT
                        pc.category,
                        (ph.payload->>'old_price')::numeric AS old_price,
                        (ph.payload->>'new_price')::numeric AS new_price
                    FROM bringit.prices_history ph
                    JOIN bringit.prices_clean pc
                      ON pc.supermarket_code = ph.supermarket_code
                     AND pc.sku_fingerprint = ph.payload->>'sku_fingerprint'
                    WHERE ph.supermarket_code = %s
                      AND ph.event_type = 'PRICE_CHANGED'
                      AND ph.changed_at >= now() - (%s || ' days')::interval
                      AND pc.price > 0
                )
                SELECT
                    category,
                    COUNT(*)                         AS total_changes,
                    COUNT(*) FILTER (WHERE new_price > old_price) AS increases,
                    COUNT(*) FILTER (WHERE new_price < old_price) AS decreases
                FROM changes
                GROUP BY category
                ORDER BY total_changes DESC;
                """,
                (supermarket_code, days),
            )

            rows = cur.fetchall()

    return [
        {
            "category": r[0],
            "price_change_count": r[1],
            "increase_count": r[2],
            "decrease_count": r[3],
            "volatility": (
                "HIGH" if r[1] >= 10 else
                "MEDIUM" if r[1] >= 4 else
                "LOW"
            ),
        }
        for r in rows
    ]

# =====================================================
# 5. AGGREGATE ANALYTICS — STALE PRICES
# =====================================================
def get_stale_prices(
    supermarket_code: str,
    days_without_change: int = 60,
) -> list[dict]:
    """
    Identify SKUs with no price change in N days.

    Marketing use:
    - Forgotten items
    - Candidates for review or promotion
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    pc.sku_fingerprint,
                    pc.item_name,
                    pc.category,
                    EXTRACT(DAY FROM (now() - pc.normalized_at))::int AS days_since_update
                FROM bringit.prices_clean pc
                WHERE pc.supermarket_code = %s
                  AND pc.price > 0
                  AND pc.normalized_at <= now() - (%s || ' days')::interval
                ORDER BY days_since_update DESC;
                """,
                (supermarket_code, days_without_change),
            )

            rows = cur.fetchall()

    return [
        {
            "sku_fingerprint": r[0],
            "item_name": r[1],
            "category": r[2],
            "days_since_last_update": r[3],
            "status": "STALE",
        }
        for r in rows
    ]

# =====================================================
# 6. AGGREGATE ANALYTICS — PROMO EFFECTIVENESS (CURRENT)
# =====================================================
def get_current_promo_effectiveness(
    supermarket_code: str,
) -> dict:
    """
    Evaluate effectiveness of the CURRENT promo.

    Assumptions:
    - promos_current is overwrite-only
    - updated_at = promo start time
    - No promo history exists

    Measures:
    - Price changes AFTER promo start
    - Increase vs decrease counts
    """

    with get_conn() as conn:
        with conn.cursor() as cur:

            # ---------------------------------------------
            # 1. Get current promo start time
            # ---------------------------------------------
            cur.execute(
                """
                SELECT
                    promo_text,
                    updated_at
                FROM bringit.promos_current
                WHERE supermarket_code = %s;
                """,
                (supermarket_code,),
            )

            promo = cur.fetchone()
            if not promo:
                return {
                    "promo_active": False,
                }

            promo_text, promo_start = promo

            # ---------------------------------------------
            # 2. Analyze price changes since promo start
            # ---------------------------------------------
            cur.execute(
                """
                SELECT
                    payload->>'sku_fingerprint' AS sku_fingerprint,
                    (payload->>'old_price')::numeric AS old_price,
                    (payload->>'new_price')::numeric AS new_price
                FROM bringit.prices_history
                WHERE supermarket_code = %s
                  AND event_type = 'PRICE_CHANGED'
                  AND changed_at >= %s;
                """,
                (supermarket_code, promo_start),
            )

            rows = cur.fetchall()

    total_changes = len(rows)
    increases = sum(1 for r in rows if r[2] > r[1])
    decreases = sum(1 for r in rows if r[2] < r[1])

    return {
        "promo_active": True,
        "promo_start": promo_start.isoformat(),
        "promo_text_excerpt": promo_text[:120],
        "price_changes_during_promo": total_changes,
        "price_increase_count": increases,
        "price_decrease_count": decreases,
        "net_effect": (
            "FAVORABLE"
            if decreases > increases
            else "UNFAVORABLE"
            if increases > decreases
            else "NEUTRAL"
        ),
    }

# =====================================================
# 7. INTENT ANALYTICS — EVENT EMISSION (called by bot / API layer)
# =====================================================
def record_intent_event(
    supermarket_code: str,
    intent_type: str,
    category: str | None = None,
) -> None:
    """
    Record a classified user intent.

    Rules:
    - No message text
    - No phone numbers
    - No identifiers
    - Fire ONLY after a successful response
    """

    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO bringit.intent_events (
                        supermarket_code,
                        intent_type,
                        category
                    )
                    VALUES (%s, %s, %s);
                    """,
                    (supermarket_code, intent_type, category),
                )

# =====================================================
# 8. INTENT ANALYTICS — AGGREGATES (what supermarkets see)
# =====================================================
def get_intent_summary(
    supermarket_code: str,
    days: int = 30,
) -> list[dict]:
    """
    Aggregate user intent over a time window.

    Answers:
    - What customers care about
    - How they interact with prices
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    intent_type,
                    COUNT(*) AS count
                FROM bringit.intent_events
                WHERE supermarket_code = %s
                  AND occurred_at >= now() - (%s || ' days')::interval
                GROUP BY intent_type
                ORDER BY count DESC;
                """,
                (supermarket_code, days),
            )

            rows = cur.fetchall()

    return [
        {
            "intent_type": r[0],
            "count": r[1],
        }
        for r in rows
    ]


# =====================================================
# 9. INTENT ANALYTICS — CATEGORY INTEREST  (very valuable for marketing)
# =====================================================
def get_category_interest(
    supermarket_code: str,
    days: int = 30,
) -> list[dict]:
    """
    Identify categories that attract the most attention.
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    category,
                    COUNT(*) AS count
                FROM bringit.intent_events
                WHERE supermarket_code = %s
                  AND category IS NOT NULL
                  AND occurred_at >= now() - (%s || ' days')::interval
                GROUP BY category
                ORDER BY count DESC;
                """,
                (supermarket_code, days),
            )

            rows = cur.fetchall()

    return [
        {
            "category": r[0],
            "interest_count": r[1],
        }
        for r in rows
    ]
