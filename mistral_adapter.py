import os
import logging
from typing import Dict, Any

import requests

# ============================================================
# MODEL (OPENROUTER — MISTRAL NEMO)
# ============================================================

from backend.services.analytics.ai_reasoning.llm.model_selector import select_model

MISTRAL_MODEL = select_model()


# ============================================================
# ERRORS
# ============================================================

class MistralUnavailable(Exception):
    pass


# ============================================================
# CLIENT
# ============================================================

def _get_api_key() -> str:

    key = os.getenv("OPENROUTER_API_KEY")

    if not key:
        raise MistralUnavailable("OPENROUTER_API_KEY not set")

    return key


# ============================================================
# GENERATION (SAFE + LOGGING)
# ============================================================

def generate(
    *,
    prompt: str,
    max_output_tokens: int = 80,
    temperature: float = 0.0,
) -> Dict[str, Any]:

    logging.info("LLM_CALL_START")

    # --------------------------------------------------------
    # SAFE API KEY FETCH
    # --------------------------------------------------------

    try:
        api_key = _get_api_key()
    except MistralUnavailable:
        logging.warning("LLM_SKIPPED: Missing OPENROUTER_API_KEY")
        return {
            "text": "",
            "tokens": {
                "input": 0,
                "output": 0,
                "total": 0,
            }
        }

    url = "https://openrouter.ai/api/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://bringit.app",
        "X-Title": "Bringit",
    }

    payload = {
        "model": MISTRAL_MODEL,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "max_tokens": max_output_tokens,
        "temperature": temperature,
    }

    # --------------------------------------------------------
    # SAFE REQUEST EXECUTION
    # --------------------------------------------------------

    try:

        r = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=5,
        )

        if r.status_code != 200:
            logging.error(f"LLM_HTTP_ERROR: {r.text}")
            return {
                "text": "",
                "tokens": {
                    "input": 0,
                    "output": 0,
                    "total": 0,
                }
            }

        data = r.json()

        logging.info("LLM_CALL_SUCCESS")

        text = data["choices"][0]["message"]["content"].strip()

        logging.info(f"LLM_RESPONSE: {text[:120]}")

        usage = data.get("usage", {})

        return {
            "text": text,
            "tokens": {
                "input": usage.get("prompt_tokens", 0),
                "output": usage.get("completion_tokens", 0),
                "total": usage.get("total_tokens", 0),
            }
        }

    except Exception:
        logging.exception("LLM_CALL_FAILED")

        return {
            "text": "",
            "tokens": {
                "input": 0,
                "output": 0,
                "total": 0,
            }
        }