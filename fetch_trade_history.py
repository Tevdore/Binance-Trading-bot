#!/usr/bin/env python3
"""
Fetch trade history, orders, and positions from Binance Futures.
Works with both mainnet (including demo.binance.com) and testnet.
"""

import os
import sys
from datetime import datetime, timedelta
from dotenv import load_dotenv
import ccxt

load_dotenv()

# Import config for default symbol
import config

# Configuration
API_KEY = os.getenv("BINANCE_API_KEY", "")
API_SECRET = os.getenv("BINANCE_API_SECRET", "")
USE_TESTNET = os.getenv("USE_TESTNET", str(config.USE_TESTNET).lower()).lower() in ("true", "1", "yes")
SYMBOL = os.getenv("SYMBOL", config.SYMBOL)

# How many days of history to fetch
HISTORY_DAYS = int(os.getenv("HISTORY_DAYS", "7"))


def init_exchange():
    """Initialize the exchange connection."""
    if not API_KEY or not API_SECRET:
        print("Error: BINANCE_API_KEY and BINANCE_API_SECRET must be set in .env")
        sys.exit(1)
    
    exchange = ccxt.binanceusdm({
        'apiKey': API_KEY,
        'secret': API_SECRET,
        'enableRateLimit': True,
        'options': {
            'defaultType': 'future',
            'adjustForTimeDifference': True,
        }
    })
    
    if USE_TESTNET:
        exchange.urls = {
            'api': {
                'fapiPublic': 'https://testnet.binancefuture.com/fapi/v1',
                'fapiPrivate': 'https://testnet.binancefuture.com/fapi/v1',
                'fapiPublicV2': 'https://testnet.binancefuture.com/fapi/v2',
                'fapiPrivateV2': 'https://testnet.binancefuture.com/fapi/v2',
                'fapiPrivateV3': 'https://testnet.binancefuture.com/fapi/v3',
                'fapiPublicV3': 'https://testnet.binancefuture.com/fapi/v3',
            }
        }
        exchange.hostname = 'testnet.binancefuture.com'
        exchange.options['fetchCurrencies'] = False
        print("Using TESTNET (testnet.binancefuture.com)")
    else:
        print("Using MAINNET/DEMO (api.binance.com)")
    
    try:
        exchange.load_markets()
        print("[OK] Connected to Binance Futures")
    except Exception as e:
        print(f"[ERROR] Failed to connect: {e}")
        sys.exit(1)
    
    return exchange


def fetch_balance(exchange):
    """Fetch account balance."""
    print("\n" + "="*60)
    print("ACCOUNT BALANCE")
    print("="*60)
    
    try:
        balance = exchange.fetch_balance()
        usdt = balance.get('USDT', {})
        print(f"  Total USDT:     {usdt.get('total', 0):.4f}")
        print(f"  Free USDT:      {usdt.get('free', 0):.4f}")
        print(f"  Used (margin):  {usdt.get('used', 0):.4f}")
    except Exception as e:
        print(f"  Error fetching balance: {e}")


def fetch_positions(exchange, symbol=None):
    """Fetch current open positions."""
    print("\n" + "="*60)
    print("OPEN POSITIONS")
    print("="*60)
    
    try:
        positions = exchange.fetch_positions(symbols=[symbol] if symbol else None)
        open_positions = [p for p in positions if float(p.get('contracts', 0)) != 0]
        
        if not open_positions:
            print("  No open positions")
            return []
        
        for pos in open_positions:
            symbol = pos.get('symbol', 'Unknown')
            side = pos.get('side', 'Unknown')
            contracts = float(pos.get('contracts', 0))
            entry_price = float(pos.get('entryPrice', 0))
            mark_price = float(pos.get('markPrice', 0))
            unrealized_pnl = float(pos.get('unrealizedPnl', 0))
            leverage = pos.get('leverage', 1)
            liquidation = pos.get('liquidationPrice', 0)
            
            pnl_pct = 0
            if entry_price > 0:
                if side == 'long':
                    pnl_pct = ((mark_price - entry_price) / entry_price) * 100
                else:
                    pnl_pct = ((entry_price - mark_price) / entry_price) * 100
            
            print(f"\n  Symbol: {symbol}")
            print(f"  Side: {side.upper()}")
            print(f"  Size: {contracts}")
            print(f"  Entry Price: {entry_price:.6f}")
            print(f"  Mark Price: {mark_price:.6f}")
            print(f"  Unrealized PnL: {unrealized_pnl:.4f} USDT ({pnl_pct:+.2f}%)")
            print(f"  Leverage: {leverage}x")
            print(f"  Liquidation Price: {liquidation}")
        
        return open_positions
    except Exception as e:
        print(f"  Error fetching positions: {e}")
        return []


