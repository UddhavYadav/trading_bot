# Binance Futures Testnet Trading Bot

A clean, production-grade Python CLI application for placing orders on the **Binance USDT-M Futures Testnet**. Built with a layered architecture: raw API client → order logic → CLI interface.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Public package API
│   ├── client.py            # Binance REST API client (signing, HTTP, error handling)
│   ├── orders.py            # Order placement logic & result dataclass
│   ├── validators.py        # Input validation (symbol, side, type, qty, price)
│   └── logging_config.py   # Rotating file + console logging setup
├── cli.py                   # CLI entry point (argparse, interactive mode)
├── logs/
│   └── trading_bot.log      # Auto-created; sample log included
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Prerequisites

- Python 3.9+
- A Binance Futures Testnet account

### 2. Create a Testnet Account

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Sign up / log in with GitHub
3. Navigate to **API Management** and generate a new key pair
4. Copy your **API Key** and **Secret Key**

### 3. Install Dependencies

```bash
cd trading_bot
pip install -r requirements.txt
```

### 4. Set Environment Variables

```bash
# Linux / macOS
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"

# Windows (PowerShell)
$env:BINANCE_API_KEY="your_api_key_here"
$env:BINANCE_API_SECRET="your_api_secret_here"
```

> **Tip:** Add these to your `.bashrc` / `.zshrc` so they persist across sessions.

---

## How to Run

### MARKET Order

```bash
# BUY 0.001 BTC at market price
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# SELL 0.01 ETH at market price
python cli.py --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
```

### LIMIT Order

```bash
# SELL 0.001 BTC with a limit at $45,000
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 45000

# BUY 0.01 ETH with a limit at $2,500, IOC time-in-force
python cli.py --symbol ETHUSDT --side BUY --type LIMIT --quantity 0.01 --price 2500 --time-in-force IOC
```

### STOP_MARKET Order (bonus)

```bash
# BUY 0.001 BTC when price drops to $40,000
python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 40000
```

### Interactive Mode (bonus)

Guided menu-driven interface with confirmation prompts:

```bash
python cli.py --interactive
```

### Debug / Verbose Logging

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --log-level DEBUG
```

### Help

```bash
python cli.py --help
```

---

## CLI Reference

| Argument | Short | Required | Description |
|---|---|---|---|
| `--symbol` | `-s` | Yes | Trading pair, e.g. `BTCUSDT` |
| `--side` | | Yes | `BUY` or `SELL` |
| `--type` | `-t` | Yes | `MARKET`, `LIMIT`, or `STOP_MARKET` |
| `--quantity` | `-q` | Yes | Order size in base asset |
| `--price` | `-p` | LIMIT only | Limit price |
| `--stop-price` | | STOP_MARKET only | Trigger price |
| `--time-in-force` | `--tif` | No | `GTC` (default), `IOC`, `FOK` |
| `--interactive` | `-i` | No | Launch interactive menu |
| `--log-level` | | No | `DEBUG`, `INFO`, `WARNING`, `ERROR` |

---

## Output Example

```
────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol:   BTCUSDT
  Side:     BUY
  Type:     MARKET
  Quantity: 0.001

────────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  orderId:      4751823091
  symbol:       BTCUSDT
  side:         BUY
  type:         MARKET
  status:       FILLED
  avgPrice:     43521.70
  origQty:      0.001
  executedQty:  0.001

  ✓ Order placed successfully!
```

---

## Logging

All activity is logged to `logs/trading_bot.log` (rotating, max 5 × 5 MB files).

Each log entry includes: timestamp, log level, module name, and a structured message.

```
2025-01-15 10:23:41 | INFO     | trading_bot.orders  | Placing MARKET order | symbol=BTCUSDT | side=BUY | qty=0.001
2025-01-15 10:23:41 | DEBUG    | trading_bot.client  | REQUEST  | POST /fapi/v1/order | params={...}
2025-01-15 10:23:41 | DEBUG    | trading_bot.client  | RESPONSE | POST /fapi/v1/order | status=200 | body={...}
2025-01-15 10:23:41 | INFO     | trading_bot.orders  | MARKET order placed | orderId=4751823091 | status=FILLED
```

The `logs/` directory contains a sample log file demonstrating:
- A MARKET BUY (BTCUSDT, filled at $43,521.70)
- A LIMIT SELL (BTCUSDT, open at $45,000)
- A STOP_MARKET BUY (trigger at $40,000)
- A MARKET SELL (ETHUSDT, filled at $2,615.45)
- A validation error (LIMIT order without `--price`)

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing `--price` on LIMIT | Validation error before any API call |
| Invalid symbol characters | Validation error with guidance |
| Invalid side / order type | Validation error with valid options listed |
| Negative / zero quantity | Validation error |
| Binance API error (e.g. -2015) | `BinanceAPIError` with code + message logged and printed |
| Network timeout | `BinanceNetworkError` logged and printed |
| Missing env vars | Clear error message + export instructions |

---

## Assumptions

1. **USDT-M Testnet only.** The base URL is hardcoded to `https://testnet.binancefuture.com`. To target mainnet, change the `TESTNET_BASE_URL` constant in `bot/client.py`.
2. **No `.env` file loading.** Credentials are loaded from shell environment variables. If you prefer a `.env` file, install `python-dotenv` and add `from dotenv import load_dotenv; load_dotenv()` at the top of `cli.py`.
3. **Quantity precision.** The bot sends the quantity as-is. Binance enforces per-symbol step-size rules; if you hit a precision error (`-1111`), round your quantity to the symbol's `stepSize` (visible in `/fapi/v1/exchangeInfo`).
4. **Hedge mode not used.** Orders are placed in the default one-way position mode. If your testnet account is in hedge mode, pass `positionSide=LONG` or `positionSide=SHORT` in the API call.
5. **Only `requests` dependency.** No third-party Binance SDK — all communication is via raw REST calls with HMAC-SHA256 signing, making the code portable and transparent.

---

## Bonus Features Implemented

- **STOP_MARKET** order type (third order type beyond MARKET and LIMIT)
- **Interactive CLI** mode with menus, guided prompts, and confirmation step (`--interactive`)
- Account balance viewer and open orders viewer in interactive mode
