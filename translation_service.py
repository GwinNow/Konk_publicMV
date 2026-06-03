from typing import Optional
import logging
import html
import google.auth
from google.cloud import translate

# =========================================
# CONFIG
# =========================================

# Bringit language → Google language code
LANG_MAP = {
    "EN": "en",
    "YORUBA": "yo",
    "IGBO": "ig",
    "HAUSA": "ha",
    "SWAHILI": "sw",
    "CHINESE": "zh",
    "RUSSIAN": "ru",
    "ARABIC": "ar",
    "PORTUGUESE": "pt",
    "FRENCH": "fr",
}

# User-facing fallback notice (LOCKED)
FALLBACK_NOTICE = (
    "Language option is currently unavailable. Continuing in English."
)

# =========================================
# RESULT OBJECT
# =========================================

class TranslationResult:
    def __init__(self, text: str, used_fallback: bool):
        self.text = text
        self.used_fallback = used_fallback


# =========================================
# CLIENT (v3)
# =========================================

_client: Optional[translate.TranslationServiceClient] = None


def _get_client() -> translate.TranslationServiceClient:
    global _client
    if _client is None:
        _client = translate.TranslationServiceClient()
    return _client


def _get_parent() -> str:
    """
    Resolve project ID from Application Default Credentials (ADC).
    """
    _, project_id = google.auth.default()
    return f"projects/{project_id}/locations/global"


def _sanitize_text(text) -> str:
    if text is None:
        return ""
    if not isinstance(text, str):
        return str(text)
    return text.strip()




import re

URL_PATTERN = re.compile(r'https?://\S+')

def _extract_urls(text: str):
    mapping = {}
    matches = URL_PATTERN.findall(text)

    for i, url in enumerate(matches):
        key = f"__URL_{i}__"
        mapping[key] = url
        text = text.replace(url, key)

    return text, mapping


def _restore_urls(text: str, mapping: dict):
    for key, url in mapping.items():
        text = text.replace(key, url)
    return text

# =========================================
# PROTECTED TOKEN GATE (STRUCTURAL ONLY)
# =========================================

PROTECTED_TOKENS = {
    "0",
    "+",
    "-",
    "#",

    "1","2","3","4","5","6","7","8","9","10",

    "{start}",
    "{end}",
    "{total}",

    "{store_name}",
    "{address}",
}

IMMUTABLE_SUBSTRINGS = [
    "bringitkonk",
]



def _contains_protected_token(text: str) -> bool:
    if not text:
        return False

    stripped = text.strip()

    return stripped in PROTECTED_TOKENS


def _strip_immutable_substrings(text: str):
    mapping = {}

    for i, tok in enumerate(IMMUTABLE_SUBSTRINGS):
        if tok in text:
            key = f"__IMMUTABLE_{i}__"
            mapping[key] = tok
            text = text.replace(tok, key)

    return text, mapping


def _restore_immutable_substrings(text: str, mapping: dict):
    for key, tok in mapping.items():
        text = text.replace(key, tok)
    return text


# =========================================
# INBOUND: USER → ENGLISH
# =========================================

def translate_to_english(text: str, source_language: str) -> TranslationResult:
    """
    Translate user text → English (canonical).
    On failure, return original text and mark fallback.
    """

    text = _sanitize_text(text)

    if not text or source_language in ("EN", "PIDGIN"):
        return TranslationResult(text=text, used_fallback=False)

    if source_language not in LANG_MAP:
        logging.warning("Unknown source language code.")
        return TranslationResult(text=text, used_fallback=True)

    try:
        client = _get_client()
        response = client.translate_text(
            request={
                "parent": _get_parent(),
                "contents": [text],
                "mime_type": "text/plain",
                "source_language_code": LANG_MAP[source_language],
                "target_language_code": "en",
            }
        )

        translated = response.translations[0].translated_text
        translated = html.unescape(translated)

        return TranslationResult(text=translated, used_fallback=False)

    except Exception:
        logging.warning("Inbound translation failed.")
        return TranslationResult(text=text, used_fallback=True)


# =========================================
# OUTBOUND: ENGLISH → USER LANGUAGE
# =========================================

def translate_from_english(text: str, target_language: str) -> TranslationResult:
    """
    Translate English → user-selected language.
    On failure, return English and mark fallback.
    """

    text = _sanitize_text(text)

    if not text or target_language in ("EN", "PIDGIN"):
        return TranslationResult(text=text, used_fallback=False)

    if target_language not in LANG_MAP:
        logging.warning("Unknown target language code.")
        return TranslationResult(text=text, used_fallback=True)

    # -------------------------------------
    # STRUCTURAL TOKEN BLOCK
    # -------------------------------------

    if _contains_protected_token(text):
        return TranslationResult(text=text, used_fallback=False)

    text, url_map = _extract_urls(text)
    text, immutable_map = _strip_immutable_substrings(text)

    try:

        import os
        print("CREDENTIAL PATH:", os.getenv("GOOGLE_APPLICATION_CREDENTIALS"))
        print("FILE EXISTS:", os.path.exists("/etc/secrets/gen-lang-client.json"))

        client = _get_client()
        response = client.translate_text(
            request={
                "parent": _get_parent(),
                "contents": [text],
                "mime_type": "text/plain",
                "source_language_code": "en",
                "target_language_code": LANG_MAP[target_language],
            }
        )

        translated = response.translations[0].translated_text
        translated = html.unescape(translated)
        translated = _restore_immutable_substrings(translated, immutable_map)
        translated = _restore_urls(translated, url_map)

        return TranslationResult(text=translated, used_fallback=False)

    except Exception as e:
        logging.warning(f"Outbound translation failed: {e}")
        return TranslationResult(text=text, used_fallback=True)


#//////////////////////////////////////////////////////////

def translate_orchestrator_phrases(text: str, lang_code: str | None) -> str:
    if not lang_code:
        return text

    from backend.services.worker.translation_service import translate_from_english

    result = translate_from_english(text, lang_code)
    return result.text