def fetch_open_orders(exchange, symbol=None):
    """Fetch open orders."""
    print("\n" + "="*60)
    print("OPEN ORDERS")
    print("="*60)
    
    try:
        orders = exchange.fetch_open_orders(symbol=symbol)
        
        if not orders:
            print("  No open orders")
            return []
        
        for order in orders:
            print(f"\n  Order ID: {order.get('id')}")
            print(f"  Symbol: {order.get('symbol')}")
            print(f"  Type: {order.get('type')}")
            print(f"  Side: {order.get('side')}")
            print(f"  Amount: {order.get('amount')}")
            print(f"  Price: {order.get('price')}")
            print(f"  Stop Price: {order.get('stopPrice')}")
            print(f"  Status: {order.get('status')}")
            timestamp = order.get('timestamp')
            if timestamp:
                dt = datetime.fromtimestamp(timestamp / 1000)
                print(f"  Created: {dt.strftime('%Y-%m-%d %H:%M:%S')}")
        
        return orders
    except Exception as e:
        print(f"  Error fetching open orders: {e}")
        return []


def fetch_closed_orders(exchange, symbol, days=7):
    """Fetch closed/filled orders."""
    print("\n" + "="*60)
    print(f"ORDER HISTORY (Last {days} days)")
    print("="*60)
    
    try:
        since = int((datetime.now() - timedelta(days=days)).timestamp() * 1000)
        orders = exchange.fetch_orders(symbol=symbol, since=since, limit=100)
        
        if not orders:
            print("  No orders found")
            return []
        
        # Sort by timestamp descending (newest first)
        orders.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
        
        for order in orders[:20]:  # Show last 20
            order_id = order.get('id', 'Unknown')
            order_type = order.get('type', 'Unknown')
            side = order.get('side', 'Unknown')
            amount = order.get('amount', 0)
            price = order.get('price') or order.get('average', 0)
            stop_price = order.get('stopPrice')
            status = order.get('status', 'Unknown')
            timestamp = order.get('timestamp')
            
            dt_str = ""
            if timestamp:
                dt = datetime.fromtimestamp(timestamp / 1000)
                dt_str = dt.strftime('%Y-%m-%d %H:%M:%S')
            
            print(f"\n  [{dt_str}]")
            print(f"  ID: {order_id} | {order_type.upper()} {side.upper()}")
            print(f"  Amount: {amount} | Price: {price}")
            if stop_price:
                print(f"  Stop Price: {stop_price}")
            print(f"  Status: {status.upper()}")
        
        return orders
    except Exception as e:
        print(f"  Error fetching order history: {e}")
        return []


def fetch_trades(exchange, symbol, days=7):
    """Fetch trade history (actual fills)."""
    print("\n" + "="*60)
    print(f"TRADE HISTORY (Last {days} days)")
    print("="*60)
    
    try:
        since = int((datetime.now() - timedelta(days=days)).timestamp() * 1000)
        trades = exchange.fetch_my_trades(symbol=symbol, since=since, limit=100)
        
        if not trades:
            print("  No trades found")
            return []
        
        # Sort by timestamp descending (newest first)
        trades.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
        
        total_pnl = 0
        total_fees = 0
        
        for trade in trades[:30]:  # Show last 30
            trade_id = trade.get('id', 'Unknown')
            order_id = trade.get('order', 'Unknown')
            side = trade.get('side', 'Unknown')
            amount = trade.get('amount', 0)
            price = trade.get('price', 0)
            cost = trade.get('cost', 0)
            fee = trade.get('fee', {})
            fee_cost = fee.get('cost', 0)
            fee_currency = fee.get('currency', 'USDT')
            timestamp = trade.get('timestamp')
            
            # Check for realized PnL in info
            info = trade.get('info', {})
            realized_pnl = float(info.get('realizedPnl', 0))
            total_pnl += realized_pnl
            total_fees += fee_cost
            
            dt_str = ""
            if timestamp:
                dt = datetime.fromtimestamp(timestamp / 1000)
                dt_str = dt.strftime('%Y-%m-%d %H:%M:%S')
            
            print(f"\n  [{dt_str}]")
            print(f"  Trade ID: {trade_id}")
            print(f"  Side: {side.upper()} | Amount: {amount} | Price: {price:.6f}")
            print(f"  Cost: {cost:.4f} USDT | Fee: {fee_cost:.6f} {fee_currency}")
            if realized_pnl != 0:
                print(f"  Realized PnL: {realized_pnl:+.4f} USDT")
        
        print("\n" + "-"*40)
        print(f"  SUMMARY (shown trades):")
        print(f"  Total Realized PnL: {total_pnl:+.4f} USDT")
        print(f"  Total Fees: {total_fees:.4f} USDT")
        print(f"  Net PnL: {total_pnl - total_fees:+.4f} USDT")
        
        return trades
    except Exception as e:
        print(f"  Error fetching trade history: {e}")
        return []


