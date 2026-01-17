import os
import statistics
import time
import math
import random
from typing import Optional, Tuple, List
from collections import deque

import ccxt
from dotenv import load_dotenv

load_dotenv()

# Import configuration from config.py
import config

# API keys must be in .env file (not in config.py for security)
API_KEY = os.getenv("BINANCE_API_KEY")
API_SECRET = os.getenv("BINANCE_API_SECRET")

# Import all trading parameters from config.py
# Allow .env to override config values for backwards compatibility
SYMBOL = os.getenv("SYMBOL", config.SYMBOL)
TIMEFRAME = os.getenv("TIMEFRAME", config.TIMEFRAME)
LOOKBACK_DAYS = int(os.getenv("LOOKBACK_DAYS", str(config.LOOKBACK_DAYS)))
ORDER_SIZE_USDT = float(os.getenv("ORDER_SIZE_USDT", str(config.ORDER_SIZE_USDT)))
LEVERAGE = int(os.getenv("LEVERAGE", str(config.LEVERAGE)))
SLEEP_SECONDS = int(os.getenv("SLEEP_SECONDS", str(config.SLEEP_SECONDS)))
DRY_RUN = os.getenv("DRY_RUN", str(config.DRY_RUN).lower()).lower() in ("true", "1", "yes")
USE_TESTNET = os.getenv("USE_TESTNET", str(config.USE_TESTNET).lower()).lower() in ("true", "1", "yes")

# Volatility calculation
VOLATILITY_METHOD = os.getenv("VOLATILITY_METHOD", config.VOLATILITY_METHOD).lower()
ATR_PERIOD = int(os.getenv("ATR_PERIOD", str(config.ATR_PERIOD)))
# MEDIAN_PERIOD: 0 means use all candles, None means use ATR_PERIOD
if config.MEDIAN_PERIOD == 0:
    MEDIAN_PERIOD = None  # 0 means use all data
elif config.MEDIAN_PERIOD is None:
    MEDIAN_PERIOD = ATR_PERIOD  # Default: use same as ATR for consistency
else:
    MEDIAN_PERIOD = config.MEDIAN_PERIOD

# Entry/Exit parameters
ENTRY_TRIGGER_DIVISOR = float(os.getenv("ENTRY_TRIGGER_DIVISOR", str(config.ENTRY_TRIGGER_DIVISOR)))
ENTRY_TRIGGER_ATR_MULT = float(os.getenv("ENTRY_TRIGGER_ATR_MULT", str(config.ENTRY_TRIGGER_ATR_MULT)))
SL_MULTIPLIER = float(os.getenv("SL_MULTIPLIER", str(config.SL_MULTIPLIER)))
SL_ATR_MULT = float(os.getenv("SL_ATR_MULT", str(config.SL_ATR_MULT)))
TP_MEDIAN_MULT = float(os.getenv("TP_MEDIAN_MULT", str(config.TP_MEDIAN_MULT)))
TP_ATR_MULT = float(os.getenv("TP_ATR_MULT", str(config.TP_ATR_MULT)))

# Filters
USE_TREND_FILTER = os.getenv("USE_TREND_FILTER", str(config.USE_TREND_FILTER).lower()).lower() in ("true", "1", "yes")
EMA_PERIOD = int(os.getenv("EMA_PERIOD", str(config.EMA_PERIOD)))
USE_VWAP_FILTER = os.getenv("USE_VWAP_FILTER", str(config.USE_VWAP_FILTER).lower()).lower() in ("true", "1", "yes")
USE_VOLUME_FILTER = os.getenv("USE_VOLUME_FILTER", str(config.USE_VOLUME_FILTER).lower()).lower() in ("true", "1", "yes")
VOLUME_MULTIPLIER = float(os.getenv("VOLUME_MULTIPLIER", str(config.VOLUME_MULTIPLIER)))
VOLUME_PERIOD = int(os.getenv("VOLUME_PERIOD", str(config.VOLUME_PERIOD)))
MIN_AVG_VOLUME_USDT = float(os.getenv("MIN_AVG_VOLUME_USDT", str(config.MIN_AVG_VOLUME_USDT)))

# Position sizing
USE_ATR_SIZING = os.getenv("USE_ATR_SIZING", str(config.USE_ATR_SIZING).lower()).lower() in ("true", "1", "yes")
RISK_PERCENT = float(os.getenv("RISK_PERCENT", str(config.RISK_PERCENT)))
EQUITY_USDT = float(os.getenv("EQUITY_USDT", str(config.EQUITY_USDT)))

# Trade limits
COOLDOWN_CANDLES = int(os.getenv("COOLDOWN_CANDLES", str(config.COOLDOWN_CANDLES)))
MAX_TRADES_PER_HOUR = int(os.getenv("MAX_TRADES_PER_HOUR", str(config.MAX_TRADES_PER_HOUR)))
MAX_TRADES_PER_DAY = int(os.getenv("MAX_TRADES_PER_DAY", str(config.MAX_TRADES_PER_DAY)))

# Trailing stop
USE_TRAILING_STOP = os.getenv("USE_TRAILING_STOP", str(config.USE_TRAILING_STOP).lower()).lower() in ("true", "1", "yes")
TRAILING_STOP_ACTIVATION = float(os.getenv("TRAILING_STOP_ACTIVATION", str(config.TRAILING_STOP_ACTIVATION)))
TRAILING_STOP_DISTANCE = float(os.getenv("TRAILING_STOP_DISTANCE", str(config.TRAILING_STOP_DISTANCE)))

# Other
ILLIQUID_SL_MULTIPLIER = float(os.getenv("ILLIQUID_SL_MULTIPLIER", str(config.ILLIQUID_SL_MULTIPLIER)))

# Optional web dashboard widget (opens in browser window)
USE_DASHBOARD = os.getenv("USE_DASHBOARD", str(config.USE_DASHBOARD).lower()).lower() in ("true", "1", "yes")
if USE_DASHBOARD:
    try:
        from web_dashboard import web_dashboard
        DASHBOARD_AVAILABLE = True
        web_dashboard.start()  # Start web server and open browser
    except ImportError:
        print("Warning: Web dashboard not available. Install flask: pip install flask")
        DASHBOARD_AVAILABLE = False
else:
    DASHBOARD_AVAILABLE = False


