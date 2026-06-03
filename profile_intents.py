from backend.services.worker.public_profile_endpoint import (
    get_worker_public_profile_endpoint,
)


def handle_profile_intent(supermarket_code: str, english_text: str):
    """
    Map simple English intents to public profile fields.
    Returns:
    - str response
    - dict directive (for image send)
    - None if not a profile intent
    """

    t = (english_text or "").lower()

    profile = get_worker_public_profile_endpoint(supermarket_code)
    if not profile:
        return "Store information is currently unavailable."

    # LOCATION / ADDRESS
    if any(k in t for k in ("location", "address", "where", "find")):
        parts = [profile.get("location"), profile.get("address")]
        return " • ".join([p for p in parts if p]) or "Location not available."

    # OPENING HOURS
    if any(k in t for k in ("hours", "open", "opening", "close")):
        return profile.get("opening_hours") or "Opening hours not available."

    # DELIVERY
    if "delivery" in t:
        return (
            f"Delivery: {profile.get('delivery')}"
            if profile.get("delivery")
            else "Delivery info not available."
        )

    # CONTACT / PHONE / EMAIL
    if any(k in t for k in ("contact", "phone", "call", "email", "inquiry")):
        lines = []
        if profile.get("contact_phone"):
            lines.append(f"Phone: {profile['contact_phone']}")
        if profile.get("inquiry_email"):
            lines.append(f"Email: {profile['inquiry_email']}")
        return "\n".join(lines) if lines else "Contact details not available."

    # MANAGER
    if any(k in t for k in ("manager", "owner")):
        return profile.get("manager_name") or "Manager details not available."

    # STORE IMAGE
    if any(k in t for k in ("image", "picture", "photo", "store image")):
        img = profile.get("store_image")
        if img:
            return {
                "_send_image": True,
                "url": img,
                "caption": profile.get("name"),
            }
        return "Store image is not available."

    # ABOUT / STORE INFO
    if any(k in t for k in ("about", "info", "store")):
        return (
            f"{profile.get('name')}\n"
            f"Category: {profile.get('store_category')}\n"
            f"Hours: {profile.get('opening_hours')}\n"
            f"Location: {profile.get('location')}"
        )

    return None