def fetch_income_history(exchange, symbol, days=7):
    """Fetch income history (PnL, funding, fees)."""
    print("\n" + "="*60)
    print(f"INCOME HISTORY (Last {days} days)")
    print("="*60)
    
    try:
        since = int((datetime.now() - timedelta(days=days)).timestamp() * 1000)
        
        # Use Binance's specific endpoint for income history
        params = {
            'incomeType': 'REALIZED_PNL',
            'startTime': since,
            'limit': 100
        }
        
        # Try to get symbol without slash for the API
        binance_symbol = symbol.replace('/', '')
        params['symbol'] = binance_symbol
        
        income = exchange.fapiPrivateGetIncome(params)
        
        if not income:
            print("  No income records found")
            return []
        
        total_pnl = 0
        
        for record in income[:20]:
            income_type = record.get('incomeType', 'Unknown')
            amount = float(record.get('income', 0))
            total_pnl += amount
            timestamp = int(record.get('time', 0))
            
            dt_str = ""
            if timestamp:
                dt = datetime.fromtimestamp(timestamp / 1000)
                dt_str = dt.strftime('%Y-%m-%d %H:%M:%S')
            
            print(f"  [{dt_str}] {income_type}: {amount:+.4f} USDT")
        
        print(f"\n  Total Realized PnL: {total_pnl:+.4f} USDT")
        
        return income
    except Exception as e:
        print(f"  Error fetching income history: {e}")
        return []


def close_position(exchange, symbol):
    """Close an open position by market order."""
    try:
        positions = exchange.fetch_positions(symbols=[symbol])
        open_pos = [p for p in positions if float(p.get('contracts', 0)) != 0]
        
        if not open_pos:
            print(f"No open position for {symbol}")
            return
        
        pos = open_pos[0]
        side = pos.get('side')
        amount = abs(float(pos.get('contracts', 0)))
        
        # To close: sell if long, buy if short
        close_side = 'sell' if side == 'long' else 'buy'
        
        print(f"\nClosing {side} position of {amount} {symbol}...")
        
        order = exchange.create_order(
            symbol=symbol,
            type='market',
            side=close_side,
            amount=amount,
            params={'reduceOnly': True}
        )
        
        print(f"[OK] Position closed | Order ID: {order.get('id')}")
        print(f"  Fill Price: {order.get('average', order.get('price'))}")
        
        return order
    except Exception as e:
        print(f"[ERROR] Error closing position: {e}")
        return None


def cancel_all_orders(exchange, symbol):
    """Cancel all open orders for a symbol."""
    try:
        orders = exchange.fetch_open_orders(symbol=symbol)
        
        if not orders:
            print(f"No open orders for {symbol}")
            return
        
        print(f"\nCancelling {len(orders)} open orders...")
        
        for order in orders:
            try:
                exchange.cancel_order(order['id'], symbol)
                print(f"  [OK] Cancelled order {order['id']}")
            except Exception as e:
                print(f"  [FAIL] Failed to cancel {order['id']}: {e}")
        
    except Exception as e:
        print(f"[ERROR] Error cancelling orders: {e}")


def main():
    print("="*60)
    print("BINANCE FUTURES TRADE HISTORY")
    print("="*60)
    print(f"Symbol: {SYMBOL}")
    print(f"History: {HISTORY_DAYS} days")
    
    exchange = init_exchange()
    
    # Fetch all data
    fetch_balance(exchange)
    open_positions = fetch_positions(exchange, SYMBOL)
    fetch_open_orders(exchange, SYMBOL)
    fetch_closed_orders(exchange, SYMBOL, HISTORY_DAYS)
    fetch_trades(exchange, SYMBOL, HISTORY_DAYS)
    fetch_income_history(exchange, SYMBOL, HISTORY_DAYS)
    
    # If there's an open position with significant loss, offer to close it
    if open_positions:
        print("\n" + "="*60)
        print("ACTIONS")
        print("="*60)
        print("\nTo close the open position, run:")
        print(f"  python fetch_trade_history.py --close")
        print("\nTo cancel all open orders, run:")
        print(f"  python fetch_trade_history.py --cancel-orders")
    
    # Handle command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == '--close':
            print("\n" + "="*60)
            print("CLOSING POSITION")
            print("="*60)
            close_position(exchange, SYMBOL)
        elif sys.argv[1] == '--cancel-orders':
            print("\n" + "="*60)
            print("CANCELLING ORDERS")
            print("="*60)
            cancel_all_orders(exchange, SYMBOL)


if __name__ == "__main__":
    main()

