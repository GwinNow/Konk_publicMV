import logging
import requests

WHATSAPP_SERVICE_URL = "http://127.0.0.1:9000"


def send_text_message(
    user_phone,
    text,
    phone_number_id,
):
    try:

        requests.post(
            f"{WHATSAPP_SERVICE_URL}/send-text",
            json={
                "user_phone": user_phone,
                "text": text,
                "phone_number_id": phone_number_id,
            },
            timeout=1,
        )

    except Exception:
        logging.exception(
            "[WHATSAPP GATEWAY ERROR]"
        )


def send_list_message(
    *,
    user_phone,
    header,
    body,
    button_text,
    sections,
    phone_number_id,
):
    try:

        requests.post(
            f"{WHATSAPP_SERVICE_URL}/send-list",
            json={
                "user_phone": user_phone,
                "header": header,
                "body": body,
                "button_text": button_text,
                "sections": sections,
                "phone_number_id": phone_number_id,
            },
            timeout=1,
        )

    except Exception:
        logging.exception(
            "[WHATSAPP GATEWAY ERROR]"
        )

def send_image_message(
    user_phone,
    image_url,
    caption,
    phone_number_id,
):
    try:

        requests.post(
            f"{WHATSAPP_SERVICE_URL}/send-image",
            json={
                "user_phone": user_phone,
                "image_url": image_url,
                "caption": caption,
                "phone_number_id": phone_number_id,
            },
            timeout=1,
        )

    except Exception:
        logging.exception(
            "[WHATSAPP GATEWAY ERROR]"
        )