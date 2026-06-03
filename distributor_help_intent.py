# backend/services/worker/distributor_help_intent.py
"""
Distributor / Inventory UI help and menu content.

This file contains **ONLY static help text and builders**.
- No routing
- No WhatsApp transport
- No KV
- No database access

Used by distributor_message_handler.
"""

from typing import List


# ============================================================
# MAIN MENU
# ============================================================

def build_main_menu(manufacturer_name: str) -> str:
    return (
        f"You are viewing: {manufacturer_name}\n\n"
        "Choose what to search:\n"
        "1️⃣ Distributors\n"
        "2️⃣ Inventory\n\n"
        "Type one of the following:\n"
        "distributor help\n"
        "inventory help"
    )


# ============================================================
# DISTRIBUTOR HELP
# ============================================================

def build_distributor_help() -> str:
    return (
        "📦 Distributor Search\n\n"
        "You can search distributors using the following fields:\n"
        "• Distributor Code\n"
        "• Distributor Name\n"
        "• Country\n"
        "• State / Province\n"
        "• City\n"
        "• Status\n\n"
        "Examples:\n"
        "distributor city:ketu\n"
        "distributor country:nigeria status:active\n"
    )


# ============================================================
# INVENTORY HELP
# ============================================================

def build_inventory_help() -> str:
    return (
        "📊 Inventory Search\n\n"
        "You can search inventory using the following fields:\n"
        "• Product Name\n"
        "• Available Quantity\n"
        "• Manufacturer Price\n"
        "• Distributor Price\n"
        "• Retail Price\n"
        "• Currency\n"
        "• Status\n\n"
        "Examples:\n"
        "inventory product:rice\n"
        "inventory retail_price:<500 currency:NGN\n"
    )


# ============================================================
# EMPTY / FALLBACK
# ============================================================

def build_unknown_command_help() -> str:
    return (
        "Command not recognized.\n\n"
        "Type:\n"
        "• help — to see the menu\n"
        "• distributor help\n"
        "• inventory help"
    )


# ============================================================
# PAGINATION HELP
# ============================================================

def build_pagination_help() -> str:
    return (
        "To see more results, reply with:\n"
        "next"
    )
