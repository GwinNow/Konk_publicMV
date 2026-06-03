from backend.services.storage_service import get_conn


def get_worker_conversation_config_endpoint(supermarket_code: str):
    """
    WORKER CONVERSATION CONFIG ENDPOINT

    Purpose:
    - Resolve default language (store preference)
    - Provide greeting and basic conversational context
    - Expose platform-supported languages for user selection
    - Read-only
    """

    query = """
        SELECT
            a.language_option,
            a.custom_greeting,
            a.opening_hours,
            a.delivery
        FROM bringit.supermarket_attributes a
        WHERE a.supermarket_code = %s
          AND a.status = 'ACTIVE'
        LIMIT 1;
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (supermarket_code,))
            row = cur.fetchone()

    if not row:
        return None

    default_language = row[0]

    return {
        # Store-preferred default language
        "default_language": default_language,

        # Platform-supported languages (user may choose any)
        "supported_languages": [
            "EN",
            "YORUBA",
            "HAUSA",
            "IGBO",
            "PIDGIN",
            "FRENCH",
            "PORTUGUESE",
            "SWAHILI",
            "CHINESE",
        ],

        "custom_greeting": row[1],
        "opening_hours": row[2],
        "delivery": row[3],
    }
