"""
Backtesting script for trading bot
Uses 1m data for precise TP/SL simulation while testing on higher timeframes
"""
import os
import time
import random
import statistics
import math
import asyncio
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Dict
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import ccxt
from dotenv import load_dotenv

# Prevent dashboard from starting during backtest
os.environ["USE_DASHBOARD"] = "false"

# Import pure functions from bot.py
from bot import (
    calculate_atr_from_candles,
    calculate_median_abs_move_from_candles,
    calculate_ema_from_candles,
    calculate_avg_volume_from_candles,
)

# Import config variables from config.py
import config
from dotenv import load_dotenv

load_dotenv()

# Allow .env to override config values
SYMBOL = os.getenv("SYMBOL", config.SYMBOL)
TIMEFRAME = os.getenv("TIMEFRAME", config.TIMEFRAME)
VOLATILITY_METHOD = os.getenv("VOLATILITY_METHOD", config.VOLATILITY_METHOD).lower()
ATR_PERIOD = int(os.getenv("ATR_PERIOD", str(config.ATR_PERIOD)))

# MEDIAN_PERIOD handling
if config.MEDIAN_PERIOD == 0:
    MEDIAN_PERIOD = None
elif config.MEDIAN_PERIOD is None:
    MEDIAN_PERIOD = ATR_PERIOD
else:
    MEDIAN_PERIOD = config.MEDIAN_PERIOD

ENTRY_TRIGGER_DIVISOR = float(os.getenv("ENTRY_TRIGGER_DIVISOR", str(config.ENTRY_TRIGGER_DIVISOR)))
ENTRY_TRIGGER_ATR_MULT = float(os.getenv("ENTRY_TRIGGER_ATR_MULT", str(config.ENTRY_TRIGGER_ATR_MULT)))
SL_MULTIPLIER = float(os.getenv("SL_MULTIPLIER", str(config.SL_MULTIPLIER)))
SL_ATR_MULT = float(os.getenv("SL_ATR_MULT", str(config.SL_ATR_MULT)))
TP_MEDIAN_MULT = float(os.getenv("TP_MEDIAN_MULT", str(config.TP_MEDIAN_MULT)))
TP_ATR_MULT = float(os.getenv("TP_ATR_MULT", str(config.TP_ATR_MULT)))
USE_TREND_FILTER = os.getenv("USE_TREND_FILTER", str(config.USE_TREND_FILTER).lower()).lower() in ("true", "1", "yes")
EMA_PERIOD = int(os.getenv("EMA_PERIOD", str(config.EMA_PERIOD)))
USE_VWAP_FILTER = os.getenv("USE_VWAP_FILTER", str(config.USE_VWAP_FILTER).lower()).lower() in ("true", "1", "yes")
USE_VOLUME_FILTER = os.getenv("USE_VOLUME_FILTER", str(config.USE_VOLUME_FILTER).lower()).lower() in ("true", "1", "yes")
VOLUME_MULTIPLIER = float(os.getenv("VOLUME_MULTIPLIER", str(config.VOLUME_MULTIPLIER)))
VOLUME_PERIOD = int(os.getenv("VOLUME_PERIOD", str(config.VOLUME_PERIOD)))
USE_ATR_SIZING = os.getenv("USE_ATR_SIZING", str(config.USE_ATR_SIZING).lower()).lower() in ("true", "1", "yes")
RISK_PERCENT = float(os.getenv("RISK_PERCENT", str(config.RISK_PERCENT)))
EQUITY_USDT = float(os.getenv("EQUITY_USDT", str(config.EQUITY_USDT)))
ORDER_SIZE_USDT = float(os.getenv("ORDER_SIZE_USDT", str(config.ORDER_SIZE_USDT)))
LEVERAGE = int(os.getenv("LEVERAGE", str(config.LEVERAGE)))
COOLDOWN_CANDLES = int(os.getenv("COOLDOWN_CANDLES", str(config.COOLDOWN_CANDLES)))
USE_TRAILING_STOP = os.getenv("USE_TRAILING_STOP", str(config.USE_TRAILING_STOP).lower()).lower() in ("true", "1", "yes")
TRAILING_STOP_ACTIVATION = float(os.getenv("TRAILING_STOP_ACTIVATION", str(config.TRAILING_STOP_ACTIVATION)))
TRAILING_STOP_DISTANCE = float(os.getenv("TRAILING_STOP_DISTANCE", str(config.TRAILING_STOP_DISTANCE)))