# Simulated position state for dry-run mode
class SimulatedPosition:
    def __init__(self):
        self.side: Optional[str] = None  # "long" or "short"
        self.entry_price: float = 0.0
        self.amount: float = 0.0
        self.tp_price: float = 0.0
        self.sl_price: float = 0.0
        self.initial_sl_price: float = 0.0  # Original SL for trailing stop reference
        self.pnl: float = 0.0  # Net PnL (after fees & slippage)
        self.gross_pnl: float = 0.0  # Gross PnL (no fees, no slippage)
        self.trailing_active: bool = False
        self.highest_price: float = 0.0  # For long positions
        self.lowest_price: float = float('inf')  # For short positions
        self.atr_value: float = 0.0  # ATR for trailing stop distance

    def is_open(self) -> bool:
        return self.side is not None

    def open(self, side: str, entry_price: float, amount: float, tp_price: float, sl_price: float, atr_value: float = 0.0):
        self.side = side
        self.entry_price = entry_price
        self.amount = amount
        self.tp_price = tp_price
        self.sl_price = sl_price
        self.initial_sl_price = sl_price
        self.atr_value = atr_value
        self.trailing_active = False
        self.highest_price = entry_price if side == "long" else 0.0
        self.lowest_price = entry_price if side == "short" else float('inf')
        print(f"[DRY-RUN] Opened {side} @ {entry_price:.4f}, size {amount:.6f}, TP {tp_price:.4f}, SL {sl_price:.4f}")

    def check_exit(self, current_price: float) -> bool:
        if not self.is_open():
            return False

        # Update highest/lowest prices for trailing stop
        if self.side == "long":
            self.highest_price = max(self.highest_price, current_price)
        else:  # short
            self.lowest_price = min(self.lowest_price, current_price)

        # Check if trailing stop should activate (50% of TP reached)
        if USE_TRAILING_STOP and not self.trailing_active:
            if self.side == "long":
                tp_progress = (current_price - self.entry_price) / (self.tp_price - self.entry_price)
            else:  # short
                tp_progress = (self.entry_price - current_price) / (self.entry_price - self.tp_price)
            
            if tp_progress >= TRAILING_STOP_ACTIVATION:
                self.trailing_active = True
                print(f"[DRY-RUN] Trailing stop activated at {tp_progress*100:.1f}% of TP")
        
        # Update trailing stop if active
        if USE_TRAILING_STOP and self.trailing_active and self.atr_value > 0:
            trailing_distance = (self.atr_value / 100) * current_price * TRAILING_STOP_DISTANCE
            
            if self.side == "long":
                # Trailing stop follows price up, never down
                new_sl = self.highest_price - trailing_distance
                if new_sl > self.sl_price:
                    self.sl_price = new_sl
                    print(f"[DRY-RUN] Trailing SL updated to {self.sl_price:.4f}")
            else:  # short
                # Trailing stop follows price down, never up
                new_sl = self.lowest_price + trailing_distance
                if new_sl < self.sl_price or self.sl_price == self.initial_sl_price:
                    self.sl_price = new_sl
                    print(f"[DRY-RUN] Trailing SL updated to {self.sl_price:.4f}")

        hit_tp = False
        hit_sl = False

        if self.side == "long":
            hit_tp = current_price >= self.tp_price
            hit_sl = current_price <= self.sl_price
        else:  # short
            hit_tp = current_price <= self.tp_price
            hit_sl = current_price >= self.sl_price

        if hit_tp or hit_sl:
            # Realistic random slippage - can be positive or negative, averages near zero
            # TP slippage: small random range (-0.02% to +0.02%), slight negative bias
            # SL slippage: wider range (-0.15% to +0.05%), negative bias due to gaps
            if hit_tp:
                # TP: random slippage between -0.02% and +0.01% (slight negative bias)
                slippage_pct = random.uniform(-0.02, 0.01) / 100
            else:  # SL
                # SL: random slippage between -0.15% and +0.05% (negative bias, can gap)
                slippage_pct = random.uniform(-0.15, 0.05) / 100
            
            if self.side == "long":
                if hit_tp:
                    fill_price = self.tp_price * (1 + slippage_pct)
                else:
                    fill_price = self.sl_price * (1 + slippage_pct)
            else:  # short
                if hit_tp:
                    fill_price = self.tp_price * (1 - slippage_pct)
                else:
                    fill_price = self.sl_price * (1 - slippage_pct)

            # Calculate gross PnL (perfect fills, no slippage, no fees)
            if hit_tp:
                perfect_exit_price = self.tp_price
            else:
                perfect_exit_price = self.sl_price
            
            if self.side == "long":
                gross_pnl_perfect = (perfect_exit_price - self.entry_price) * self.amount
                gross_pnl_with_slippage = (fill_price - self.entry_price) * self.amount
            else:
                gross_pnl_perfect = (self.entry_price - perfect_exit_price) * self.amount
                gross_pnl_with_slippage = (self.entry_price - fill_price) * self.amount

            # Binance Futures fees: 0.04% taker fee per trade (market orders)
            # Entry fee + Exit fee = 0.08% total round trip
            entry_fee = self.entry_price * self.amount * 0.0004  # 0.04% entry
            exit_fee = fill_price * self.amount * 0.0004  # 0.04% exit
            total_fees = entry_fee + exit_fee

            # Net PnL after fees and slippage
            net_pnl = gross_pnl_with_slippage - total_fees
            self.pnl += net_pnl
            self.gross_pnl += gross_pnl_perfect

            exit_reason = "TP" if hit_tp else "SL"
            
            # Prepare trade details for history
            trade_details = {
                'side': self.side,
                'entry_price': self.entry_price,
                'exit_price': fill_price,
                'exit_reason': exit_reason,
                'amount': self.amount,
                'tp_price': self.tp_price,
                'sl_price': self.sl_price,
                'gross_pnl': gross_pnl_with_slippage,
                'fees': total_fees,
                'slippage_pct': slippage_pct * 100
            }
            
            # Track trade statistics
            trade_stats.add_trade(net_pnl, trade_details)
            stats = trade_stats.get_stats()
            
            # Quick stats summary after each trade
            if stats:
                wr_str = f"WR: {stats['win_rate']*100:.1f}%"
                trades_str = f"Trades: {stats['total_trades']}"
                print(f"[DRY-RUN] Closed {self.side} @ {fill_price:.4f} ({exit_reason}) | Gross PnL: {self.gross_pnl:.4f} USDT | Net PnL: {self.pnl:.4f} USDT | Fees: {total_fees:.4f} USDT | {wr_str} | {trades_str}")
                
                # Print full stats every 10 trades
                if stats['total_trades'] % 10 == 0:
                    trade_stats.print_stats()
            else:
                print(f"[DRY-RUN] Closed {self.side} @ {fill_price:.4f} ({exit_reason}) | Gross PnL: {self.gross_pnl:.4f} USDT | Net PnL: {self.pnl:.4f} USDT | Fees: {total_fees:.4f} USDT")
            
            self.side = None
            self.amount = 0.0
            return True
        return False


sim_position = SimulatedPosition()


