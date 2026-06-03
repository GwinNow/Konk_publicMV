# backend/services/worker/distributor_intents.py
"""
Distributor / Inventory UI intent definitions.

This file is **pure grammar + constants**.
- No routing
- No WhatsApp I/O
- No KV
- No database access

It exists to make intent handling explicit and testable.
"""

# ============================================================
# INTENT TYPES
# ============================================================

INTENT_DISTRIBUTOR = "DISTRIBUTOR"
INTENT_INVENTORY = "INVENTORY"


# ============================================================
# INTENT TRIGGERS (FIRST TOKEN ONLY)
# ============================================================

DISTRIBUTOR_INTENT_KEYWORDS = {
    "distributor",
    "distributors",
    "agent",
}

INVENTORY_INTENT_KEYWORDS = {
    "inventory",
    "stock",
    "products",
}


# ============================================================
# SUPPORTED FILTER KEYS
# ============================================================

# Distributor searchable fields
DISTRIBUTOR_FILTERS = {
    "distributor_code",
    "code",
    "distributor_name",
    "name",
    "country",
    "state",
    "state_province",
    "city",
    "status",
}

# Inventory searchable fields
INVENTORY_FILTERS = {
    "product",
    "product_name",
    "available_quantity",
    "manufacturer_price",
    "distributor_price",
    "retail_price",
    "currency",
    "status",
    "last_updated",
}


# ============================================================
# OPERATOR SUPPORT
# ============================================================

# Supported numeric operators
NUMERIC_OPERATORS = {
    "lt",   # <
    "gt",   # >
    "between",
}


# ============================================================
# USER-VISIBLE TITLES (FOR HELP / MENU)
# ============================================================

DISTRIBUTOR_FILTER_TITLES = [
    "Distributor Code",
    "Distributor Name",
    "Country",
    "State / Province",
    "City",
    "Status",
]

INVENTORY_FILTER_TITLES = [
    "Product Name",
    "Available Quantity",
    "Manufacturer Price",
    "Distributor Price",
    "Retail Price",
    "Currency",
    "Status",
    "Last Updated",
]


# ============================================================
# HELPERS (PURE)
# ============================================================

def is_distributor_intent(token: str) -> bool:
    return token in DISTRIBUTOR_INTENT_KEYWORDS


def is_inventory_intent(token: str) -> bool:
    return token in INVENTORY_INTENT_KEYWORDS


def is_valid_distributor_filter(key: str) -> bool:
    return key in DISTRIBUTOR_FILTERS


def is_valid_inventory_filter(key: str) -> bool:
    return key in INVENTORY_FILTERS
