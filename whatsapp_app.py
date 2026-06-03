from fastapi import FastAPI
from pydantic import BaseModel

from backend.services.worker.whatsapp import (
    send_text_message,
    send_list_message,
    send_image_message,
)

app = FastAPI()


class TextPayload(BaseModel):
    user_phone: str
    text: str
    phone_number_id: str


class ListPayload(BaseModel):
    user_phone: str
    header: str
    body: str
    button_text: str
    sections: list
    phone_number_id: str

class ImagePayload(BaseModel):
    user_phone: str
    image_url: str
    caption: str = None
    phone_number_id: str


@app.post("/send-text")
def send_text(payload: TextPayload):

    send_text_message(
        user_phone=payload.user_phone,
        text=payload.text,
        phone_number_id=payload.phone_number_id,
    )

    return {"ok": True}


@app.post("/send-list")
def send_list(payload: ListPayload):

    send_list_message(
        user_phone=payload.user_phone,
        header=payload.header,
        body=payload.body,
        button_text=payload.button_text,
        sections=payload.sections,
        phone_number_id=payload.phone_number_id,
    )

    return {"ok": True}

@app.post("/send-image")
def send_image(payload: ImagePayload):

    send_image_message(
        user_phone=payload.user_phone,
        image_url=payload.image_url,
        caption=payload.caption,
        phone_number_id=payload.phone_number_id,
    )

    return {"ok": True}


@app.get("/health")
def health():
    return {"status": "ok"}