class TradeStats:
    """Track trade statistics and calculate statistical significance"""
    def __init__(self):
        self.trades: List[float] = []  # List of net PnL per trade
        self.gross_pnl_trades: List[float] = []  # List of gross PnL (no fees) per trade
        self.trade_history: List[dict] = []  # Full trade history with details
        self.wins: int = 0
        self.losses: int = 0
        self.total_trades: int = 0
        self.win_pnl: List[float] = []
        self.loss_pnl: List[float] = []
        
    def add_trade(self, net_pnl: float, trade_details: Optional[dict] = None):
        """Record a completed trade"""
        self.trades.append(net_pnl)
        self.total_trades += 1
        if net_pnl > 0:
            self.wins += 1
            self.win_pnl.append(net_pnl)
        else:
            self.losses += 1
            self.loss_pnl.append(net_pnl)
        
        # Track gross PnL (no fees)
        if trade_details and 'gross_pnl' in trade_details:
            self.gross_pnl_trades.append(trade_details['gross_pnl'])
        
        # Store full trade history (keep last 100 trades)
        if trade_details:
            trade_details['net_pnl'] = net_pnl
            trade_details['timestamp'] = time.time()
            self.trade_history.append(trade_details)
            if len(self.trade_history) > 100:  # Keep last 100 trades
                self.trade_history.pop(0)
    
    def get_trade_history(self, limit: int = 20) -> List[dict]:
        """Get recent trade history"""
        return self.trade_history[-limit:] if self.trade_history else []
    
    def get_stats(self) -> dict:
        """Calculate comprehensive statistics"""
        if self.total_trades == 0:
            return {}
        
        win_rate = self.wins / self.total_trades if self.total_trades > 0 else 0
        avg_win = statistics.fmean(self.win_pnl) if self.win_pnl else 0
        avg_loss = statistics.fmean(self.loss_pnl) if self.loss_pnl else 0
        profit_factor = abs(sum(self.win_pnl) / sum(self.loss_pnl)) if self.loss_pnl and sum(self.loss_pnl) != 0 else 0
        
        total_pnl = sum(self.trades)
        total_gross_pnl = sum(self.gross_pnl_trades) if self.gross_pnl_trades else total_pnl
        avg_pnl_per_trade = statistics.fmean(self.trades) if self.trades else 0
        
        # Standard deviation for statistical tests
        std_dev = statistics.stdev(self.trades) if len(self.trades) > 1 else 0
        
        # Statistical significance: t-test for mean > 0
        # t = (mean - 0) / (std / sqrt(n))
        if std_dev > 0 and self.total_trades > 1:
            t_stat = avg_pnl_per_trade / (std_dev / math.sqrt(self.total_trades))
            # Rough significance: t > 2 is ~95% confidence, t > 3 is ~99%
            is_significant = t_stat > 2.0
            confidence_level = "High" if t_stat > 3.0 else "Medium" if t_stat > 2.0 else "Low"
        else:
            t_stat = 0
            is_significant = False
            confidence_level = "Insufficient data"
        
        # Minimum sample size for reliable results (need at least 30 trades)
        min_sample_size = 30
        has_enough_samples = self.total_trades >= min_sample_size
        
        return {
            "total_trades": self.total_trades,
            "wins": self.wins,
            "losses": self.losses,
            "win_rate": win_rate,
            "total_pnl": total_pnl,
            "total_gross_pnl": total_gross_pnl,
            "avg_pnl_per_trade": avg_pnl_per_trade,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "profit_factor": profit_factor,
            "t_statistic": t_stat,
            "is_significant": is_significant,
            "confidence_level": confidence_level,
            "has_enough_samples": has_enough_samples,
            "std_dev": std_dev,
        }
    
    def print_stats(self):
        """Print formatted statistics"""
        stats = self.get_stats()
        if not stats:
            print("No trades completed yet.")
            return
        
        print("\n" + "="*60)
        print("TRADE STATISTICS")
        print("="*60)
        print(f"Total Trades: {stats['total_trades']} | Wins: {stats['wins']} | Losses: {stats['losses']}")
        print(f"Win Rate: {stats['win_rate']*100:.1f}%")
        print(f"Total PnL (Net): {stats['total_pnl']:.4f} USDT")
        print(f"Total PnL (Gross, No Fees): {stats.get('total_gross_pnl', stats['total_pnl']):.4f} USDT")
        print(f"Avg PnL per Trade: {stats['avg_pnl_per_trade']:.4f} USDT")
        print(f"Avg Win: {stats['avg_win']:.4f} USDT | Avg Loss: {stats['avg_loss']:.4f} USDT")
        print(f"Profit Factor: {stats['profit_factor']:.2f}")
        print(f"Std Deviation: {stats['std_dev']:.4f} USDT")
        print("-"*60)
        print("STATISTICAL SIGNIFICANCE:")
        if not stats['has_enough_samples']:
            print(f"⚠️  Need at least 30 trades for reliable results (currently {stats['total_trades']})")
        else:
            print(f"t-statistic: {stats['t_statistic']:.2f}")
            print(f"Confidence: {stats['confidence_level']}")
            if stats['is_significant']:
                print("✅ Results are statistically significant (likely not random)")
            else:
                print("⚠️  Results may be due to chance (not statistically significant)")
        print("="*60 + "\n")


trade_stats = TradeStats()


def init_exchange() -> ccxt.binanceusdm:
    # Configure exchange for testnet or mainnet
    exchange_config = {
        "enableRateLimit": True,
        "options": {"defaultType": "future"},
    }
    
    # For dry-run, don't pass API keys at all so ccxt uses public endpoints only
    if DRY_RUN:
        exchange = ccxt.binanceusdm(exchange_config)
    else:
        # Live/Demo mode requires valid API keys
        if not API_KEY or not API_SECRET:
            raise RuntimeError(
                "LIVE/DEMO mode requires API keys. Set BINANCE_API_KEY and BINANCE_API_SECRET in .env, "
                "or set DRY_RUN=true to simulate trades without API keys."
            )
        
        # Configure exchange with API keys
        exchange_config["apiKey"] = API_KEY
        exchange_config["secret"] = API_SECRET
        exchange = ccxt.binanceusdm(exchange_config)
        
        # Configure testnet URLs if USE_TESTNET=true
        if USE_TESTNET:
            exchange.urls['api'] = {
                'fapiPublic': 'https://testnet.binancefuture.com/fapi/v1',
                'fapiPrivate': 'https://testnet.binancefuture.com/fapi/v1',
                'fapiPublicV2': 'https://testnet.binancefuture.com/fapi/v2',
                'fapiPrivateV2': 'https://testnet.binancefuture.com/fapi/v2',
                'fapiPublicV3': 'https://testnet.binancefuture.com/fapi/v3',
                'fapiPrivateV3': 'https://testnet.binancefuture.com/fapi/v3',
            }
            exchange.hostname = 'testnet.binancefuture.com'
            # Testnet doesn't support sapi endpoints, so skip currency fetching
            exchange.options['fetchCurrencies'] = False
            print("Configured for Binance Futures TESTNET (testnet.binancefuture.com)")
        
        # Try to set leverage and verify API keys work
        try:
            exchange.set_leverage(LEVERAGE, SYMBOL)
        except Exception as e:
            error_str = str(e)
            if "Invalid Api-Key" in error_str or "AuthenticationError" in str(type(e).__name__):
                network = "TESTNET/DEMO" if USE_TESTNET else "MAINNET"
                raise RuntimeError(
                    f"Invalid API keys for {network}. Error: {e}\n"
                    f"Please check your BINANCE_API_KEY and BINANCE_API_SECRET in .env.\n"
                    f"If using demo keys from demo.binance.com, set USE_TESTNET=true\n"
                    "Or set DRY_RUN=true to simulate trades without API keys."
                )
            elif "NotSupported" in error_str or "sandbox" in error_str.lower():
                # Sandbox mode deprecated, continue anyway
                print(f"Note: Sandbox mode deprecated by ccxt, but continuing with testnet config...")
            else:
                print(f"Warning: Could not set leverage: {e}")

    mode = "DRY-RUN (simulated)" if DRY_RUN else "LIVE"
    network = "TESTNET (testnet.binancefuture.com)" if USE_TESTNET else "MAINNET/DEMO (api.binance.com)"
    print(f"Running in {mode} mode | Network: {network} | Symbol: {SYMBOL} | Leverage: {LEVERAGE}x")
    
    # Pre-load markets (required for fetching data)
    try:
        exchange.load_markets()
    except Exception as e:
        if not DRY_RUN and ("Invalid Api-Key" in str(e) or "AuthenticationError" in str(type(e).__name__)):
            raise RuntimeError(
                f"Invalid API keys. Error: {e}\n"
                "Please check your BINANCE_API_KEY and BINANCE_API_SECRET in .env, "
                "or set DRY_RUN=true to simulate trades without API keys."
            )
        else:
            print(f"Warning: Could not load markets: {e}")
    
    return exchange


