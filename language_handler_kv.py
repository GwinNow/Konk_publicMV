# backend/services/worker/language_handler_kv.py
# ============================================================
# KV-AUTHORITATIVE LANGUAGE HANDLER (FINAL, UNBLOCKED)
# ============================================================
#
# RULES (LOCKED):
# - Numeric selection only
# - ALWAYS write KV on valid number
# - NEVER block based on supported_languages
# - Translation fallback is handled elsewhere
#
# ============================================================

from datetime import datetime
from typing import List

from backend.services.worker.kv import get_kv


# ------------------------------------------------------------
# Numeric input → canonical internal language code
# ------------------------------------------------------------

LANGUAGE_INPUT_MAP = {
    "1": "EN",
    "2": "YORUBA",
    "3": "HAUSA",
    "4": "IGBO",
    "5": "SWAHILI",
    "6": "CHINESE",
    "7": "RUSSIAN",
    "8": "ARABIC",
    "9": "PORTUGUESE",
    "10": "FRENCH",
}


def _k(phone: str, key: str) -> str:
    return f"user:{phone}:{key}"


def handle_language_selection_kv(
    *,
    user_phone: str,
    user_text: str,
    supported_languages: List[str],  # accepted, NOT enforced
) -> None:
    """
    KV-authoritative language selection.

    - Accepts numeric input only
    - Always writes canonical language to KV
    - Never blocks user choice
    """

    if not user_phone:
        return

    text = (user_text or "").strip()

    if text not in LANGUAGE_INPUT_MAP:
        return

    lang_code = LANGUAGE_INPUT_MAP[text]

    kv = get_kv()

    kv.set(
        _k(user_phone, "language"),
        {
            "code": lang_code,
            "set_at": datetime.utcnow().isoformat(),
            "expires_at": None,
        },
    )

    kv.delete(_k(user_phone, "changing_language"))

