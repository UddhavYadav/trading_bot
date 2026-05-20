#!/usr/bin/env python3
"""
cli.py — CLI entry point for the Binance Futures Trading Bot.

Usage examples:
    # Market BUY
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

    # Limit SELL
    python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500

    # Stop-Market BUY (bonus)
    python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 70000

    # Interactive mode (menus + prompts)
    python cli.py --interactive

    # Verbose / debug output
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --log-level DEBUG
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
from typing import Optional

from bot import (
    BinanceFuturesClient,
    BinanceAPIError,
    BinanceNetworkError,
    place_order,
    setup_logging,
    get_logger,
)
from bot.validators import validate_order_params, VALID_SIDES, VALID_ORDER_TYPES

# ---------------------------------------------------------------------------
# Colour helpers (gracefully degrades on Windows / no-tty)
# ---------------------------------------------------------------------------

_USE_COLOR = sys.stdout.isatty() and os.name != "nt"

GREEN = "\033[92m" if _USE_COLOR else ""
RED = "\033[91m" if _USE_COLOR else ""
YELLOW = "\033[93m" if _USE_COLOR else ""
CYAN = "\033[96m" if _USE_COLOR else ""
BOLD = "\033[1m" if _USE_COLOR else ""
RESET = "\033[0m" if _USE_COLOR else ""


def _c(text: str, *codes: str) -> str:
    return "".join(codes) + text + RESET


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

SEPARATOR = "─" * 60


def print_section(title: str) -> None:
    print(f"\n{_c(SEPARATOR, CYAN)}")
    print(f"  {_c(title, BOLD, CYAN)}")
    print(_c(SEPARATOR, CYAN))


def print_kv(key: str, value: object, indent: int = 2) -> None:
    pad = " " * indent
    print(f"{pad}{_c(key + ':', BOLD)} {value}")


def print_order_request(params: dict) -> None:
    print_section("ORDER REQUEST SUMMARY")
    for k, v in params.items():
        if v is not None:
            print_kv(k, v)


def print_order_result(result) -> None:
    if result.success:
        print_section("ORDER RESPONSE")
        d = result.to_display_dict()
        for k, v in d.items():
            if k != "success" and v is not None:
                print_kv(k, v)
        print(f"\n  {_c('✓ Order placed successfully!', BOLD, GREEN)}\n")
    else:
        print_section("ORDER FAILED")
        print(f"  {_c('✗ ' + (result.error_message or 'Unknown error'), RED)}\n")


# ---------------------------------------------------------------------------
# Credentials
# ---------------------------------------------------------------------------

def load_credentials() -> tuple[str, str]:
    """
    Load API credentials from environment variables.
    BINANCE_API_KEY and BINANCE_API_SECRET must be set.
    """
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not api_key:
        print(_c("Error: BINANCE_API_KEY environment variable is not set.", RED))
        print("  Set it with:  export BINANCE_API_KEY='your_key_here'")
        sys.exit(1)
    if not api_secret:
        print(_c("Error: BINANCE_API_SECRET environment variable is not set.", RED))
        print("  Set it with:  export BINANCE_API_SECRET='your_secret_here'")
        sys.exit(1)

    return api_key, api_secret


# ---------------------------------------------------------------------------
# Interactive mode
# ---------------------------------------------------------------------------

def _prompt(prompt_text: str, choices: Optional[list] = None, default: str = "") -> str:
    """Prompt the user for input with optional choices and default value."""
    if choices:
        formatted = "/".join(choices)
        full_prompt = f"  {prompt_text} [{formatted}]"
        if default:
            full_prompt += f" (default: {default})"
        full_prompt += ": "
    else:
        full_prompt = f"  {prompt_text}"
        if default:
            full_prompt += f" (default: {default})"
        full_prompt += ": "

    while True:
        value = input(_c(full_prompt, CYAN)).strip() or default
        if choices and value.upper() not in [c.upper() for c in choices]:
            print(_c(f"  Invalid choice. Please enter one of: {', '.join(choices)}", YELLOW))
            continue
        return value


def interactive_mode(client: BinanceFuturesClient, logger) -> None:
    """Enhanced interactive CLI with menus and guided prompts."""
    print(f"\n{_c('=' * 60, BOLD, CYAN)}")
    print(f"  {_c('Binance Futures Testnet — Interactive Trading Bot', BOLD, CYAN)}")
    print(f"{_c('=' * 60, BOLD, CYAN)}\n")

    while True:
        print(f"\n{_c('MAIN MENU', BOLD)}")
        print("  1. Place an order")
        print("  2. View account balance")
        print("  3. View open orders")
        print("  4. Exit")
        choice = _prompt("Select option", ["1", "2", "3", "4"])

        if choice == "1":
            _interactive_place_order(client, logger)
        elif choice == "2":
            _show_account_balance(client)
        elif choice == "3":
            _show_open_orders(client)
        elif choice == "4":
            print(_c("\nGoodbye!\n", CYAN))
            break


def _interactive_place_order(client: BinanceFuturesClient, logger) -> None:
    print_section("PLACE ORDER")

    symbol = _prompt("Symbol (e.g. BTCUSDT)", default="BTCUSDT").upper()
    side = _prompt("Side", choices=["BUY", "SELL"]).upper()
    order_type = _prompt("Order type", choices=["MARKET", "LIMIT", "STOP_MARKET"]).upper()
    quantity = _prompt("Quantity (base asset units)")

    price = None
    stop_price = None
    time_in_force = "GTC"

    if order_type == "LIMIT":
        price = _prompt("Limit price")
        time_in_force = _prompt("Time in force", choices=["GTC", "IOC", "FOK"], default="GTC").upper()

    if order_type == "STOP_MARKET":
        stop_price = _prompt("Stop price (trigger)")

    # Validate before showing request summary
    try:
        params = validate_order_params(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValueError as e:
        print(_c(f"\n  Validation error: {e}", RED))
        return

    print_order_request(
        {
            "Symbol": params["symbol"],
            "Side": params["side"],
            "Type": params["order_type"],
            "Quantity": params["quantity"],
            "Price": params.get("price"),
            "Stop Price": params.get("stop_price"),
            "Time in Force": time_in_force if order_type == "LIMIT" else None,
        }
    )

    confirm = _prompt("Confirm and place order?", choices=["Y", "N"], default="N").upper()
    if confirm != "Y":
        print(_c("  Order cancelled.", YELLOW))
        return

    _execute_and_print(
        client=client,
        symbol=params["symbol"],
        side=params["side"],
        order_type=params["order_type"],
        quantity=params["quantity"],
        price=params.get("price"),
        stop_price=params.get("stop_price"),
        time_in_force=time_in_force,
        logger=logger,
    )


def _show_account_balance(client: BinanceFuturesClient) -> None:
    print_section("ACCOUNT BALANCE")
    try:
        account = client.get_account()
        assets = [a for a in account.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        if not assets:
            print("  No funded assets found.")
        for asset in assets:
            print_kv(asset["asset"], f"wallet={asset['walletBalance']}  available={asset['availableBalance']}")
    except (BinanceAPIError, BinanceNetworkError) as e:
        print(_c(f"  Error fetching account: {e}", RED))


def _show_open_orders(client: BinanceFuturesClient) -> None:
    print_section("OPEN ORDERS")
    symbol = _prompt("Filter by symbol (leave blank for all)", default="").upper() or None
    try:
        orders = client.get_open_orders(symbol=symbol)
        if not orders:
            print("  No open orders.")
        else:
            for o in orders:
                print(
                    f"  [{o.get('orderId')}] {o.get('symbol')} {o.get('side')} "
                    f"{o.get('type')} qty={o.get('origQty')} price={o.get('price')} "
                    f"status={o.get('status')}"
                )
    except (BinanceAPIError, BinanceNetworkError) as e:
        print(_c(f"  Error fetching open orders: {e}", RED))


# ---------------------------------------------------------------------------
# Core execution helper
# ---------------------------------------------------------------------------

def _execute_and_print(
    client, symbol, side, order_type, quantity, price, stop_price, time_in_force, logger
) -> None:
    try:
        result = place_order(
            client=client,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
            time_in_force=time_in_force,
        )
    except ValueError as e:
        logger.error("Validation error: %s", e)
        print(_c(f"\n  Validation error: {e}\n", RED))
        return
    except BinanceAPIError as e:
        logger.error("API error: code=%s msg=%s", e.code, e.message)
        print(_c(f"\n  API Error [{e.code}]: {e.message}\n", RED))
        return
    except BinanceNetworkError as e:
        logger.error("Network error: %s", e)
        print(_c(f"\n  Network Error: {e}\n", RED))
        return
    except Exception as e:
        logger.exception("Unexpected error placing order")
        print(_c(f"\n  Unexpected error: {e}\n", RED))
        return

    print_order_result(result)


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent(
            """\
            Binance Futures Testnet Trading Bot
            ────────────────────────────────────
            Place MARKET, LIMIT, or STOP_MARKET orders on the USDT-M testnet.

            Credentials are read from environment variables:
              BINANCE_API_KEY
              BINANCE_API_SECRET
            """
        ),
        epilog=textwrap.dedent(
            """\
            Examples:
              python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
              python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500
              python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 70000
              python cli.py --interactive
            """
        ),
    )

    parser.add_argument(
        "--symbol", "-s",
        help="Trading pair symbol, e.g. BTCUSDT",
    )
    parser.add_argument(
        "--side",
        choices=["BUY", "SELL", "buy", "sell"],
        help="Order side",
    )
    parser.add_argument(
        "--type", "-t", dest="order_type",
        choices=["MARKET", "LIMIT", "STOP_MARKET", "market", "limit", "stop_market"],
        help="Order type",
    )
    parser.add_argument(
        "--quantity", "-q",
        type=float,
        help="Order quantity (base asset)",
    )
    parser.add_argument(
        "--price", "-p",
        type=float,
        default=None,
        help="Limit price (required for LIMIT orders)",
    )
    parser.add_argument(
        "--stop-price",
        type=float,
        default=None,
        dest="stop_price",
        help="Stop trigger price (required for STOP_MARKET)",
    )
    parser.add_argument(
        "--time-in-force", "--tif",
        choices=["GTC", "IOC", "FOK"],
        default="GTC",
        dest="time_in_force",
        help="Time in force for LIMIT orders (default: GTC)",
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="Launch interactive menu-driven mode",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        dest="log_level",
        help="Console log verbosity (default: INFO)",
    )

    return parser


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Initialise logging
    logger = setup_logging(log_level=args.log_level)
    log = get_logger("cli")

    log.info("Trading bot started | log_level=%s", args.log_level)

    # Load credentials
    api_key, api_secret = load_credentials()

    # Build client
    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    except ValueError as e:
        print(_c(f"Error initialising client: {e}", RED))
        sys.exit(1)

    # ── Interactive mode ────────────────────────────────────────────────────
    if args.interactive:
        interactive_mode(client, log)
        sys.exit(0)

    # ── Single-command mode ─────────────────────────────────────────────────
    required = ["symbol", "side", "order_type", "quantity"]
    missing = [r for r in required if getattr(args, r, None) is None]
    if missing:
        print(_c(f"\n  Missing required arguments: {', '.join('--' + m.replace('_', '-') for m in missing)}", RED))
        print("  Use --help for usage information or --interactive for guided input.\n")
        sys.exit(1)

    # Validate inputs early so user gets a clear error before any API call
    try:
        params = validate_order_params(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValueError as e:
        log.error("Input validation failed: %s", e)
        print(_c(f"\n  Validation error: {e}\n", RED))
        sys.exit(1)

    # Print summary before placing
    print_order_request(
        {
            "Symbol": params["symbol"],
            "Side": params["side"],
            "Type": params["order_type"],
            "Quantity": params["quantity"],
            "Price": params.get("price"),
            "Stop Price": params.get("stop_price"),
            "Time in Force": args.time_in_force if params["order_type"] == "LIMIT" else None,
        }
    )

    # Place the order
    _execute_and_print(
        client=client,
        symbol=params["symbol"],
        side=params["side"],
        order_type=params["order_type"],
        quantity=params["quantity"],
        price=params.get("price"),
        stop_price=params.get("stop_price"),
        time_in_force=args.time_in_force,
        logger=log,
    )


if __name__ == "__main__":
    main()
