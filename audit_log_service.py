from datetime import datetime
import json
from backend.services.storage_service import get_conn


def emit(event: str, payload: dict) -> None:
    """
    Append-only audit event emitter.
    Non-blocking by design.
    """

    try:
        with get_conn() as conn:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO bringit.audit_ingestion_events (
                            event,
                            payload,
                            occurred_at
                        )
                        VALUES (%s, %s::jsonb, %s);
                        """,
                        (
                            event,
                            json.dumps(payload),   # ✅ serialize dict
                            datetime.utcnow(),
                        ),
                    )
    except Exception:
        # Observability must never break the system
        pass
