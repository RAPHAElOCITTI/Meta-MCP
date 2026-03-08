"""
MetaTrader 5 MCP Server
-----------------------
Exposes MetaTrader 5 trading operations as MCP tools so any AI model
(Claude, Gemini, etc.) that supports the MCP protocol can control your terminal.

Requirements:
  - Windows OS (MetaTrader5 Python package is Windows-only)
  - MetaTrader 5 terminal installed and running
  - Python 3.9+: pip install mcp MetaTrader5 pandas

Run:
  python server.py
Or with login credentials (bypasses interactive login in MT5 terminal):
  python server.py --login 12345678 --password mypass --server "ICMarkets-Demo"
"""

import argparse
import json
from datetime import datetime
from typing import Any

import MetaTrader5 as mt5
import pandas as pd
from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Server setup
# ---------------------------------------------------------------------------
mcp = FastMCP(
    name="MT5 MCP Server",
    instructions=(
        "You are connected to a MetaTrader 5 trading terminal through this server. "
        "You can retrieve account info, inspect open positions, execute trades, and "
        "query historical data. Always confirm before placing or closing trades."
    ),
)

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _ensure_connected() -> bool:
    """Return True if MT5 is already initialised; False otherwise."""
    return mt5.terminal_info() is not None


def _fmt_symbol_info(info) -> dict:
    if info is None:
        return {}
    return {
        "name": info.name,
        "description": info.description,
        "digits": info.digits,
        "spread": info.spread,
        "trade_mode": info.trade_mode,
        "volume_min": info.volume_min,
        "volume_max": info.volume_max,
        "volume_step": info.volume_step,
        "bid": info.bid,
        "ask": info.ask,
    }


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def mt5_connect(
    path: str = "",
    login: int = 0,
    password: str = "",
    server: str = "",
) -> str:
    """
    Initialize the connection to the MetaTrader 5 terminal.

    Args:
        path:     Optional path to the MT5 terminal executable (terminal64.exe).
        login:    MT5 account login number (0 to skip and use already-logged-in terminal).
        password: MT5 account password.
        server:   Broker server name (e.g. "ICMarkets-Demo").

    Returns:
        A string confirming the connection or describing the error.
    """
    kwargs: dict[str, Any] = {}
    if path:
        kwargs["path"] = path
    if login:
        kwargs["login"] = login
    if password:
        kwargs["password"] = password
    if server:
        kwargs["server"] = server

    if not mt5.initialize(**kwargs):
        err = mt5.last_error()
        return f"❌ MT5 initialization failed: {err}"

    info = mt5.terminal_info()
    return (
        f"✅ Connected to MetaTrader 5\n"
        f"  Version : {mt5.version()}\n"
        f"  Terminal: {info.name}\n"
        f"  Connected: {info.connected}\n"
        f"  Path    : {info.path}"
    )


@mcp.tool()
def get_account_info() -> str:
    """
    Return summary information about the currently active trading account.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    acc = mt5.account_info()
    if acc is None:
        return f"❌ Could not retrieve account info: {mt5.last_error()}"

    return json.dumps({
        "login":        acc.login,
        "name":         acc.name,
        "server":       acc.server,
        "currency":     acc.currency,
        "leverage":     acc.leverage,
        "balance":      acc.balance,
        "equity":       acc.equity,
        "margin":       acc.margin,
        "free_margin":  acc.margin_free,
        "margin_level": round(acc.margin_level, 2) if acc.margin_level else None,
        "profit":       acc.profit,
        "trade_allowed": acc.trade_allowed,
    }, indent=2)


@mcp.tool()
def get_terminal_info() -> str:
    """
    Return MetaTrader 5 terminal connection and configuration details.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    info = mt5.terminal_info()
    if info is None:
        return f"❌ Could not retrieve terminal info: {mt5.last_error()}"

    d = info._asdict()
    return json.dumps({k: v for k, v in d.items()}, indent=2)


@mcp.tool()
def get_open_positions(symbol: str = "") -> str:
    """
    List all currently open positions.

    Args:
        symbol: Optional symbol filter (e.g. "EURUSD"). Leave blank for all.

    Returns:
        JSON array of open positions.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    positions = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
    if positions is None:
        return f"❌ Error: {mt5.last_error()}"
    if len(positions) == 0:
        return "ℹ️ No open positions."

    records = []
    for p in positions:
        records.append({
            "ticket":    p.ticket,
            "symbol":    p.symbol,
            "type":      "BUY" if p.type == mt5.ORDER_TYPE_BUY else "SELL",
            "volume":    p.volume,
            "open_price": p.price_open,
            "current_price": p.price_current,
            "sl":        p.sl,
            "tp":        p.tp,
            "profit":    p.profit,
            "comment":   p.comment,
            "open_time": datetime.fromtimestamp(p.time).isoformat(),
        })
    return json.dumps(records, indent=2)


@mcp.tool()
def get_symbol_info(symbol: str) -> str:
    """
    Get current bid/ask and trading specifications for a given symbol.

    Args:
        symbol: The trading symbol, e.g. "EURUSD".
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    # Ensure symbol is visible in Market Watch
    mt5.symbol_select(symbol, True)
    info = mt5.symbol_info(symbol)
    if info is None:
        return f"❌ Symbol '{symbol}' not found: {mt5.last_error()}"

    return json.dumps(_fmt_symbol_info(info), indent=2)


