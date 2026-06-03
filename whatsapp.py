"""
WhatsApp send adapters for Worker.

This file is the ONLY place that knows how to send messages.
Actual transport (Cloudflare Worker, Meta API, mock) is abstracted here.
"""

import logging
import time
from typing import Optional, List, Dict

import os
import asyncio
import httpx

import threading

from backend.services.storage_service import get_conn

WHATSAPP_API_BASE = "https://graph.facebook.com/v18.0"

# ============================================================
# ASYNC HTTP CLIENT (HIGH CONCURRENCY SAFE)
# ============================================================

_HTTP_LIMITS = httpx.Limits(
    max_connections=2000,
    max_keepalive_connections=500,
)

_HTTP_TIMEOUT = httpx.Timeout(
    timeout=10.0,
    connect=15.0,
)

_async_client = httpx.AsyncClient(
    limits=_HTTP_LIMITS,
    timeout=_HTTP_TIMEOUT,
    http2=True,
)

_HTTP_SEMAPHORE = asyncio.Semaphore(1000)


# ============================================================
# BACKGROUND EVENT LOOP
# ============================================================

_background_loop = asyncio.new_event_loop()


def _start_background_loop():
    asyncio.set_event_loop(_background_loop)
    _background_loop.run_forever()


_background_thread = threading.Thread(
    target=_start_background_loop,
    daemon=True,
)

_background_thread.start()


# ============================================================
# TOKEN RESOLVER (MULTI ACCOUNT SUPPORT)
# ============================================================

_TOKEN_CACHE = {}
_TOKEN_CACHE_TTL = 300


def _resolve_whatsapp_token(phone_number_id: str):

    now = time.time()

    cached = _TOKEN_CACHE.get(phone_number_id)
    if cached:
        expires_at, token = cached
        if now < expires_at:
            return token

    sql = """
        SELECT whatsapp_token
        FROM bringit.supermarket_attributes
        WHERE phone_number_id = %s
        LIMIT 1;
    """

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (phone_number_id,))
                row = cur.fetchone()
    except Exception:
        logging.exception("[WHATSAPP TOKEN LOOKUP FAILED]")
        return None

    if not row or not row[0]:
        logging.error(
            "[WHATSAPP TOKEN MISSING] phone_number_id=%s outbound_blocked",
            phone_number_id,
        )
        return None

    token = row[0]

    _TOKEN_CACHE[phone_number_id] = (
        now + _TOKEN_CACHE_TTL,
        token,
    )

    return token


# ============================================================
# TEXT MESSAGE (LEGACY — GUARDED)
# ============================================================
def send_text_message(
    user_phone: str,
    text: str,
    phone_number_id: str,
):

    try:
        asyncio.run_coroutine_threadsafe(
            _send_text_message_async(
                user_phone=user_phone,
                text=text,
                phone_number_id=phone_number_id,
            ),
            _background_loop,
        )

    except Exception:
        logging.exception(
            "[WHATSAPP SEND ERROR]"
        )

async def _send_text_message_async(
    user_phone: str,
    text: str,
    phone_number_id: str,
):

    if not phone_number_id:
        logging.error(
            f"[WHATSAPP SEND BLOCKED] missing phone_number_id user={user_phone}"
        )
        return

    url = f"{WHATSAPP_API_BASE}/{phone_number_id}/messages"

    payload = {
        "messaging_product": "whatsapp",
        "to": user_phone,
        "type": "text",
        "text": {
            "body": text,
        },
    }

    token = _resolve_whatsapp_token(phone_number_id)

    if not token:
        logging.error(
            f"[WHATSAPP TOKEN RESOLUTION FAILED] phone_number_id={phone_number_id}"
        )
        return

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    try:
        async with _HTTP_SEMAPHORE:

            resp = await _async_client.post(
                url,
                json=payload,
                headers=headers,
            )

        if resp.status_code >= 400:
            logging.error(
                f"[WHATSAPP SEND FAILED] status={resp.status_code} body={resp.text}"
            )

    except Exception:
        logging.exception("[WHATSAPP SEND ERROR]")

# ============================================================
# LIST MESSAGE (LEGACY — GUARDED)
# ============================================================

def send_list_message(
    *,
    user_phone: str,
    header: str,
    body: str,
    button_text: str,
    sections: list,
    phone_number_id: str,
):

    try:
        asyncio.run_coroutine_threadsafe(
            _send_list_message_async(
                user_phone=user_phone,
                header=header,
                body=body,
                button_text=button_text,
                sections=sections,
                phone_number_id=phone_number_id,
            ),
            _background_loop,
        )

    except Exception:
        logging.exception(
            "[WHATSAPP LIST ERROR]"
        )