load_dotenv()


def get_timeframe_minutes(tf: str) -> int:
    """Convert timeframe string to minutes"""
    tf_map = {
        "1m": 1, "3m": 3, "5m": 5, "15m": 15, "30m": 30,
        "1h": 60, "2h": 120, "4h": 240, "6h": 360, "8h": 480, "12h": 720,
        "1d": 1440
    }
    return tf_map.get(tf, 60)


def aggregate_1m_to_timeframe(candles_1m: List[List], target_minutes: int) -> List[List]:
    """
    Aggregate 1m candles to target timeframe.
    Each aggregated candle also stores the original 1m candles for exit simulation.
    Returns list of [timestamp, open, high, low, close, volume, [original_1m_candles]]
    """
    if target_minutes == 1:
        # Already 1m, just add empty sub-candle list
        return [[c[0], c[1], c[2], c[3], c[4], c[5], [c]] for c in candles_1m]
    
    aggregated = []
    i = 0
    
    while i < len(candles_1m):
        # Find the start of an aligned period
        timestamp = candles_1m[i][0]
        period_start = timestamp - (timestamp % (target_minutes * 60 * 1000))
        
        # Collect all 1m candles in this period
        period_candles = []
        while i < len(candles_1m):
            candle_ts = candles_1m[i][0]
            if candle_ts >= period_start + (target_minutes * 60 * 1000):
                break
            period_candles.append(candles_1m[i])
            i += 1
        
        if not period_candles:
            continue
        
        # Aggregate OHLCV
        agg_open = period_candles[0][1]
        agg_high = max(c[2] for c in period_candles)
        agg_low = min(c[3] for c in period_candles)
        agg_close = period_candles[-1][4]
        agg_volume = sum(c[5] for c in period_candles)
        
        aggregated.append([
            period_start,  # timestamp
            agg_open,
            agg_high,
            agg_low,
            agg_close,
            agg_volume,
            period_candles  # store original 1m candles for precise exit checking
        ])
    
    return aggregated