@mcp.tool()
def market_buy(
    symbol: str,
    volume: float,
    sl: float = 0.0,
    tp: float = 0.0,
    comment: str = "MCP buy",
) -> str:
    """
    Execute a market BUY order.

    Args:
        symbol:  Trading symbol (e.g. "EURUSD").
        volume:  Lot size (e.g. 0.01 for a micro lot).
        sl:      Stop-loss price. Set to 0 to omit.
        tp:      Take-profit price. Set to 0 to omit.
        comment: Order comment tag.

    Returns:
        Confirmation with order ticket, or error description.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    mt5.symbol_select(symbol, True)
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return f"❌ Cannot get tick for {symbol}: {mt5.last_error()}"

    request = {
        "action":   mt5.TRADE_ACTION_DEAL,
        "symbol":   symbol,
        "volume":   float(volume),
        "type":     mt5.ORDER_TYPE_BUY,
        "price":    tick.ask,
        "deviation": 20,
        "comment":  comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    if sl:
        request["sl"] = float(sl)
    if tp:
        request["tp"] = float(tp)

    result = mt5.order_send(request)
    if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
        err = result.comment if result else mt5.last_error()
        return f"❌ BUY order failed [{getattr(result, 'retcode', 'N/A')}]: {err}"

    return (
        f"✅ BUY order executed\n"
        f"  Ticket : {result.order}\n"
        f"  Symbol : {symbol}\n"
        f"  Volume : {volume}\n"
        f"  Price  : {result.price}\n"
        f"  Comment: {comment}"
    )


@mcp.tool()
def market_sell(
    symbol: str,
    volume: float,
    sl: float = 0.0,
    tp: float = 0.0,
    comment: str = "MCP sell",
) -> str:
    """
    Execute a market SELL order.

    Args:
        symbol:  Trading symbol (e.g. "EURUSD").
        volume:  Lot size (e.g. 0.01 for a micro lot).
        sl:      Stop-loss price. Set to 0 to omit.
        tp:      Take-profit price. Set to 0 to omit.
        comment: Order comment tag.

    Returns:
        Confirmation with order ticket, or error description.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    mt5.symbol_select(symbol, True)
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return f"❌ Cannot get tick for {symbol}: {mt5.last_error()}"

    request = {
        "action":   mt5.TRADE_ACTION_DEAL,
        "symbol":   symbol,
        "volume":   float(volume),
        "type":     mt5.ORDER_TYPE_SELL,
        "price":    tick.bid,
        "deviation": 20,
        "comment":  comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    if sl:
        request["sl"] = float(sl)
    if tp:
        request["tp"] = float(tp)

    result = mt5.order_send(request)
    if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
        err = result.comment if result else mt5.last_error()
        return f"❌ SELL order failed [{getattr(result, 'retcode', 'N/A')}]: {err}"

    return (
        f"✅ SELL order executed\n"
        f"  Ticket : {result.order}\n"
        f"  Symbol : {symbol}\n"
        f"  Volume : {volume}\n"
        f"  Price  : {result.price}\n"
        f"  Comment: {comment}"
    )


@mcp.tool()
def close_position(ticket: int, comment: str = "MCP close") -> str:
    """
    Close an open position by its ticket number.

    Args:
        ticket:  The position ticket number (visible in get_open_positions).
        comment: Comment tag for the closing order.

    Returns:
        Confirmation or error description.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    position = mt5.positions_get(ticket=ticket)
    if not position:
        return f"❌ Position #{ticket} not found: {mt5.last_error()}"
    pos = position[0]

    mt5.symbol_select(pos.symbol, True)
    tick = mt5.symbol_info_tick(pos.symbol)
    if tick is None:
        return f"❌ Cannot get tick for {pos.symbol}: {mt5.last_error()}"

    close_type  = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
    close_price = tick.bid if pos.type == mt5.ORDER_TYPE_BUY else tick.ask

    request = {
        "action":   mt5.TRADE_ACTION_DEAL,
        "symbol":   pos.symbol,
        "volume":   pos.volume,
        "type":     close_type,
        "position": ticket,
        "price":    close_price,
        "deviation": 20,
        "comment":  comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request)
    if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
        err = result.comment if result else mt5.last_error()
        return f"❌ Close failed [{getattr(result, 'retcode', 'N/A')}]: {err}"

    return (
        f"✅ Position #{ticket} closed\n"
        f"  Symbol: {pos.symbol}\n"
        f"  Volume: {pos.volume}\n"
        f"  Price : {result.price}"
    )


@mcp.tool()
def get_price_history(
    symbol: str,
    timeframe: str = "H1",
    bars: int = 100,
) -> str:
    """
    Retrieve OHLCV price history for a symbol.

    Args:
        symbol:    Trading symbol (e.g. "EURUSD").
        timeframe: Timeframe string. Supported: M1, M5, M15, M30, H1, H4, D1, W1, MN1.
        bars:      Number of bars to retrieve (max 1000).

    Returns:
        JSON array of OHLCV candle objects.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    tf_map = {
        "M1":  mt5.TIMEFRAME_M1,
        "M5":  mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1":  mt5.TIMEFRAME_H1,
        "H4":  mt5.TIMEFRAME_H4,
        "D1":  mt5.TIMEFRAME_D1,
        "W1":  mt5.TIMEFRAME_W1,
        "MN1": mt5.TIMEFRAME_MN1,
    }
    tf = tf_map.get(timeframe.upper())
    if tf is None:
        return f"❌ Unknown timeframe '{timeframe}'. Use one of: {list(tf_map.keys())}"

    bars = min(int(bars), 1000)
    mt5.symbol_select(symbol, True)
    rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)
    if rates is None or len(rates) == 0:
        return f"❌ No data for {symbol} {timeframe}: {mt5.last_error()}"

    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s").dt.isoformat()
    return df[["time", "open", "high", "low", "close", "tick_volume"]].to_json(
        orient="records", indent=2
    )


