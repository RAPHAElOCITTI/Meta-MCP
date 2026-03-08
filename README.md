# MetaTrader 5 MCP Server

Connect your MetaTrader 5 terminal to any AI model that supports the **Model Context Protocol (MCP)** — such as Claude, Gemini, or any local LLM with MCP support.

---

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| Windows OS  | The `MetaTrader5` Python package is Windows-only |
| MetaTrader 5 | Must be installed and **running** |
| Python 3.9+ | Download from [python.org](https://python.org) |

---

## Quick Start

### 1. Create a virtual environment

```cmd
cd "C:\Users\William Opio\Desktop\Projects\Meta-MCP"
python -m venv .venv
.venv\Scripts\activate
```

### 2. Install dependencies

```cmd
pip install -r requirements.txt
```

### 3. Run the server

```cmd
# Option A – Use terminal already logged into MT5
python server.py

# Option B – Auto-login with credentials
python server.py --login 12345678 --password mypassword --server "ICMarkets-Demo"

# Option C – Specify terminal path too
python server.py --path "C:\Program Files\MetaTrader 5\terminal64.exe" --login 12345678 --password mypassword --server "ICMarkets-Demo"
```

---

## Available Tools

| Tool | Description |
|------|-------------|
| `mt5_connect` | Initialize connection to the MT5 terminal |
| `get_account_info` | Balance, equity, margin, profit |
| `get_terminal_info` | Terminal version, connection status, path |
| `get_open_positions` | List all (or filtered) open trades |
| `get_pending_orders` | List pending limit/stop orders |
| `get_symbol_info` | Bid/ask, spread, volume specs |
| `get_price_history` | OHLCV candle data (M1–MN1) |
| `market_buy` | Place a market BUY order |
| `market_sell` | Place a market SELL order |
| `close_position` | Close an open position by ticket # |
| `cancel_pending_order` | Cancel a pending order by ticket # |

---

## Connecting to an MCP Client

### Claude Desktop

Add this block to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "MetaTrader5": {
      "command": "C:\\Users\\William Opio\\Desktop\\Projects\\Meta-MCP\\.venv\\Scripts\\python.exe",
      "args": [
        "C:\\Users\\William Opio\\Desktop\\Projects\\Meta-MCP\\server.py"
      ]
    }
  }
}
```

> **Tip**: If you want to auto-login, append `"--login", "12345678", "--password", "mypass", "--server", "ICMarkets-Demo"` to the `args` array.

---

## Security Note

⚠️ **Never** commit your MT5 password to version control.  
Use environment variables or a `.env` file (excluded from git) for credentials.
