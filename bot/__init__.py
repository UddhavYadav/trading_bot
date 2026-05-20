"""
trading_bot.bot — core library package.

Exposes the public API so callers can simply do:
    from bot import BinanceFuturesClient, place_order
"""

from .client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from .orders import place_order, OrderResult
from .validators import validate_order_params
from .logging_config import setup_logging, get_logger

__all__ = [
    "BinanceFuturesClient",
    "BinanceAPIError",
    "BinanceNetworkError",
    "place_order",
    "OrderResult",
    "validate_order_params",
    "setup_logging",
    "get_logger",
]