class BacktestPosition:
    """Track a position during backtesting with precise 1m exit checking"""
    def __init__(self):
        self.side: Optional[str] = None
        self.entry_price: float = 0.0
        self.entry_candle_idx: int = 0
        self.amount: float = 0.0
        self.tp_price: float = 0.0
        self.sl_price: float = 0.0
        self.initial_sl_price: float = 0.0
        self.atr_value: float = 0.0
        self.trailing_active: bool = False
        self.highest_price: float = 0.0
        self.lowest_price: float = float('inf')
    
    def is_open(self) -> bool:
        return self.side is not None
    
    def open(self, side: str, entry_price: float, amount: float, tp_price: float, 
             sl_price: float, atr_value: float, candle_idx: int):
        self.side = side
        self.entry_price = entry_price
        self.entry_candle_idx = candle_idx
        self.amount = amount
        self.tp_price = tp_price
        self.sl_price = sl_price
        self.initial_sl_price = sl_price
        self.atr_value = atr_value
        self.trailing_active = False
        self.highest_price = entry_price if side == "long" else 0.0
        self.lowest_price = entry_price if side == "short" else float('inf')
    
    def check_exit_precise(self, candle_1m_list: List[List], candle_idx: int) -> Tuple[Optional[str], Optional[float]]:
        """
        Check exit using 1m candles for precise TP/SL determination.
        Walks through each 1m candle chronologically to determine exact exit order.
        """
        if not self.is_open():
            return None, None
        
        for candle_1m in candle_1m_list:
            open_price = candle_1m[1]
            high = candle_1m[2]
            low = candle_1m[3]
            close = candle_1m[4]
            
            # Update highest/lowest for trailing stop
            if self.side == "long":
                self.highest_price = max(self.highest_price, high)
                current_price = close
            else:
                self.lowest_price = min(self.lowest_price, low)
                current_price = close
            
            # Check trailing stop activation
            if USE_TRAILING_STOP and not self.trailing_active:
                if self.side == "long":
                    if self.tp_price > self.entry_price:
                        tp_progress = (current_price - self.entry_price) / (self.tp_price - self.entry_price)
                    else:
                        tp_progress = 0
                else:
                    if self.entry_price > self.tp_price:
                        tp_progress = (self.entry_price - current_price) / (self.entry_price - self.tp_price)
                    else:
                        tp_progress = 0
                
                if tp_progress >= TRAILING_STOP_ACTIVATION:
                    self.trailing_active = True
            
            # Update trailing stop if active
            if USE_TRAILING_STOP and self.trailing_active and self.atr_value > 0:
                trailing_distance = (self.atr_value / 100) * current_price * TRAILING_STOP_DISTANCE
                
                if self.side == "long":
                    new_sl = self.highest_price - trailing_distance
                    if new_sl > self.sl_price:
                        self.sl_price = new_sl
                else:
                    new_sl = self.lowest_price + trailing_distance
                    if new_sl < self.sl_price or self.sl_price == self.initial_sl_price:
                        self.sl_price = new_sl
            
            # Check TP/SL using the 1m candle's OHLC
            # Walk through price path: Open -> check direction -> opposite extreme -> close
            # Simulate realistic intra-1m price path
            
            if self.side == "long":
                # For long: check if SL (low) or TP (high) was hit
                # Price path approximation: open -> (low or high first) -> other -> close
                
                sl_hit = low <= self.sl_price
                tp_hit = high >= self.tp_price
                
                if sl_hit and tp_hit:
                    # Both hit within this 1m candle
                    # Determine order based on open position relative to targets
                    sl_dist = abs(open_price - self.sl_price)
                    tp_dist = abs(open_price - self.tp_price)
                    
                    # Closer target likely hit first
                    if sl_dist < tp_dist:
                        return "SL", self.sl_price
                    elif tp_dist < sl_dist:
                        return "TP", self.tp_price
                    else:
                        # Equal distance, random
                        if random.random() < 0.5:
                            return "TP", self.tp_price
                        else:
                            return "SL", self.sl_price
                
                if sl_hit:
                    return "SL", self.sl_price
                if tp_hit:
                    return "TP", self.tp_price
            
            else:  # short
                # For short: check if SL (high) or TP (low) was hit
                sl_hit = high >= self.sl_price
                tp_hit = low <= self.tp_price
                
                if sl_hit and tp_hit:
                    sl_dist = abs(open_price - self.sl_price)
                    tp_dist = abs(open_price - self.tp_price)
                    
                    if sl_dist < tp_dist:
                        return "SL", self.sl_price
                    elif tp_dist < sl_dist:
                        return "TP", self.tp_price
                    else:
                        if random.random() < 0.5:
                            return "TP", self.tp_price
                        else:
                            return "SL", self.sl_price
                
                if sl_hit:
                    return "SL", self.sl_price
                if tp_hit:
                    return "TP", self.tp_price
        
        return None, None


def calculate_position_size(entry_price: float, sl_price: float, metrics: dict) -> float:
    """Calculate position size based on ATR/risk management"""
    if USE_ATR_SIZING and metrics.get("atr"):
        risk_amount = EQUITY_USDT * (RISK_PERCENT / 100)
        sl_distance = abs(entry_price - sl_price)
        if sl_distance > 0:
            amount = risk_amount / sl_distance
            notional = amount * entry_price
            return notional
    return ORDER_SIZE_USDT * LEVERAGE