def get_min_lookback_days_for_period(period: int) -> int:
    """Calculate minimum LOOKBACK_DAYS needed for a given period"""
    timeframe_candles_per_day = {
        "1m": 1440, "5m": 288, "15m": 96, "30m": 48,
        "1h": 24, "4h": 6, "1d": 1
    }
    candles_per_day = timeframe_candles_per_day.get(TIMEFRAME, 24)
    return math.ceil((period + 1) / candles_per_day)


def calculate_atr_from_candles(candles: List[List], period: int, current_price: Optional[float] = None) -> Optional[float]:
    """Calculate Average True Range (ATR) from candle data (pure function for backtesting)"""
    if len(candles) < period + 1:
        return None
    
    true_ranges = []
    for i in range(1, len(candles)):
        high = candles[i][2]
        low = candles[i][3]
        prev_close = candles[i-1][4]
        
        tr = max(
            high - low,
            abs(high - prev_close),
            abs(low - prev_close)
        )
        true_ranges.append(tr)
    
    if len(true_ranges) < period:
        return None
    
    recent_trs = true_ranges[-period:]
    atr = statistics.fmean(recent_trs)
    
    # Convert to percentage of current price
    if current_price is None:
        current_price = candles[-1][4]
    if current_price > 0:
        return (atr / current_price) * 100
    return None


def calculate_atr(exchange: ccxt.binanceusdm, period: int = 14) -> Optional[float]:
    """Calculate Average True Range (ATR) - Live trading version"""
    since = exchange.milliseconds() - LOOKBACK_DAYS * 24 * 60 * 60 * 1000
    candles = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, since=since)
    
    if len(candles) < period + 1:
        min_days = get_min_lookback_days_for_period(period)
        print(f"Warning: Not enough candles for ATR({period}). Need at least {period + 1} candles.")
        print(f"  Current: LOOKBACK_DAYS={LOOKBACK_DAYS} ({len(candles)} candles with {TIMEFRAME} timeframe)")
        print(f"  Recommended: LOOKBACK_DAYS >= {min_days} for ATR_PERIOD={period}")
        return None
    
    return calculate_atr_from_candles(candles, period)


def calculate_median_abs_move_from_candles(candles: List[List], period: Optional[int] = None) -> Optional[float]:
    """Calculate median absolute body movement from candle data (pure function for backtesting)"""
    if period:
        if len(candles) < period:
            return None
        candles = candles[-period:]
    
    moves = []
    for candle in candles:
        opened = candle[1]
        closed = candle[4]
        if opened:
            move = abs((closed - opened) / opened * 100)
            moves.append(move)
    
    if not moves:
        return None
    
    return statistics.median(moves)


def calculate_median_abs_move(exchange: ccxt.binanceusdm, period: Optional[int] = None) -> Optional[float]:
    """Calculate median absolute body movement - Live trading version"""
    since = exchange.milliseconds() - LOOKBACK_DAYS * 24 * 60 * 60 * 1000
    candles = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, since=since)
    
    return calculate_median_abs_move_from_candles(candles, period)


def calculate_ema_from_candles(candles: List[List], period: int) -> Tuple[Optional[float], Optional[float]]:
    """Calculate EMA and its slope from candle data (pure function for backtesting)"""
    if len(candles) < period:
        return None, None
    
    # Calculate EMA
    multiplier = 2.0 / (period + 1)
    ema = candles[period-1][4]  # Start with SMA
    
    for i in range(period, len(candles)):
        close = candles[i][4]
        ema = (close - ema) * multiplier + ema
    
    # Calculate slope (change over last few candles)
    ema_values = []
    temp_ema = candles[period-1][4]
    for i in range(period, len(candles)):
        close = candles[i][4]
        temp_ema = (close - temp_ema) * multiplier + temp_ema
        ema_values.append(temp_ema)
    
    if len(ema_values) >= 3:
        slope = (ema_values[-1] - ema_values[-3]) / ema_values[-3] * 100
    else:
        slope = 0.0
    
    return ema, slope


def calculate_ema(exchange: ccxt.binanceusdm, period: int) -> Tuple[Optional[float], Optional[float]]:
    """Calculate EMA and its slope - Live trading version"""
    since = exchange.milliseconds() - LOOKBACK_DAYS * 24 * 60 * 60 * 1000
    candles = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, since=since)
    
    return calculate_ema_from_candles(candles, period)


def calculate_vwap(exchange: ccxt.binanceusdm) -> Optional[float]:
    """Calculate Volume Weighted Average Price for current day"""
    # Get recent candles (last 24 hours worth)
    timeframe_ms = {
        "1m": 60000, "5m": 300000, "15m": 900000, "30m": 1800000,
        "1h": 3600000, "4h": 14400000, "1d": 86400000
    }
    
    tf_ms = timeframe_ms.get(TIMEFRAME, 3600000)
    candles_needed = int(86400000 / tf_ms) + 10  # 24h + buffer
    
    candles = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, limit=candles_needed)
    
    if len(candles) < 2:
        return None
    
    total_pv = 0.0  # Price * Volume
    total_volume = 0.0
    
    for candle in candles:
        high = candle[2]
        low = candle[3]
        close = candle[4]
        volume = candle[5]
        
        typical_price = (high + low + close) / 3
        total_pv += typical_price * volume
        total_volume += volume
    
    if total_volume > 0:
        return total_pv / total_volume
    return None


def calculate_avg_volume_from_candles(candles: List[List], period: int = 20) -> Optional[float]:
    """Calculate average volume from candle data (pure function for backtesting)"""
    if len(candles) < period:
        return None
    
    volumes = []
    for candle in candles[-period:]:
        volume = candle[5]
        if volume > 0:
            volumes.append(volume)
    
    if volumes:
        return statistics.fmean(volumes)
    return None


def calculate_avg_volume(exchange: ccxt.binanceusdm, period: int = 20) -> Optional[float]:
    """Calculate average volume over period - Live trading version"""
    candles = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, limit=period + 5)
    
    return calculate_avg_volume_from_candles(candles, period)


def get_24h_volume_usdt(exchange: ccxt.binanceusdm) -> Optional[float]:
    """Get 24h volume in USDT"""
    try:
        ticker = exchange.fetch_ticker(SYMBOL)
        volume = ticker.get("quoteVolume")  # Volume in quote currency (USDT)
        return volume if volume else None
    except Exception:
        return None


