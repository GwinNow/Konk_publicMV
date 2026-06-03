# ============================================================
# MODEL SELECTION (OPENROUTER — MISTRAL NEMO ONLY)
# ============================================================

MISTRAL_FAST = "mistralai/mistral-nemo"


def select_model(
    *,
    prefer_fast: bool = False,
) -> str:
    """
    Model selection locked to Mistral NeMo.

    Notes:
    - Single model only (no branching)
    - prefer_fast retained for compatibility
    - Adapter handles execution and fallback
    """

    return MISTRAL_FAST