import time
from typing import Optional


# ============================================================
# TOKEN-BASED GUARD (REPLACES CALL COUNT)
# ============================================================

MAX_TOKENS_PER_DAY = 20_000_000  # adjust based on budget


# 🔥 OPTIONAL HARD CAP PER REQUEST (ANTI-ABUSE)
MAX_TOKENS_PER_REQUEST = 2000


STATE = {
    "day": None,
    "tokens": 0,
}


def _today() -> int:
    return int(time.time() // 86400)


def allow_tokens(tokens: int, fallback_chars: int = 0) -> bool:
    """
    Hard token guard.

    Guarantees:
    - Cost-aligned enforcement (tokens = billing)
    - Handles missing token usage (Mistral fallback)
    - Prevents single-request abuse
    - Daily reset
    """

    today = _today()

    if STATE["day"] != today:
        STATE["day"] = today
        STATE["tokens"] = 0

    # --------------------------------------------------------
    # 🔥 FALLBACK TOKEN ESTIMATION (CRITICAL FOR MISTRAL)
    # --------------------------------------------------------

    if tokens == 0 and fallback_chars > 0:
        # ~4 chars ≈ 1 token (safe estimate)
        tokens = max(1, fallback_chars // 4)

    # --------------------------------------------------------
    # 🔒 PER-REQUEST HARD CAP
    # --------------------------------------------------------

    if tokens > MAX_TOKENS_PER_REQUEST:
        raise RuntimeError("LLM_REQUEST_TOO_LARGE")

    # --------------------------------------------------------
    # 🔒 DAILY LIMIT
    # --------------------------------------------------------

    if STATE["tokens"] + tokens > MAX_TOKENS_PER_DAY:
        raise RuntimeError("LLM_TOKEN_QUOTA_EXCEEDED")

    STATE["tokens"] += tokens

    return True


def remaining_tokens() -> Optional[int]:
    """
    For diagnostics / UI only.
    """

    if STATE["day"] != _today():
        return MAX_TOKENS_PER_DAY

    return max(0, MAX_TOKENS_PER_DAY - STATE["tokens"])