def check_trend_filter(candles: List[List], side: str) -> bool:
    """Check if trend filter allows entry"""
    if not USE_TREND_FILTER:
        return True
    
    # Extract just OHLCV (remove 1m sub-candles if present)
    clean_candles = [[c[0], c[1], c[2], c[3], c[4], c[5]] for c in candles]
    
    ema, ema_slope = calculate_ema_from_candles(clean_candles, EMA_PERIOD)
    if ema is None:
        return True
    
    current_price = candles[-1][4]
    
    if USE_VWAP_FILTER:
        total_pv = 0.0
        total_volume = 0.0
        for candle in candles[-24:]:
            high = candle[2]
            low = candle[3]
            close = candle[4]
            volume = candle[5]
            typical_price = (high + low + close) / 3
            total_pv += typical_price * volume
            total_volume += volume
        
        if total_volume > 0:
            vwap = total_pv / total_volume
            if side == "long":
                return current_price > vwap and ema_slope > 0
            else:
                return current_price < vwap and ema_slope < 0
    
    if side == "long":
        return ema_slope > 0
    else:
        return ema_slope < 0


def check_volume_confirmation(candles: List[List], current_candle: List, side: str) -> bool:
    """Check volume confirmation"""
    if not USE_VOLUME_FILTER:
        return True
    
    clean_candles = [[c[0], c[1], c[2], c[3], c[4], c[5]] for c in candles]
    avg_volume = calculate_avg_volume_from_candles(clean_candles, VOLUME_PERIOD)
    if avg_volume is None:
        return True
    
    current_volume = current_candle[5]
    volume_ok = current_volume >= (avg_volume * VOLUME_MULTIPLIER)
    
    if len(candles) < 2:
        return volume_ok
    
    prev_high = candles[-2][2]
    prev_low = candles[-2][3]
    high = current_candle[2]
    low = current_candle[3]
    
    if side == "long":
        price_break = high > prev_high
    else:
        price_break = low < prev_low
    
    return volume_ok or price_break


def fetch_volatility_metrics_from_candles(candles: List[List]) -> dict:
    """Calculate volatility metrics from candle data"""
    metrics = {
        "median": None,
        "atr": None,
        "mean": None,
        "entry_trigger": None,
        "tp": None,
        "sl": None,
    }
    
    # Extract just OHLCV (remove 1m sub-candles if present)
    clean_candles = [[c[0], c[1], c[2], c[3], c[4], c[5]] for c in candles]
    
    current_price = candles[-1][4]
    
    median_period = MEDIAN_PERIOD if MEDIAN_PERIOD is not None else ATR_PERIOD
    metrics["median"] = calculate_median_abs_move_from_candles(clean_candles, median_period)
    metrics["atr"] = calculate_atr_from_candles(clean_candles, ATR_PERIOD, current_price)
    
    moves = []
    for candle in clean_candles:
        opened = candle[1]
        closed = candle[4]
        if opened:
            move = abs((closed - opened) / opened * 100)
            moves.append(move)
    metrics["mean"] = statistics.fmean(moves) if moves else None
    
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        volatility = metrics["atr"]
    elif VOLATILITY_METHOD == "median" and metrics["median"]:
        volatility = metrics["median"]
    else:
        volatility = metrics["mean"]
    
    if volatility is None:
        return metrics
    
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        entry_from_atr = metrics["atr"] * ENTRY_TRIGGER_ATR_MULT
        entry_from_divisor = volatility / ENTRY_TRIGGER_DIVISOR
        metrics["entry_trigger"] = max(entry_from_atr, entry_from_divisor)
    else:
        metrics["entry_trigger"] = volatility / ENTRY_TRIGGER_DIVISOR
    
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        metrics["tp"] = metrics["atr"] * TP_ATR_MULT
    elif metrics["median"]:
        metrics["tp"] = metrics["median"] * TP_MEDIAN_MULT
    else:
        metrics["tp"] = volatility * TP_MEDIAN_MULT
    
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        sl_from_atr = metrics["atr"] * SL_ATR_MULT
        sl_from_entry = metrics["entry_trigger"] * SL_MULTIPLIER
        metrics["sl"] = max(sl_from_atr, sl_from_entry)
    else:
        metrics["sl"] = metrics["entry_trigger"] * SL_MULTIPLIER
    
    return metrics