async def _send_list_message_async(
    *,
    user_phone: str,
    header: str,
    body: str,
    button_text: str,
    sections: list,
    phone_number_id: str,
):

    url = f"{WHATSAPP_API_BASE}/{phone_number_id}/messages"

    payload = {
        "messaging_product": "whatsapp",
        "to": user_phone,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "header": {
                "type": "text",
                "text": header,
            },
            "body": {
                "text": body,
            },
            "action": {
                "button": button_text,
                "sections": sections,
            },
        },
    }

    token = _resolve_whatsapp_token(phone_number_id)

    if not token:
        logging.error(
            f"[WHATSAPP TOKEN RESOLUTION FAILED] phone_number_id={phone_number_id}"
        )
        return

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


    try:
        async with _HTTP_SEMAPHORE:

            resp = await _async_client.post(
                url,
                json=payload,
                headers=headers,
            )

        if resp.status_code >= 400:
            logging.error(
                "[WHATSAPP LIST FAILED] status=%s body=%s",
                resp.status_code,
                resp.text,
            )
        else:
            logging.info(
                "[WHATSAPP LIST SENT] to=%s status=%s",
                user_phone,
                resp.status_code,
            )

    except Exception:
        logging.exception("[WHATSAPP LIST ERROR]")



# ============================================================
# IMAGE MESSAGE (LEGACY — GUARDED)
# ============================================================

def send_image_message(
    user_phone: str,
    image_url: str,
    caption: Optional[str] = None,
    phone_number_id: str = None,
):

    try:
        asyncio.run_coroutine_threadsafe(
            _send_image_message_async(
                user_phone=user_phone,
                image_url=image_url,
                caption=caption,
                phone_number_id=phone_number_id,
            ),
            _background_loop,
        )

    except Exception:
        logging.exception(
            "[WHATSAPP IMAGE ERROR]"
        )


async def _send_image_message_async(
    user_phone: str,
    image_url: str,
    caption: Optional[str],
    phone_number_id: str,
):

    if not phone_number_id:
        logging.error(
            f"[WHATSAPP IMAGE BLOCKED] missing phone_number_id user={user_phone}"
        )
        return

    url = f"{WHATSAPP_API_BASE}/{phone_number_id}/messages"

    payload = {
        "messaging_product": "whatsapp",
        "to": user_phone,
        "type": "image",
        "image": {
            "link": image_url,
        },
    }

    if caption:
        payload["image"]["caption"] = caption

    token = _resolve_whatsapp_token(phone_number_id)

    if not token:
        logging.error(
            f"[WHATSAPP TOKEN RESOLUTION FAILED] phone_number_id={phone_number_id}"
        )
        return

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    try:
        async with _HTTP_SEMAPHORE:

            resp = await _async_client.post(
                url,
                json=payload,
                headers=headers,
            )

        if resp.status_code >= 400:
            logging.error(
                f"[WHATSAPP IMAGE FAILED] status={resp.status_code} body={resp.text}"
            )

    except Exception:
        logging.exception("[WHATSAPP IMAGE ERROR]")

# ============================================================
# SHOPPING LIST CONFIRMATIONS (LEGACY)
# ============================================================

def send_added_to_shopping_list(
    user_phone: str,
    item_name: str,
    quantity: int,
    phone_number_id: str,
):
    if quantity > 1:
        msg = f"✅ Added {quantity} × {item_name} to your shopping list."
    else:
        msg = f"✅ {item_name} has been added to your shopping list."

    send_text_message(user_phone, msg, phone_number_id)


def send_removed_from_shopping_list(
    user_phone: str,
    item_name: str,
    phone_number_id: str,
):
    send_text_message(
        user_phone,
        f"🗑️ {item_name} has been removed from your shopping list.",
        phone_number_id,
    )


def send_quantity_reduced(
    user_phone: str,
    item_name: str,
    new_quantity: int,
    phone_number_id: str,
):
    send_text_message(
        user_phone,
        f"➖ {item_name} quantity reduced to {new_quantity}.",
        phone_number_id,
    )


# ============================================================
# SHOPPING LIST SUMMARY (LEGACY)
# ============================================================

def send_shopping_list_summary(
    user_phone: str,
    items: List[Dict],
    phone_number_id: str,
):
    if not items:
        send_text_message(user_phone, "🛒 Your shopping list is empty.", phone_number_id)
        return

    lines = ["🛒 *Your shopping list (expires in 72 hours):*"]

    for idx, item in enumerate(items, start=1):
        qty = item.get("quantity", 1)
        lines.append(f"{idx}. {item.get('item_name')} × {qty}")

    lines.append("\nType *menu* to choose another action.")
    send_text_message(user_phone, "\n".join(lines), phone_number_id)


# ============================================================
# SHARE SHOPPING LIST (LEGACY)
# ============================================================

def send_shared_shopping_list(
    *,
    from_phone: str,
    to_phone: str,
    items: List[Dict],
    phone_number_id: str,
):
    if not items:
        return

    lines = [f"🛒 Shopping list shared by {from_phone}:"]

    for idx, item in enumerate(items, start=1):
        qty = item.get("quantity", 1)
        lines.append(f"{idx}. {item.get('item_name')} × {qty}")

    send_text_message(to_phone, "\n".join(lines), phone_number_id)


# ============================================================
# MENU / UNKNOWN COMMAND HELPERS (LEGACY — RESTORED)
# ============================================================

def send_menu_message(user_phone: str, phone_number_id: str):
    send_text_message(
        user_phone,
        "Please choose an option from the menu.",
        phone_number_id,
    )


def send_unknown_command_message(user_phone: str, phone_number_id: str):
    send_text_message(
        user_phone,
        "Sorry, I didn't understand that. Type *menu* to continue.",
        phone_number_id,
    )
