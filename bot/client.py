"""
Binance Futures Testnet REST API client.

Handles request signing (HMAC-SHA256), HTTP communication,
rate-limit awareness, and structured error reporting.
All raw API interactions live here — no business logic.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

from .logging_config import get_logger

logger = get_logger("client")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class BinanceNetworkError(Exception):
    """Raised when a network-level failure occurs (timeout, connection error)."""


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures Testnet REST API.

    Responsibilities:
    - Sign every private request with HMAC-SHA256.
    - Log all outgoing requests and incoming responses.
    - Convert HTTP / API errors into typed exceptions.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must be non-empty strings.")

        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )

        logger.info(
            "BinanceFuturesClient initialised | base_url=%s", self._base_url
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _timestamp(self) -> int:
        """Return current UTC time in milliseconds."""
        return int(time.time() * 1000)

    def _sign(self, params: Dict[str, Any]) -> str:
        """Generate HMAC-SHA256 signature for the given parameter dict."""
        query = urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute an HTTP request and return the parsed JSON response.

        Args:
            method:   HTTP verb (GET, POST, DELETE).
            endpoint: API path, e.g. '/fapi/v1/order'.
            params:   Query / body parameters.
            signed:   Whether to add timestamp + signature.

        Returns:
            Parsed JSON response dict.

        Raises:
            BinanceAPIError:     API returned a non-2xx or error payload.
            BinanceNetworkError: Network/timeout failure.
        """
        params = params or {}

        if signed:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        url = f"{self._base_url}{endpoint}"
        log_params = {k: v for k, v in params.items() if k != "signature"}

        logger.debug(
            "REQUEST  | %s %s | params=%s", method.upper(), endpoint, log_params
        )

        try:
            if method.upper() == "GET":
                response = self._session.get(
                    url, params=params, timeout=self._timeout
                )
            elif method.upper() == "POST":
                response = self._session.post(
                    url, data=params, timeout=self._timeout
                )
            elif method.upper() == "DELETE":
                response = self._session.delete(
                    url, params=params, timeout=self._timeout
                )
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

        except requests.exceptions.Timeout as exc:
            logger.error("TIMEOUT  | %s %s | %s", method.upper(), endpoint, exc)
            raise BinanceNetworkError(
                f"Request timed out after {self._timeout}s: {endpoint}"
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("CONN_ERR | %s %s | %s", method.upper(), endpoint, exc)
            raise BinanceNetworkError(
                f"Connection error for {endpoint}: {exc}"
            ) from exc

        logger.debug(
            "RESPONSE | %s %s | status=%s | body=%s",
            method.upper(),
            endpoint,
            response.status_code,
            response.text[:500],  # truncate large responses in log
        )

        try:
            data = response.json()
        except ValueError:
            logger.error("Invalid JSON response: %s", response.text[:200])
            raise BinanceAPIError(-1, f"Non-JSON response: {response.text[:200]}")

        # Binance signals errors via a 'code' field (negative integer) even on 200
        if isinstance(data, dict) and "code" in data and int(data["code"]) < 0:
            code = int(data["code"])
            msg = data.get("msg", "Unknown error")
            logger.error("API_ERROR | code=%s | msg=%s", code, msg)
            raise BinanceAPIError(code, msg)

        if not response.ok:
            logger.error(
                "HTTP_ERROR | status=%s | body=%s",
                response.status_code,
                response.text[:200],
            )
            raise BinanceAPIError(
                response.status_code,
                f"HTTP {response.status_code}: {response.text[:200]}",
            )

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> Dict[str, Any]:
        """Fetch server time (useful for clock skew diagnostics)."""
        return self._request("GET", "/fapi/v1/time")

    def get_exchange_info(self) -> Dict[str, Any]:
        """Fetch exchange trading rules and symbol information."""
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> Dict[str, Any]:
        """Fetch account information including balances."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(self, **order_params) -> Dict[str, Any]:
        """
        Place a new futures order.

        Keyword args map directly to Binance API parameters:
            symbol, side, type, quantity, price, stopPrice,
            timeInForce, reduceOnly, newClientOrderId, etc.

        Returns:
            Order response dict from Binance.
        """
        return self._request("POST", "/fapi/v1/order", params=order_params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query the status of an existing order."""
        return self._request(
            "GET",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order."""
        return self._request(
            "DELETE",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def get_open_orders(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Return all open orders, optionally filtered by symbol."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)