def simulate_slippage_and_fees(exit_price: float, exit_reason: str, side: str) -> Tuple[float, float]:
    """Simulate slippage and calculate fees"""
    if exit_reason == "TP":
        slippage_pct = random.uniform(-0.02, 0.01) / 100
    else:
        slippage_pct = random.uniform(-0.15, 0.05) / 100
    
    if side == "long":
        fill_price = exit_price * (1 + slippage_pct)
    else:
        fill_price = exit_price * (1 - slippage_pct)
    
    return fill_price, abs(slippage_pct) * 100


def fetch_1m_candles_batch(exchange, symbol: str, since: int, limit: int = 1000) -> List[List]:
    """Fetch a batch of 1m candles"""
    try:
        return exchange.fetch_ohlcv(symbol, "1m", since=since, limit=limit)
    except Exception as e:
        print(f"Error fetching batch: {e}")
        return []


def fetch_all_1m_candles(symbol: str, days: int = 30, max_workers: int = 5) -> List[List]:
    """
    Fetch all 1m candles for the specified period using parallel requests.
    """
    print(f"Fetching 1m candles for {days} days...")
    
    exchange = ccxt.binanceusdm({
        'enableRateLimit': True,
        'options': {'defaultType': 'future'},
    })
    
    try:
        exchange.load_markets()
    except Exception as e:
        print(f"Error loading markets: {e}")
        return []
    
    # Calculate time range
    end_time = exchange.milliseconds()
    start_time = end_time - (days * 24 * 60 * 60 * 1000)
    
    # Calculate batches needed
    batch_size = 1000
    candle_ms = 60 * 1000  # 1m = 60000ms
    total_candles = days * 24 * 60  # candles needed
    
    print(f"  Expected: ~{total_candles:,} candles")
    
    all_candles = []
    current_since = start_time
    requests_made = 0
    
    while current_since < end_time:
        batch = exchange.fetch_ohlcv(symbol, "1m", since=current_since, limit=batch_size)
        requests_made += 1
        
        if not batch:
            break
        
        # Remove duplicates
        if all_candles and batch:
            if all_candles[-1][0] == batch[0][0]:
                batch = batch[1:]
        
        all_candles.extend(batch)
        
        if len(batch) < batch_size:
            break
        
        current_since = batch[-1][0] + candle_ms
        
        # Progress
        progress = min(100, (len(all_candles) / total_candles) * 100)
        print(f"  Progress: {len(all_candles):,} candles ({progress:.1f}%) - {requests_made} requests", end='\r')
        
        # Small delay to respect rate limits
        time.sleep(0.1)
    
    print(f"\n  Fetched {len(all_candles):,} candles in {requests_made} requests")
    return all_candles