def fetch_volatility_metrics(exchange: ccxt.binanceusdm) -> dict:
    """Calculate volatility metrics using selected method"""
    metrics = {
        "median": None,
        "atr": None,
        "mean": None,
        "entry_trigger": None,
        "tp": None,
        "sl": None,
    }
    
    # Calculate all metrics
    # Median uses same period as ATR by default for consistency
    # Set MEDIAN_PERIOD=0 in .env to use all LOOKBACK_DAYS data instead
    metrics["median"] = calculate_median_abs_move(exchange, period=MEDIAN_PERIOD)
    metrics["atr"] = calculate_atr(exchange, ATR_PERIOD)
    
    # Mean uses all available data from LOOKBACK_DAYS (for fallback/comparison)
    since = exchange.milliseconds() - LOOKBACK_DAYS * 24 * 60 * 60 * 1000
    candles = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, since=since)
    moves = []
    for candle in candles:
        opened = candle[1]
        closed = candle[4]
        if opened:
            move = abs((closed - opened) / opened * 100)
            moves.append(move)
    metrics["mean"] = statistics.fmean(moves) if moves else None
    
    # Select volatility value based on method
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        volatility = metrics["atr"]
    elif VOLATILITY_METHOD == "median" and metrics["median"]:
        volatility = metrics["median"]
    else:
        volatility = metrics["mean"]
    
    if volatility is None:
        return metrics
    
    # Calculate entry trigger
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        entry_from_atr = metrics["atr"] * ENTRY_TRIGGER_ATR_MULT
        entry_from_divisor = volatility / ENTRY_TRIGGER_DIVISOR
        metrics["entry_trigger"] = max(entry_from_atr, entry_from_divisor)
    else:
        metrics["entry_trigger"] = volatility / ENTRY_TRIGGER_DIVISOR
    
    # Calculate TP
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        metrics["tp"] = metrics["atr"] * TP_ATR_MULT
    elif metrics["median"]:
        metrics["tp"] = metrics["median"] * TP_MEDIAN_MULT
    else:
        metrics["tp"] = volatility * TP_MEDIAN_MULT
    
    # Calculate SL
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        sl_from_atr = metrics["atr"] * SL_ATR_MULT
        sl_from_entry = metrics["entry_trigger"] * SL_MULTIPLIER
        metrics["sl"] = max(sl_from_atr, sl_from_entry)
    else:
        metrics["sl"] = metrics["entry_trigger"] * SL_MULTIPLIER
    
    return metrics


def fetch_avg_abs_move(exchange: ccxt.binanceusdm) -> Optional[float]:
    """Legacy function - kept for compatibility, use fetch_volatility_metrics instead"""
    metrics = fetch_volatility_metrics(exchange)
    if VOLATILITY_METHOD == "atr" and metrics["atr"]:
        return metrics["atr"]
    elif metrics["median"]:
        return metrics["median"]
    return metrics["mean"]


def current_candle_move(
    exchange: ccxt.binanceusdm,
) -> Tuple[float, float, float, int, float, float, float]:
    """Returns: move_pct, open_price, last_price, candle_open_time, volume, high, low"""
    candles = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, limit=2)
    current = candles[-1]
    open_price = current[1]
    high_price = current[2]
    low_price = current[3]
    candle_open_time = current[0]
    volume = current[5]
    
    ticker = exchange.fetch_ticker(SYMBOL)
    last_price = ticker["last"]
    move_pct = (last_price - open_price) / open_price * 100
    
    return move_pct, open_price, last_price, candle_open_time, volume, high_price, low_price


class LivePositionTracker:
    """Track live position state for trailing stop and failsafe."""
    def __init__(self):
        self.entry_price: float = 0.0
        self.tp_price: float = 0.0
        self.sl_price: float = 0.0
        self.initial_sl_price: float = 0.0
        self.side: Optional[str] = None
        self.amount: float = 0.0
        self.highest_price: float = 0.0
        self.lowest_price: float = float('inf')
        self.trailing_active: bool = False
        self.atr_value: float = 0.0
        self.sl_order_id: Optional[str] = None
    
    def open(self, side: str, entry_price: float, amount: float, tp_price: float, sl_price: float, atr_value: float = 0.0):
        self.side = side
        self.entry_price = entry_price
        self.amount = amount
        self.tp_price = tp_price
        self.sl_price = sl_price
        self.initial_sl_price = sl_price
        self.atr_value = atr_value
        self.trailing_active = False
        self.highest_price = entry_price if side == "long" else 0.0
        self.lowest_price = entry_price if side == "short" else float('inf')
        self.sl_order_id = None
    
    def clear(self):
        self.side = None
        self.entry_price = 0.0
        self.amount = 0.0
        self.tp_price = 0.0
        self.sl_price = 0.0
        self.initial_sl_price = 0.0
        self.highest_price = 0.0
        self.lowest_price = float('inf')
        self.trailing_active = False
        self.atr_value = 0.0
        self.sl_order_id = None
    
    def is_open(self) -> bool:
        return self.side is not None


# Global live position tracker
live_position = LivePositionTracker()

# Max loss failsafe - close position if loss exceeds this percentage
MAX_LOSS_FAILSAFE_PCT = float(os.getenv("MAX_LOSS_FAILSAFE_PCT", str(config.MAX_LOSS_FAILSAFE_PCT)))


def has_position(exchange: ccxt.binanceusdm) -> Tuple[bool, Optional[str], float]:
    """Check if there's an open position. Returns (has_position, side, amount)."""
    if DRY_RUN:
        if sim_position.is_open():
            return True, sim_position.side, sim_position.amount
        return False, None, 0.0

    # Also check live_position tracker as backup
    if live_position.is_open():
        # Tracker says we have a position - verify with exchange but be cautious
        pass
    
    try:
        positions = exchange.fetch_positions([SYMBOL])
        for p in positions:
            amt = float(p.get("contracts") or p.get("positionAmt") or 0)
            if amt != 0:
                side = "long" if amt > 0 else "short"
                return True, side, abs(amt)
        return False, None, 0.0
    except Exception as e:
        print(f"Warning: Could not check positions: {e}")
        # SAFETY: If we can't check AND our tracker says position is open, assume position exists
        if live_position.is_open():
            print("  -> Using live_position tracker as fallback (position assumed open)")
            return True, live_position.side, live_position.amount
        # If tracker also says no position, still be cautious - assume position might exist
        print("  -> Cannot verify position status - assuming position exists for safety")
        return True, None, 0.0  # Return True to prevent new entries


def get_position_pnl_pct(exchange: ccxt.binanceusdm, current_price: float) -> Optional[float]:
    """Get the current PnL percentage of the open position."""
    if DRY_RUN:
        if sim_position.is_open():
            if sim_position.side == "long":
                return ((current_price - sim_position.entry_price) / sim_position.entry_price) * 100
            else:
                return ((sim_position.entry_price - current_price) / sim_position.entry_price) * 100
        return None
    
    if live_position.is_open():
        if live_position.side == "long":
            return ((current_price - live_position.entry_price) / live_position.entry_price) * 100
        else:
            return ((live_position.entry_price - current_price) / live_position.entry_price) * 100
    return None


