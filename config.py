"""
Trading Bot Configuration
All trading parameters can be edited here.
API keys should remain in .env file (not committed to git).
"""

# Trading Settings
SYMBOL = "PIPPIN/USDT"
TIMEFRAME = "5m"
LOOKBACK_DAYS = 2
ORDER_SIZE_USDT = 100
LEVERAGE = 1
SLEEP_SECONDS = 2

# Volatility Calculation
VOLATILITY_METHOD = "median"  # Options: "median", "atr", "mean"
ATR_PERIOD = 50
MEDIAN_PERIOD = 0  # 0 means use all candles from LOOKBACK_DAYS, None means use ATR_PERIOD

# Entry/Exit Parameters
ENTRY_TRIGGER_DIVISOR = 3  # Entry = volatility / this
ENTRY_TRIGGER_ATR_MULT = 0.2  # Entry = ATR * this (if using ATR method)
SL_MULTIPLIER = 2.0  # Stop loss = entry_trigger * this
SL_ATR_MULT = 1.0  # Stop loss = ATR * this (alternative)
TP_MEDIAN_MULT = 2.0  # Take profit = median * this
TP_ATR_MULT = 2.0  # Take profit = ATR * this

# Filters
USE_TREND_FILTER = False  # Enable EMA/VWAP trend filter
EMA_PERIOD = 20  # EMA period for trend filter
USE_VWAP_FILTER = False  # Use VWAP instead of EMA slope
USE_VOLUME_FILTER = False  # Require volume spike confirmation
VOLUME_MULTIPLIER = 1.5  # Volume > avg_volume * this
VOLUME_PERIOD = 20  # Period for average volume calculation
MIN_AVG_VOLUME_USDT = 50000  # Skip symbols below this 24h volume

# Position Sizing
USE_ATR_SIZING = False  # Use ATR-based risk sizing
RISK_PERCENT = 0.5  # Risk % of equity per trade (0.5 = 0.5%)
EQUITY_USDT = 1000  # Starting equity for risk calculation

# Trade Limits
COOLDOWN_CANDLES = 0  # Wait N candles after trade closes
MAX_TRADES_PER_HOUR = 100
MAX_TRADES_PER_DAY = 2000

# Trailing Stop
USE_TRAILING_STOP = True  # Enable trailing stop
TRAILING_STOP_ACTIVATION = 0.5  # Activate at 50% of TP (0.5 = 50%)
TRAILING_STOP_DISTANCE = 0.5  # Distance from price (ATR multiplier)
MAX_LOSS_FAILSAFE_PCT = 3.0  # Emergency close if loss exceeds this %

# Other
ILLIQUID_SL_MULTIPLIER = 1.5  # Wider SL multiplier for illiquid symbols

# Runtime Settings (can be overridden by .env)
DRY_RUN = False  # Simulation mode - no real trades
USE_TESTNET = True  # Use Binance testnet
USE_DASHBOARD = True  # Enable web dashboard
