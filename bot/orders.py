"""
Order placement logic for Binance Futures Testnet.

This module sits between the CLI layer and the raw API client.
It translates validated user parameters into correctly-structured
Binance API calls and returns clean, typed result objects.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient
from .logging_config import get_logger
from .validators import validate_order_params

logger = get_logger("orders")

# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass
class OrderResult:
    """Structured representation of a completed order response."""

    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    price: Optional[str] = None
    avg_price: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    time_in_force: Optional[str] = None
    raw_response: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None

    def to_display_dict(self) -> Dict[str, Any]:
        """Return a clean dict for pretty-printing to the user."""
        if not self.success:
            return {"success": False, "error": self.error_message}
        return {
            "success": True,
            "orderId": self.order_id,
            "clientOrderId": self.client_order_id,
            "symbol": self.symbol,
            "side": self.side,
            "type": self.order_type,
            "status": self.status,
            "price": self.price,
            "avgPrice": self.avg_price,
            "origQty": self.orig_qty,
            "executedQty": self.executed_qty,
            "timeInForce": self.time_in_force,
        }


def _parse_order_response(raw: Dict[str, Any]) -> OrderResult:
    """Map the raw Binance API response to an OrderResult."""
    return OrderResult(
        success=True,
        order_id=raw.get("orderId"),
        client_order_id=raw.get("clientOrderId"),
        symbol=raw.get("symbol"),
        side=raw.get("side"),
        order_type=raw.get("type"),
        status=raw.get("status"),
        price=raw.get("price"),
        avg_price=raw.get("avgPrice"),
        orig_qty=raw.get("origQty"),
        executed_qty=raw.get("executedQty"),
        time_in_force=raw.get("timeInForce"),
        raw_response=raw,
    )


# ---------------------------------------------------------------------------
# Order placement functions
# ---------------------------------------------------------------------------


def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: float,
) -> OrderResult:
    """
    Place a MARKET order on Binance Futures.

    Args:
        client:   Initialised BinanceFuturesClient.
        symbol:   Trading pair, e.g. 'BTCUSDT'.
        side:     'BUY' or 'SELL'.
        quantity: Order size in base asset units.

    Returns:
        OrderResult with success/failure details.
    """
    params = validate_order_params(
        symbol=symbol,
        side=side,
        order_type="MARKET",
        quantity=quantity,
    )

    api_params = {
        "symbol": params["symbol"],
        "side": params["side"],
        "type": "MARKET",
        "quantity": params["quantity"],
    }

    logger.info(
        "Placing MARKET order | symbol=%s | side=%s | qty=%s",
        params["symbol"],
        params["side"],
        params["quantity"],
    )

    raw = client.place_order(**api_params)
    result = _parse_order_response(raw)

    logger.info(
        "MARKET order placed | orderId=%s | status=%s | executedQty=%s | avgPrice=%s",
        result.order_id,
        result.status,
        result.executed_qty,
        result.avg_price,
    )
    return result


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Place a LIMIT order on Binance Futures.

    Args:
        client:        Initialised BinanceFuturesClient.
        symbol:        Trading pair, e.g. 'BTCUSDT'.
        side:          'BUY' or 'SELL'.
        quantity:      Order size in base asset units.
        price:         Limit price.
        time_in_force: 'GTC' (default), 'IOC', or 'FOK'.

    Returns:
        OrderResult with success/failure details.
    """
    params = validate_order_params(
        symbol=symbol,
        side=side,
        order_type="LIMIT",
        quantity=quantity,
        price=price,
    )

    api_params = {
        "symbol": params["symbol"],
        "side": params["side"],
        "type": "LIMIT",
        "quantity": params["quantity"],
        "price": params["price"],
        "timeInForce": time_in_force,
    }

    logger.info(
        "Placing LIMIT order | symbol=%s | side=%s | qty=%s | price=%s | tif=%s",
        params["symbol"],
        params["side"],
        params["quantity"],
        params["price"],
        time_in_force,
    )

    raw = client.place_order(**api_params)
    result = _parse_order_response(raw)

    logger.info(
        "LIMIT order placed | orderId=%s | status=%s | price=%s | executedQty=%s",
        result.order_id,
        result.status,
        result.price,
        result.executed_qty,
    )
    return result


def place_stop_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: float,
    stop_price: float,
) -> OrderResult:
    """
    Place a STOP_MARKET order on Binance Futures (bonus order type).

    A stop-market order becomes a market order once the stop price is reached.

    Args:
        client:     Initialised BinanceFuturesClient.
        symbol:     Trading pair.
        side:       'BUY' or 'SELL'.
        quantity:   Order size.
        stop_price: Trigger price.

    Returns:
        OrderResult with success/failure details.
    """
    params = validate_order_params(
        symbol=symbol,
        side=side,
        order_type="STOP_MARKET",
        quantity=quantity,
        stop_price=stop_price,
    )

    api_params = {
        "symbol": params["symbol"],
        "side": params["side"],
        "type": "STOP_MARKET",
        "quantity": params["quantity"],
        "stopPrice": params["stop_price"],
    }

    logger.info(
        "Placing STOP_MARKET order | symbol=%s | side=%s | qty=%s | stopPrice=%s",
        params["symbol"],
        params["side"],
        params["quantity"],
        params["stop_price"],
    )

    raw = client.place_order(**api_params)
    result = _parse_order_response(raw)

    logger.info(
        "STOP_MARKET order placed | orderId=%s | status=%s",
        result.order_id,
        result.status,
    )
    return result


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

ORDER_DISPATCH = {
    "MARKET": place_market_order,
    "LIMIT": place_limit_order,
    "STOP_MARKET": place_stop_market_order,
}


def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Unified order entry point — dispatches to the correct order function.

    Args:
        client:        Initialised BinanceFuturesClient.
        symbol:        Trading pair.
        side:          'BUY' or 'SELL'.
        order_type:    'MARKET', 'LIMIT', or 'STOP_MARKET'.
        quantity:      Order size.
        price:         Required for LIMIT orders.
        stop_price:    Required for STOP_MARKET orders.
        time_in_force: For LIMIT orders ('GTC', 'IOC', 'FOK').

    Returns:
        OrderResult.

    Raises:
        ValueError: For unknown order type.
    """
    order_type = order_type.strip().upper()

    if order_type not in ORDER_DISPATCH:
        raise ValueError(
            f"Unsupported order type '{order_type}'. "
            f"Supported: {', '.join(sorted(ORDER_DISPATCH))}."
        )

    kwargs: Dict[str, Any] = {
        "client": client,
        "symbol": symbol,
        "side": side,
        "quantity": quantity,
    }

    if order_type == "LIMIT":
        kwargs["price"] = price
        kwargs["time_in_force"] = time_in_force

    if order_type == "STOP_MARKET":
        kwargs["stop_price"] = stop_price

    return ORDER_DISPATCH[order_type](**kwargs)