def close_position_market(exchange: ccxt.binanceusdm, side: str, amount: float, reason: str = "") -> bool:
    """Close a position with a market order."""
    if DRY_RUN:
        return False
    
    try:
        close_side = "sell" if side == "long" else "buy"
        order = exchange.create_order(
            SYMBOL,
            type="market",
            side=close_side,
            amount=amount,
            params={"reduceOnly": True}
        )
        print(f"✓ Position closed by market order | {reason}")
        print(f"  Order ID: {order.get('id')} | Price: {order.get('average', order.get('price'))}")
        
        # Cancel any remaining TP/SL orders
        cancel_all_open_orders(exchange)
        
        return True
    except Exception as e:
        print(f"✗ Error closing position: {e}")
        return False


def update_sl_order(exchange: ccxt.binanceusdm, new_sl_price: float, amount: float, side: str) -> bool:
    """Update the stop loss order on the exchange."""
    if DRY_RUN:
        return False
    
    try:
        # Cancel existing SL order
        open_orders = exchange.fetch_open_orders(SYMBOL)
        for order in open_orders:
            if order.get('type', '').upper() in ['STOP_MARKET', 'STOP']:
                try:
                    exchange.cancel_order(order['id'], SYMBOL)
                except Exception:
                    pass
        
        # Place new SL order
        sl_side = "sell" if side == "long" else "buy"
        sl_order = exchange.create_order(
            SYMBOL,
            type="STOP_MARKET",
            side=sl_side,
            amount=amount,
            price=None,
            params={"stopPrice": new_sl_price, "reduceOnly": True},
        )
        live_position.sl_price = new_sl_price
        live_position.sl_order_id = sl_order.get('id')
        print(f"✓ Trailing SL updated to {new_sl_price:.4f}")
        return True
    except Exception as e:
        print(f"✗ Error updating SL order: {e}")
        return False


def check_live_position_management(exchange: ccxt.binanceusdm, current_price: float) -> None:
    """
    Manage live position: trailing stop updates and failsafe max loss.
    This runs every loop iteration when a position is open.
    """
    if DRY_RUN or not live_position.is_open():
        return
    
    # Update highest/lowest price for trailing stop
    if live_position.side == "long":
        live_position.highest_price = max(live_position.highest_price, current_price)
    else:
        live_position.lowest_price = min(live_position.lowest_price, current_price)
    
    # Check PnL for failsafe
    pnl_pct = get_position_pnl_pct(exchange, current_price)
    if pnl_pct is not None and pnl_pct <= -MAX_LOSS_FAILSAFE_PCT:
        print(f"⚠ MAX LOSS FAILSAFE triggered! PnL: {pnl_pct:.2f}%")
        close_position_market(exchange, live_position.side, live_position.amount, 
                              reason=f"Max loss failsafe ({pnl_pct:.2f}%)")
        live_position.clear()
        return
    
    # Check and activate trailing stop
    if USE_TRAILING_STOP and not live_position.trailing_active:
        if live_position.side == "long":
            if live_position.tp_price > live_position.entry_price:
                tp_progress = (current_price - live_position.entry_price) / (live_position.tp_price - live_position.entry_price)
            else:
                tp_progress = 0
        else:  # short
            if live_position.entry_price > live_position.tp_price:
                tp_progress = (live_position.entry_price - current_price) / (live_position.entry_price - live_position.tp_price)
            else:
                tp_progress = 0
        
        if tp_progress >= TRAILING_STOP_ACTIVATION:
            live_position.trailing_active = True
            print(f"✓ Trailing stop activated at {tp_progress*100:.1f}% of TP")
    
    # Update trailing stop on exchange
    if USE_TRAILING_STOP and live_position.trailing_active and live_position.atr_value > 0:
        trailing_distance = (live_position.atr_value / 100) * current_price * TRAILING_STOP_DISTANCE
        
        if live_position.side == "long":
            new_sl = live_position.highest_price - trailing_distance
            # Only update if new SL is higher than current SL
            if new_sl > live_position.sl_price * 1.001:  # 0.1% threshold to avoid tiny updates
                update_sl_order(exchange, new_sl, live_position.amount, live_position.side)
        else:  # short
            new_sl = live_position.lowest_price + trailing_distance
            # Only update if new SL is lower than current SL
            if new_sl < live_position.sl_price * 0.999:
                update_sl_order(exchange, new_sl, live_position.amount, live_position.side)


def cancel_all_open_orders(exchange: ccxt.binanceusdm) -> int:
    """Cancel all open orders for the symbol. Returns number of orders cancelled."""
    if DRY_RUN:
        return 0
    
    try:
        open_orders = exchange.fetch_open_orders(SYMBOL)
        cancelled = 0
        for order in open_orders:
            try:
                exchange.cancel_order(order['id'], SYMBOL)
                cancelled += 1
            except Exception as e:
                print(f"Warning: Could not cancel order {order['id']}: {e}")
        if cancelled > 0:
            print(f"✓ Cancelled {cancelled} old order(s)")
        return cancelled
    except Exception as e:
        print(f"Warning: Could not fetch open orders: {e}")
        return 0


def place_bracket_orders(
    exchange: ccxt.binanceusdm,
    side: str,
    amount: float,
    entry_price: float,
    tp_pct: float,
    sl_pct: float,
    atr_value: float = 0.0,
) -> None:
    if side == "long":
        tp_price = entry_price * (1 + tp_pct / 100)
        sl_price = entry_price * (1 - sl_pct / 100)
        tp_side = "sell"
        sl_side = "sell"
    else:
        tp_price = entry_price * (1 - tp_pct / 100)
        sl_price = entry_price * (1 + sl_pct / 100)
        tp_side = "buy"
        sl_side = "buy"

    if DRY_RUN:
        sim_position.open(side, entry_price, amount, tp_price, sl_price, atr_value)
        return

    # Cancel any leftover orders from previous trades before placing new ones
    cancel_all_open_orders(exchange)

    tp_order = None
    sl_order = None
    
    try:
        tp_order = exchange.create_order(
            SYMBOL,
            type="TAKE_PROFIT_MARKET",
            side=tp_side,
            amount=amount,
            price=None,
            params={"stopPrice": tp_price, "reduceOnly": True},
        )
        print(f"[OK] TP order placed @ {tp_price:.4f} | ID: {tp_order.get('id', 'N/A')}")
    except Exception as e:
        print(f"[ERROR] Failed to place TP order: {e}")
    
    try:
        sl_order = exchange.create_order(
            SYMBOL,
            type="STOP_MARKET",
            side=sl_side,
            amount=amount,
            price=None,
            params={"stopPrice": sl_price, "reduceOnly": True},
        )
        print(f"[OK] SL order placed @ {sl_price:.4f} | ID: {sl_order.get('id', 'N/A')}")
        live_position.sl_order_id = sl_order.get('id')
    except Exception as e:
        print(f"[ERROR] Failed to place SL order: {e}")
    
    # Verify orders were placed
    if not tp_order or not sl_order:
        print("[WARNING] TP/SL orders may not be fully set - check exchange manually!")
        # If SL failed, we're exposed - consider closing the position
        if not sl_order:
            print("[CRITICAL] SL order failed! Position has no stop loss protection!")


REFRESH_INTERVAL_SECONDS = 3600  # Refresh averages every 1 hour