def run_backtest(symbol: str, timeframe: str, days: int = 30):
    """Run backtest using 1m data for precise exit simulation"""
    print(f"\n{'='*60}")
    print(f"BACKTEST: {symbol} | {timeframe} | Last {days} days")
    print(f"Using 1m data for precise TP/SL simulation")
    print(f"{'='*60}\n")
    
    # Get timeframe in minutes
    tf_minutes = get_timeframe_minutes(timeframe)
    print(f"Strategy timeframe: {timeframe} ({tf_minutes} minutes)")
    
    # Fetch 1m candles
    candles_1m = fetch_all_1m_candles(symbol, days)
    
    if len(candles_1m) < ATR_PERIOD * tf_minutes + 1:
        print(f"Error: Not enough candles. Got {len(candles_1m)}, need at least {ATR_PERIOD * tf_minutes + 1}.")
        return
    
    # Aggregate to target timeframe
    print(f"\nAggregating to {timeframe} candles...")
    candles = aggregate_1m_to_timeframe(candles_1m, tf_minutes)
    print(f"  Created {len(candles)} aggregated candles")
    
    # Initialize tracking
    position = BacktestPosition()
    trades = []
    frozen_params = None
    last_refresh_idx = 0
    REFRESH_INTERVAL_CANDLES = 24
    
    total_pnl = 0.0
    total_gross_pnl = 0.0
    total_fees = 0.0
    wins = 0
    losses = 0
    
    print(f"\nRunning backtest...")
    
    # Main backtest loop
    for i in range(ATR_PERIOD + 1, len(candles)):
        current_candle = candles[i]
        open_price = current_candle[1]
        high = current_candle[2]
        low = current_candle[3]
        close = current_candle[4]
        candle_1m_list = current_candle[6]  # Original 1m candles
        
        # Check position exit using precise 1m data
        if position.is_open():
            exit_reason, exit_price = position.check_exit_precise(candle_1m_list, i)
            
            if exit_reason:
                fill_price, slippage_pct = simulate_slippage_and_fees(
                    exit_price, exit_reason, position.side
                )
                
                if position.side == "long":
                    gross_pnl = (fill_price - position.entry_price) * position.amount
                else:
                    gross_pnl = (position.entry_price - fill_price) * position.amount
                
                fees = (position.entry_price * position.amount * 0.0004 + 
                       fill_price * position.amount * 0.0004)
                net_pnl = gross_pnl - fees
                
                total_pnl += net_pnl
                total_gross_pnl += gross_pnl
                total_fees += fees
                
                if net_pnl > 0:
                    wins += 1
                else:
                    losses += 1
                
                trades.append({
                    'entry_idx': position.entry_candle_idx,
                    'exit_idx': i,
                    'side': position.side,
                    'entry_price': position.entry_price,
                    'exit_price': fill_price,
                    'exit_reason': exit_reason,
                    'gross_pnl': gross_pnl,
                    'net_pnl': net_pnl,
                    'fees': fees,
                })
                
                position = BacktestPosition()
                last_refresh_idx = i
                continue
        
        # Refresh volatility metrics periodically
        if not position.is_open() and (i - last_refresh_idx >= REFRESH_INTERVAL_CANDLES):
            historical_candles = candles[:i+1]
            metrics = fetch_volatility_metrics_from_candles(historical_candles)
            if metrics.get("entry_trigger"):
                frozen_params = {
                    "entry_trigger": metrics["entry_trigger"],
                    "tp": metrics["tp"],
                    "sl": metrics["sl"],
                    "atr": metrics.get("atr", 0.0),
                }
                last_refresh_idx = i
        
        if frozen_params is None:
            historical_candles = candles[:i+1]
            metrics = fetch_volatility_metrics_from_candles(historical_candles)
            if metrics.get("entry_trigger"):
                frozen_params = {
                    "entry_trigger": metrics["entry_trigger"],
                    "tp": metrics["tp"],
                    "sl": metrics["sl"],
                    "atr": metrics.get("atr", 0.0),
                }
        
        # Check cooldown
        if len(trades) > 0:
            last_trade_exit_idx = trades[-1]['exit_idx']
            if i - last_trade_exit_idx < COOLDOWN_CANDLES:
                continue
        
        # Check entry signal
        move_pct = (close - open_price) / open_price * 100
        
        side = None
        if frozen_params and move_pct >= frozen_params["entry_trigger"]:
            side = "long"
        elif frozen_params and move_pct <= -frozen_params["entry_trigger"]:
            side = "short"
        
        if side:
            historical_candles = candles[:i+1]
            trend_ok = check_trend_filter(historical_candles, side)
            volume_ok = check_volume_confirmation(historical_candles, current_candle, side)
            
            if not trend_ok or not volume_ok:
                continue
            
            entry_price = close
            if side == "long":
                sl_price = entry_price * (1 - frozen_params["sl"] / 100)
            else:
                sl_price = entry_price * (1 + frozen_params["sl"] / 100)
            
            notional = calculate_position_size(entry_price, sl_price, {"atr": frozen_params["atr"]})
            amount = notional / entry_price
            
            if side == "long":
                tp_price = entry_price * (1 + frozen_params["tp"] / 100)
                sl_price = entry_price * (1 - frozen_params["sl"] / 100)
            else:
                tp_price = entry_price * (1 - frozen_params["tp"] / 100)
                sl_price = entry_price * (1 + frozen_params["sl"] / 100)
            
            position.open(side, entry_price, amount, tp_price, sl_price, 
                         frozen_params["atr"], i)
        
        # Progress indicator
        if i % 100 == 0:
            print(f"  Processing candle {i}/{len(candles)} ({(i/len(candles)*100):.1f}%)", end='\r')
    
    # Print results
    print(f"\n\n{'='*60}")
    print("BACKTEST RESULTS")
    print(f"{'='*60}\n")
    
    print(f"Data: {len(candles_1m):,} 1m candles -> {len(candles):,} {timeframe} candles")
    print(f"Method: Precise 1m exit simulation\n")
    
    total_trades = len(trades)
    if total_trades > 0:
        win_rate = (wins / total_trades) * 100
        avg_win = statistics.fmean([t['net_pnl'] for t in trades if t['net_pnl'] > 0]) if wins > 0 else 0
        avg_loss = statistics.fmean([t['net_pnl'] for t in trades if t['net_pnl'] < 0]) if losses > 0 else 0
        
        win_pnl = sum([t['net_pnl'] for t in trades if t['net_pnl'] > 0])
        loss_pnl = abs(sum([t['net_pnl'] for t in trades if t['net_pnl'] < 0]))
        profit_factor = abs(win_pnl / loss_pnl) if loss_pnl > 0 else float('inf')
        
        print(f"Total Trades: {total_trades}")
        print(f"Wins: {wins} | Losses: {losses}")
        print(f"Win Rate: {win_rate:.1f}%")
        print(f"Total PnL (Net): {total_pnl:.4f} USDT")
        print(f"Total PnL (Gross, No Fees): {total_gross_pnl:.4f} USDT")
        print(f"Total Fees Paid: {total_fees:.4f} USDT")
        print(f"Average Win: {avg_win:.4f} USDT")
        print(f"Average Loss: {avg_loss:.4f} USDT")
        print(f"Profit Factor: {profit_factor:.2f}")
        
        if total_trades > 1:
            pnl_values = [t['net_pnl'] for t in trades]
            std_dev = statistics.stdev(pnl_values)
            avg_pnl = statistics.fmean(pnl_values)
            t_stat = avg_pnl / (std_dev / math.sqrt(total_trades)) if std_dev > 0 else 0
            print(f"t-statistic: {t_stat:.2f}")
            print(f"Std Deviation: {std_dev:.4f} USDT")
        
        # Exit breakdown
        tp_exits = sum(1 for t in trades if t['exit_reason'] == 'TP')
        sl_exits = sum(1 for t in trades if t['exit_reason'] == 'SL')
        print(f"\nExit Breakdown: {tp_exits} TP ({tp_exits/total_trades*100:.1f}%) | {sl_exits} SL ({sl_exits/total_trades*100:.1f}%)")
        
        print(f"\nROI: {(total_pnl / EQUITY_USDT) * 100:.2f}%")
        
        # Show sample trades
        print(f"\n{'='*60}")
        print("SAMPLE TRADES (Last 10)")
        print(f"{'='*60}")
        for trade in trades[-10:]:
            pnl_str = f"+{trade['net_pnl']:.4f}" if trade['net_pnl'] > 0 else f"{trade['net_pnl']:.4f}"
            print(f"  {trade['side'].upper():5} | Entry: {trade['entry_price']:.6f} | Exit: {trade['exit_price']:.6f} | {trade['exit_reason']} | PnL: {pnl_str}")
    else:
        print("No trades executed during backtest period.")
    
    print(f"\n{'='*60}\n")


if __name__ == "__main__":
    run_backtest(SYMBOL, TIMEFRAME, days=50)