@mcp.tool()
def get_pending_orders(symbol: str = "") -> str:
    """
    List all pending (limit/stop) orders.

    Args:
        symbol: Optional symbol filter. Leave blank for all.

    Returns:
        JSON array of pending orders.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    orders = mt5.orders_get(symbol=symbol) if symbol else mt5.orders_get()
    if orders is None:
        return f"❌ Error: {mt5.last_error()}"
    if len(orders) == 0:
        return "ℹ️ No pending orders."

    order_type_map = {
        mt5.ORDER_TYPE_BUY_LIMIT:  "BUY_LIMIT",
        mt5.ORDER_TYPE_SELL_LIMIT: "SELL_LIMIT",
        mt5.ORDER_TYPE_BUY_STOP:   "BUY_STOP",
        mt5.ORDER_TYPE_SELL_STOP:  "SELL_STOP",
    }
    records = []
    for o in orders:
        records.append({
            "ticket":      o.ticket,
            "symbol":      o.symbol,
            "type":        order_type_map.get(o.type, str(o.type)),
            "volume":      o.volume_initial,
            "open_price":  o.price_open,
            "sl":          o.sl,
            "tp":          o.tp,
            "comment":     o.comment,
            "placed_time": datetime.fromtimestamp(o.time_setup).isoformat(),
        })
    return json.dumps(records, indent=2)


@mcp.tool()
def cancel_pending_order(ticket: int) -> str:
    """
    Cancel a pending order by ticket number.

    Args:
        ticket: The order ticket to cancel (from get_pending_orders).

    Returns:
        Confirmation or error.
    """
    if not _ensure_connected():
        return "❌ Not connected. Call mt5_connect first."

    request = {
        "action": mt5.TRADE_ACTION_REMOVE,
        "order":  ticket,
    }
    result = mt5.order_send(request)
    if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
        err = result.comment if result else mt5.last_error()
        return f"❌ Cancel failed [{getattr(result, 'retcode', 'N/A')}]: {err}"

    return f"✅ Pending order #{ticket} cancelled."


# ---------------------------------------------------------------------------
# Entry-point: auto-connect if credentials supplied via CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MetaTrader 5 MCP Server")
    parser.add_argument("--path",     default="", help="Path to terminal64.exe")
    parser.add_argument("--login",    default=0, type=int, help="MT5 account login")
    parser.add_argument("--password", default="", help="MT5 account password")
    parser.add_argument("--server",   default="", help="Broker server name")
    args = parser.parse_args()

    if args.login or args.path:
        print("[MT5 MCP] Attempting initial MT5 connection …")
        kwargs: dict[str, Any] = {}
        if args.path:     kwargs["path"]     = args.path
        if args.login:    kwargs["login"]    = args.login
        if args.password: kwargs["password"] = args.password
        if args.server:   kwargs["server"]   = args.server

        if mt5.initialize(**kwargs):
            info = mt5.terminal_info()
            print(f"[MT5 MCP] ✅ Connected — {info.name} (connected={info.connected})")
        else:
            print(f"[MT5 MCP] ⚠️  Auto-connect failed: {mt5.last_error()}")
            print("[MT5 MCP]    The server will still start; use the mt5_connect tool to retry.")

    mcp.run()