def calculate_position_size(entry_price: float, sl_price: float, metrics: dict) -> float:
    """Calculate position size based on ATR/risk management"""
    if USE_ATR_SIZING and metrics.get("atr"):
        # Risk-based sizing: risk RISK_PERCENT of equity
        risk_amount = EQUITY_USDT * (RISK_PERCENT / 100)
        
        # SL distance in price terms
        sl_distance = abs(entry_price - sl_price)
        if sl_distance > 0:
            # Amount = risk_amount / sl_distance
            amount = risk_amount / sl_distance
            notional = amount * entry_price
            return notional
    # Fallback to fixed size
    return ORDER_SIZE_USDT * LEVERAGE


def check_trend_filter(exchange: ccxt.binanceusdm, side: str) -> bool:
    """Check if trend filter allows entry"""
    if not USE_TREND_FILTER:
        return True
    
    ema, ema_slope = calculate_ema(exchange, EMA_PERIOD)
    if ema is None:
        return True  # If can't calculate, allow trade
    
    ticker = exchange.fetch_ticker(SYMBOL)
    current_price = ticker["last"]
    
    if USE_VWAP_FILTER:
        vwap = calculate_vwap(exchange)
        if vwap:
            if side == "long":
                return current_price > vwap and ema_slope > 0
            else:  # short
                return current_price < vwap and ema_slope < 0
    
    # EMA slope filter
    if side == "long":
        return ema_slope > 0  # EMA rising
    else:  # short
        return ema_slope < 0  # EMA falling


def check_volume_confirmation(exchange: ccxt.binanceusdm, current_volume: float, high: float, low: float, side: str) -> bool:
    """Check volume confirmation"""
    if not USE_VOLUME_FILTER:
        return True
    
    avg_volume = calculate_avg_volume(exchange, VOLUME_PERIOD)
    if avg_volume is None:
        return True  # If can't calculate, allow trade
    
    # Check volume spike
    volume_ok = current_volume >= (avg_volume * VOLUME_MULTIPLIER)
    
    # Check price break (optional confirmation)
    candles = exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, limit=VOLUME_PERIOD + 2)
    if len(candles) < 2:
        return volume_ok
    
    # Check if price broke previous candle high/low
    prev_high = candles[-2][2]
    prev_low = candles[-2][3]
    
    if side == "long":
        price_break = high > prev_high
    else:  # short
        price_break = low < prev_low
    
    return volume_ok or price_break  # Either volume spike OR price break


