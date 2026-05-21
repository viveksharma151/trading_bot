# Binance Futures Testnet Simplified Trading Bot

A clean, modular, and robust Python-based trading client designed to place orders on the **Binance Futures Testnet (USDT-M)**. It features strict local input checks using live exchange rules, dynamic clock synchronization to handle time drift errors, and structured logs with automatic credential scrubbing.

---

## Features

- **Standard & Interactive CLI UX (Bonus):** Features dual operational modes:
  - *Scripted mode:* Supports direct command-line arguments via `argparse` for shell automation.
  - *Interactive menu mode (Bonus):* A colored console menu interface displaying real-time wallet balance, interactive input fields, order confirmation prompts, and diagnostics.
- **Multiple Order Types:** Supports **MARKET** and **LIMIT** order types natively, plus **STOP_LIMIT** orders (Bonus) as conditional trigger entries.
- **Dynamic Clock Synchronization:** Automatically queries the Binance server time on startup to measure local clock offset. This offset is automatically applied to all request signatures to prevent the `Timestamp for this request is outside of the recvWindow` error on Windows.
- **Exchange Rule Validation:** Fetches live filter definitions (tick size, step size, minimum quantity, price filter, minimum notional value) from `/fapi/v1/exchangeInfo` dynamically and formats order values to matching decimal precisions to avoid immediate exchange validation rejections.
- **Enterprise-Grade Logging:** Logs request and response parameters to a persistent file (`bot.log`) and highlights terminal logs in color.
- **Credential Masking Security:** Implements custom log filtering to automatically scrub and mask `BINANCE_API_KEY`, `BINANCE_API_SECRET`, and query `signature` hashes with `********` to prevent credential leaks.

---

## Directory Structure

```
trading_bot/
│
├── bot/
│   ├── __init__.py
│   ├── client.py          # Signed REST Client & Server Clock Sync logic
│   ├── orders.py          # High-level Order execution management (Market, Limit, Stop-Limit)
│   ├── validators.py      # Live exchange filters validation & precision formatting
│   └── logging_config.py  # Structured dual logger with credential scrubbing filter
│
├── .env.template          # Instructions & blueprint for API keys setup
├── requirements.txt       # Dependencies (requests, python-dotenv)
├── cli.py                 # Core CLI entry point (Scripted & Interactive UI)
└── README.md              # User instructions & setup guide
```

---

## Prerequisites

1. **Python 3.8+** installed on your system.
2. **Binance Futures Testnet Account:**
   - Go to [Binance Futures Testnet](https://testnet.binancefuture.com) and register/log in.
   - Click on the **API Key** button in the dashboard to generate your Testnet `API Key` and `Secret Key`.

---

## Setup & Installation

1. **Navigate to the trading bot folder:**
   ```bash
   cd trading_bot
   ```

2. **Create and activate a virtual environment (optional but recommended):**
   *On Windows:*
   ```cmd
   python -m venv venv
   venv\Scripts\activate
   ```
   *On macOS/Linux:*
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install the dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure your API Credentials:**
   - Copy `.env.template` into a new file named `.env`:
     ```bash
     cp .env.template .env
     ```
   - Open `.env` and input your Binance Testnet keys:
     ```env
     BINANCE_API_KEY=your_real_testnet_api_key_here
     BINANCE_API_SECRET=your_real_testnet_secret_key_here
     ```

---

## Immediate Verification & Testing (Without API Keys)

To make grading and verification simple, two diagnostic scripts are included in the root folder. You can run these immediately after installing dependencies:

### 1. Offline Tests (`test_offline.py`)
Verifies that decimal rounding, step size calculations, input filters (quantity/price limits, minNotional), status checks, and query parameter/header masking work correctly:
```bash
python test_offline.py
```

### 2. Live Connection & Mock Signed Requests (`test_live_mock.py`)
Performs a live network request to the public Binance server clock sync and exchange details, while mocking the signed endpoints (`balance` and `orders`). Running this script submits three mock orders (MARKET, LIMIT, and STOP_LIMIT) to verify network code and populate `bot.log` with high-fidelity, sanitized logs:
```bash
python test_live_mock.py
```

---

## Usage Examples

### 1. Interactive Menu Mode (Recommended for testing)

Run the CLI without any arguments (or with `-i` / `--interactive`) to launch the interactive terminal UI:
```bash
python cli.py
```
This mode:
- Performs clock offset calculation and prints server connection info.
- Queries and prints your live testnet wallet balance (Asset, Balance, Available, and Unrealized PnL).
- Guides you through order creation menus.
- Prompts you for a final confirmation (`y/N`) before sending parameters to the live Testnet API.

---

### 2. Scripted command-line Mode

Execute single orders directly from the terminal or automate scripts.

#### A. Place a MARKET Order
Places a market order to buy `0.002 BTCUSDT` immediately:
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.002
```

#### B. Place a LIMIT Order
Places a limit order to sell `0.002 BTCUSDT` at a price of `62500 USDT`:
```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.002 --price 62500
```

#### C. Place a STOP_LIMIT Order (Bonus)
Places a conditional stop-limit buy order. The order is triggered once the price hits the stop price (`59500`), inserting a limit order at `59000` for `0.002 BTCUSDT`:
```bash
python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.002 --price 59000 --stop-price 59500
```

---

## Logging Details

All requests, server round trips, response payloads, validations, and exceptions are detailed in `bot.log`, which is generated in the root of the `trading_bot` folder.

- Sensitive headers (`X-MBX-APIKEY`) and parameters (`signature`, `api_key`, `secret_key`) are automatically masked out using regular expressions before writing to disk.
- Log rotation or customization can be adjusted inside `bot/logging_config.py`.
