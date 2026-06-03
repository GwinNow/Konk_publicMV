# backend/services/worker/distributor_kv.py

"""
Isolated in-memory KV for Distributor UI paging ONLY.

- NOT shared with any other component
- Safe to lose at any time
- TTL enforced locally
"""

import time
from typing import Optional, Dict


TTL_SECONDS = 600  # 10 minutes
KV_PREFIX = "distui"


class DistributorKV:
    def __init__(self):
        self._store: Dict[str, Dict] = {}
        self._expiry: Dict[str, float] = {}

    # =========================================================
    # INTERNAL KEY (CURSOR ONLY)
    # =========================================================

    def _key(
        self,
        *,
        from_number: str,
        supermarket_code: str,
        manufacturer_name: str,
    ) -> str:
        return f"{KV_PREFIX}:{from_number}:{supermarket_code}:{manufacturer_name}"

    # =========================================================
    # CURSOR STORAGE (BACKWARD-COMPATIBLE, EXTENDED)
    # =========================================================

    def save_cursor(
        self,
        *,
        from_number: str,
        supermarket_code: str,
        manufacturer_name: str,
        intent: str,
        search: str,
        offset: int,
        prev_intent: Optional[str] = None,
    ) -> None:
        """
        Save UI cursor state.

        Backward-compatible:
        - Existing callers that do not pass prev_intent still work.
        - prev_intent is auto-derived from the previous cursor when absent.

        Fields:
        - intent: current UI state
        - search: current search text
        - offset: pagination offset
        - prev_intent: previous UI state (for `0` back navigation)
        """
        key = self._key(
            from_number=from_number,
            supermarket_code=supermarket_code,
            manufacturer_name=manufacturer_name,
        )

        existing = self._store.get(key) or {}

        self._store[key] = {
            "intent": intent,
            "search": search,
            "offset": offset,
            "prev_intent": prev_intent or existing.get("intent"),
        }

        self._expiry[key] = time.time() + TTL_SECONDS

    def load_cursor(
        self,
        *,
        from_number: str,
        supermarket_code: str,
        manufacturer_name: str,
    ) -> Optional[Dict]:
        """
        Load cursor state if not expired.
        Returns None if expired or missing.
        """
        key = self._key(
            from_number=from_number,
            supermarket_code=supermarket_code,
            manufacturer_name=manufacturer_name,
        )

        exp = self._expiry.get(key)
        if not exp or time.time() > exp:
            self._store.pop(key, None)
            self._expiry.pop(key, None)
            return None

        return self._store.get(key)

    def clear_cursor(
        self,
        *,
        from_number: str,
        supermarket_code: str,
        manufacturer_name: str,
    ) -> None:
        """
        Clear cursor completely (hard reset to Main Menu).
        """
        key = self._key(
            from_number=from_number,
            supermarket_code=supermarket_code,
            manufacturer_name=manufacturer_name,
        )
        self._store.pop(key, None)
        self._expiry.pop(key, None)

    # =========================================================
    # CSW INBOUND TRACKING (UNCHANGED — PARITY ONLY)
    # =========================================================

    def set_last_inbound(self, *, from_number: str) -> None:
        """
        Record last inbound WhatsApp message timestamp.
        Used ONLY for CSW parity.
        """
        self._store[f"user:{from_number}:last_inbound_ts"] = time.time()

    def get_last_inbound(self, *, from_number: str):
        """
        Retrieve last inbound timestamp for CSW checks.
        """
        return self._store.get(f"user:{from_number}:last_inbound_ts")


# =========================================================
# SINGLETON (DISTRIBUTOR-ONLY)
# =========================================================

_distributor_kv = DistributorKV()


def get_distributor_kv() -> DistributorKV:
    return _distributor_kv