def trade_loop() -> None:
    exchange = init_exchange()
    
    # Check minimum volume requirement
    volume_24h = get_24h_volume_usdt(exchange)
    if volume_24h and volume_24h < MIN_AVG_VOLUME_USDT:
        print(f"Warning: Symbol {SYMBOL} has low 24h volume ({volume_24h:.0f} USDT < {MIN_AVG_VOLUME_USDT:.0f} USDT)")
        print("Consider using a more liquid symbol or lowering MIN_AVG_VOLUME_USDT")
    
    # Validate LOOKBACK_DAYS is sufficient for selected volatility method
    if VOLATILITY_METHOD == "atr":
        min_days = get_min_lookback_days_for_period(ATR_PERIOD)
        if LOOKBACK_DAYS < min_days:
            print(f"\n⚠️  WARNING: LOOKBACK_DAYS={LOOKBACK_DAYS} may be insufficient for ATR_PERIOD={ATR_PERIOD}")
            print(f"   With {TIMEFRAME} timeframe, you need at least {min_days} days")
            print(f"   Recommended: LOOKBACK_DAYS >= {min_days}\n")
    
    # Fetch volatility metrics
    metrics = fetch_volatility_metrics(exchange)
    if not metrics.get("entry_trigger"):
        raise RuntimeError("Could not calculate volatility metrics.")
    
    # Initialize parameters (will be frozen when trade opens)
    entry_pct = metrics["entry_trigger"]
    tp_pct = metrics["tp"]
    sl_pct = metrics["sl"]
    atr_value = metrics.get("atr", 0.0)
    
    # Adjust SL for illiquid symbols
    if volume_24h and volume_24h < MIN_AVG_VOLUME_USDT:
        sl_pct *= ILLIQUID_SL_MULTIPLIER
        print(f"Using wider SL ({sl_pct:.2f}%) for illiquid symbol")
    
    # Frozen parameters (won't change while position is open)
    frozen_params = {
        "entry_pct": entry_pct,
        "tp_pct": tp_pct,
        "sl_pct": sl_pct,
        "atr_value": atr_value,
    }
    
    print(f"Volatility Method: {VOLATILITY_METHOD.upper()}")
    if metrics.get("median"):
        print(f"Median abs move: {metrics['median']:.2f}%")
    if metrics.get("atr"):
        print(f"ATR({ATR_PERIOD}): {metrics['atr']:.2f}%")
    print(f"Entry trigger: {entry_pct:.2f}% | TP: {tp_pct:.2f}% | SL: {sl_pct:.2f}%")
    
    # Trade tracking
    last_candle_open_time: Optional[int] = None
    last_refresh_time = time.time()
    last_dashboard_update = 0.0
    last_trade_time = 0.0
    last_trade_candle_time = 0
    trades_today = 0
    trades_this_hour = 0
    last_hour_reset = time.time()
    DASHBOARD_UPDATE_INTERVAL = 2.0

    while True:
        try:
            current_time = time.time()
            
            # Reset hourly trade counter
            if current_time - last_hour_reset >= 3600:
                trades_this_hour = 0
                last_hour_reset = current_time
            
            # Reset daily trade counter (at midnight logic - simplified)
            if trades_today >= MAX_TRADES_PER_DAY:
                print(f"Daily trade limit reached ({MAX_TRADES_PER_DAY}). Waiting for reset...")
                time.sleep(3600)  # Wait 1 hour before checking again
                trades_today = 0
                continue
            
            # Get current candle data
            move_pct, open_price, last_price, candle_open_time, volume, high, low = current_candle_move(exchange)

            # Check simulated position exit in dry-run mode
            if DRY_RUN:
                sim_position.check_exit(last_price)

            # Check if position was just closed (for cooldown)
            position_open, pos_side_check, pos_amt_check = has_position(exchange)
            
            # Manage live position (trailing stop & failsafe)
            if not DRY_RUN and position_open:
                check_live_position_management(exchange, last_price)
            elif not DRY_RUN and not position_open and live_position.is_open():
                # Position was closed (by TP/SL on exchange)
                print("✓ Position closed by TP/SL order")
                live_position.clear()
            
            if position_open and pos_side_check:
                print(f"[Position open: {pos_side_check} {pos_amt_check:.6f}]")
            if not position_open and last_trade_candle_time > 0:
                # Check cooldown
                candles_since_trade = 0
                if last_candle_open_time and candle_open_time != last_candle_open_time:
                    # Count candles since last trade
                    timeframe_ms = {
                        "1m": 60000, "5m": 300000, "15m": 900000, "30m": 1800000,
                        "1h": 3600000, "4h": 14400000, "1d": 86400000
                    }
                    tf_ms = timeframe_ms.get(TIMEFRAME, 3600000)
                    candles_since_trade = int((candle_open_time - last_trade_candle_time) / tf_ms)
                
                if candles_since_trade < COOLDOWN_CANDLES:
                    time.sleep(SLEEP_SECONDS)
                    continue

            # Refresh volatility metrics ONLY if no position is open (freeze during trade)
            if not position_open and time.time() - last_refresh_time >= REFRESH_INTERVAL_SECONDS:
                print("Refreshing volatility metrics (1 hour elapsed)...")
                new_metrics = fetch_volatility_metrics(exchange)
                if new_metrics.get("entry_trigger"):
                    metrics = new_metrics
                    entry_pct = metrics["entry_trigger"]
                    tp_pct = metrics["tp"]
                    sl_pct = metrics["sl"]
                    atr_value = metrics.get("atr", 0.0)
                    
                    # Adjust for illiquid symbols
                    if volume_24h and volume_24h < MIN_AVG_VOLUME_USDT:
                        sl_pct *= ILLIQUID_SL_MULTIPLIER
                    
                    # Update frozen params for next trade
                    frozen_params = {
                        "entry_pct": entry_pct,
                        "tp_pct": tp_pct,
                        "sl_pct": sl_pct,
                        "atr_value": atr_value,
                    }
                    last_refresh_time = time.time()
                    print(f"Updated: entry {entry_pct:.2f}%, TP {tp_pct:.2f}%, SL {sl_pct:.2f}%")
                    trade_stats.print_stats()
            elif position_open:
                # Use frozen parameters while position is open
                entry_pct = frozen_params["entry_pct"]
                tp_pct = frozen_params["tp_pct"]
                sl_pct = frozen_params["sl_pct"]
                atr_value = frozen_params["atr_value"]

            # Track new candles
            if last_candle_open_time is None:
                last_candle_open_time = candle_open_time
            elif candle_open_time != last_candle_open_time:
                last_candle_open_time = candle_open_time

            # Update web dashboard
            if DASHBOARD_AVAILABLE and (current_time - last_dashboard_update >= DASHBOARD_UPDATE_INTERVAL):
                volatility_display = metrics.get("atr") or metrics.get("median") or metrics.get("mean", 0)
                web_dashboard.update_market_data(last_price, move_pct, entry_pct, volatility_display)
                if DRY_RUN:
                    pos_side = sim_position.side
                    pos_entry = sim_position.entry_price if pos_side else 0.0
                else:
                    try:
                        positions = exchange.fetch_positions([SYMBOL])
                        pos_side = None
                        pos_entry = 0.0
                        for p in positions:
                            amt = float(p.get("contracts") or p.get("positionAmt") or 0)
                            if amt != 0:
                                pos_side = "long" if amt > 0 else "short"
                                pos_entry = float(p.get("entryPrice", 0))
                                break
                    except Exception:
                        pos_side = None
                        pos_entry = 0.0
                web_dashboard.update_position(pos_side, pos_entry)
                stats = trade_stats.get_stats()
                web_dashboard.update_stats(stats)
                web_dashboard.update_trading_config(ORDER_SIZE_USDT, LEVERAGE)
                trade_history = trade_stats.get_trade_history(limit=20)
                web_dashboard.update_trade_history(trade_history)
                last_dashboard_update = current_time
            
            # Print to terminal
            print(f"Price: {last_price:.4f} | Candle move: {move_pct:+.2f}% | Trigger: ±{entry_pct:.2f}% | Trades today: {trades_today}/{MAX_TRADES_PER_DAY}")

            # Skip if position is open
            if position_open:
                time.sleep(SLEEP_SECONDS)
                continue

            # Check trade limits
            if trades_this_hour >= MAX_TRADES_PER_HOUR:
                print(f"Hourly trade limit reached ({MAX_TRADES_PER_HOUR}). Waiting...")
                time.sleep(SLEEP_SECONDS)
                continue

            # Determine entry signal
            side = None
            if move_pct >= entry_pct:
                side = "long"
            elif move_pct <= -entry_pct:
                side = "short"

            if side:
                # Apply filters
                trend_ok = check_trend_filter(exchange, side)
                volume_ok = check_volume_confirmation(exchange, volume, high, low, side)
                
                if not trend_ok:
                    print(f"Trend filter rejected {side} entry (EMA slope/price not favorable)")
                    time.sleep(SLEEP_SECONDS)
                    continue
                
                if not volume_ok:
                    print(f"Volume filter rejected {side} entry (insufficient volume/price break)")
                    time.sleep(SLEEP_SECONDS)
                    continue
                
                # Calculate position size
                sl_price = last_price * (1 - sl_pct/100) if side == "long" else last_price * (1 + sl_pct/100)
                notional = calculate_position_size(last_price, sl_price, metrics)
                amount = notional / last_price
                
                order_side = "buy" if side == "long" else "sell"
                print(
                    f"{'[DRY-RUN] ' if DRY_RUN else ''}Placing {side} | move {move_pct:.2f}% | size ~{notional:.2f} USDT ({amount:.6f}) at {last_price}"
                )

                if not DRY_RUN:
                    if not API_KEY or not API_SECRET:
                        print("Error: Cannot place order - API keys not configured.")
                        continue
                    try:
                        order = exchange.create_order(
                            SYMBOL,
                            type="market",
                            side=order_side,
                            amount=amount,
                        )
                        order_id = order.get('id', 'N/A')
                        filled_price = order.get('average', order.get('price', last_price))
                        print(f"✓ Entry order filled | ID: {order_id} | Price: {filled_price}")
                    except Exception as e:
                        print(f"✗ Error placing order: {e}")
                        continue

                # Calculate TP/SL levels
                tp_pct_used = frozen_params["tp_pct"]
                sl_pct_used = frozen_params["sl_pct"]
                atr_used = frozen_params["atr_value"]
                
                if side == "long":
                    tp_price_actual = last_price * (1 + tp_pct_used / 100)
                    sl_price_actual = last_price * (1 - sl_pct_used / 100)
                else:
                    tp_price_actual = last_price * (1 - tp_pct_used / 100)
                    sl_price_actual = last_price * (1 + sl_pct_used / 100)
                
                # Track live position IMMEDIATELY (before bracket orders)
                # This prevents re-entry if bracket order placement is slow
                if not DRY_RUN:
                    live_position.open(
                        side=side,
                        entry_price=last_price,
                        amount=amount,
                        tp_price=tp_price_actual,
                        sl_price=sl_price_actual,
                        atr_value=atr_used,
                    )
                
                # Small delay to ensure exchange registers the position
                time.sleep(1)
                
                # Place bracket orders (TP/SL)
                place_bracket_orders(
                    exchange,
                    side=side,
                    amount=amount,
                    entry_price=last_price,
                    tp_pct=tp_pct_used,
                    sl_pct=sl_pct_used,
                    atr_value=atr_used,
                )
                
                # Track trade
                last_trade_time = current_time
                last_trade_candle_time = candle_open_time
                trades_today += 1
                trades_this_hour += 1
                
                # Longer sleep after trade to ensure exchange is updated
                time.sleep(3)

            time.sleep(SLEEP_SECONDS)
        except KeyboardInterrupt:
            print("\n\nBot stopped by user.")
            trade_stats.print_stats()
            break
        except Exception as exc:  # noqa: BLE001
            print(f"Error: {exc}")
            time.sleep(SLEEP_SECONDS)


if __name__ == "__main__":
    try:
        trade_loop()
    except KeyboardInterrupt:
        print("\n\nBot stopped by user.")
        trade_stats.print_stats()
