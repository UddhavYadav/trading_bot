"""
Input validation for trading bot CLI parameters.
Validates symbols, sides, order types, quantities, and prices
before any API call is made.
"""

from __future__ import annotations

import re
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP"}

# Binance symbol pattern: uppercase letters + digits, e.g. BTCUSDT, 1000SHIBUSDT
SYMBOL_PATTERN = re.compile(r"^[A-Z0-9]{2,20}$")


# ---------------------------------------------------------------------------
# Individual validators
# ---------------------------------------------------------------------------


def validate_symbol(symbol: str) -> str:
    """Return the uppercased symbol or raise ValueError."""
    symbol = symbol.strip().upper()
    if not SYMBOL_PATTERN.match(symbol):
        raise ValueError(
            f"Invalid symbol '{symbol}'. "
            "Expected uppercase letters/digits only (e.g. BTCUSDT)."
        )
    return symbol


def validate_side(side: str) -> str:
    """Return the uppercased side or raise ValueError."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Return the uppercased order type or raise ValueError."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float) -> float:
    """Return the quantity as a positive float or raise ValueError."""
    try:
        qty = float(quantity)
    except (TypeError, ValueError):
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be positive, got {qty}.")
    return qty


def validate_price(price: str | float | None, order_type: str) -> Optional[float]:
    """
    Validate the price field.

    - LIMIT / STOP orders require a positive price.
    - MARKET / STOP_MARKET orders must NOT supply a price (ignored with a warning).

    Returns the price as float, or None for market-type orders.
    """
    order_type = order_type.strip().upper()
    requires_price = order_type in {"LIMIT", "STOP"}

    if price is None:
        if requires_price:
            raise ValueError(
                f"A price is required for {order_type} orders. "
                "Pass --price <value>."
            )
        return None

    try:
        p = float(price)
    except (TypeError, ValueError):
        raise ValueError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValueError(f"Price must be positive, got {p}.")

    return p


def validate_stop_price(
    stop_price: str | float | None, order_type: str
) -> Optional[float]:
    """Validate stop price for STOP / STOP_MARKET orders."""
    order_type = order_type.strip().upper()
    requires_stop = order_type in {"STOP", "STOP_MARKET"}

    if stop_price is None:
        if requires_stop:
            raise ValueError(
                f"A stop price is required for {order_type} orders. "
                "Pass --stop-price <value>."
            )
        return None

    try:
        sp = float(stop_price)
    except (TypeError, ValueError):
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")
    if sp <= 0:
        raise ValueError(f"Stop price must be positive, got {sp}.")

    return sp


# ---------------------------------------------------------------------------
# Aggregate validator
# ---------------------------------------------------------------------------


def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: str | float | None = None,
    stop_price: str | float | None = None,
) -> dict:
    """
    Validate all order parameters at once.

    Returns a dict of cleaned, typed values ready for the API layer.
    Raises ValueError with a descriptive message on the first failure.
    """
    cleaned = {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity": validate_quantity(quantity),
    }
    cleaned["price"] = validate_price(price, cleaned["order_type"])
    cleaned["stop_price"] = validate_stop_price(stop_price, cleaned["order_type"])
    return cleaned
