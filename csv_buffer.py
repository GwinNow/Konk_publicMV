# backend/store/csv_buffer.py

import csv
from pathlib import Path
from datetime import datetime

# =========================================================
# CONFIG
# =========================================================

BUFFER = []
BUFFER_LIMIT = 20   # batch size (checkpoint trigger)


FIELDS = [
    "event_id",
    "timestamp",
    "supermarket_code",
    "event_type",
    "typed_item_name",
    "sku",
    "item_name",
    "brand",
    "category",
    "intent_source",
    "resolution_status",
]


# =========================================================
# APPEND EVENT
# =========================================================

def append_event(event: dict):

    # minimal validation (safe guard)
    if not isinstance(event, dict):
        return

    BUFFER.append(event)

    if len(BUFFER) >= BUFFER_LIMIT:
        flush()


# =========================================================
# FLUSH (CHECKPOINT)
# =========================================================

def flush():

    global BUFFER

    if not BUFFER:
        return

    date = datetime.utcnow().strftime("%Y-%m-%d")

    path = Path(f"logs/item_attention_{date}.log.csv")
    path.parent.mkdir(exist_ok=True)

    file_exists = path.exists()

    try:

        # ----------------------------------------
        # SAFE COPY (prevents mutation issues)
        # ----------------------------------------
        batch = BUFFER.copy()

        # ----------------------------------------
        # WRITE LOG FILE
        # ----------------------------------------
        with open(path, "a", newline="", encoding="utf-8") as f:

            writer = csv.DictWriter(f, fieldnames=FIELDS)

            if not file_exists:
                writer.writeheader()

            writer.writerows(batch)

        # ----------------------------------------
        # CLEAR BUFFER (after successful write)
        # ----------------------------------------
        BUFFER.clear()

        # ----------------------------------------
        # CHECKPOINT → UPDATE AGGREGATES
        # ----------------------------------------
        from backend.store.aggregate_writer import update_today_aggregate_from_rows

        update_today_aggregate_from_rows(batch)

    except Exception:
        # must never break runtime
        pass