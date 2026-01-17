# Environment Variables Configuration

## New Variables Added (with defaults)

### Volatility Calculation
- `VOLATILITY_METHOD=median` - Method: "median", "atr", or "mean"
- `ATR_PERIOD=14` - ATR calculation period
  - **Important**: Ensure `LOOKBACK_DAYS` provides enough candles for `ATR_PERIOD`
  - Minimum days needed = `ceil((ATR_PERIOD + 1) / candles_per_day)`
  - Examples:
    - `TIMEFRAME=1h`: Need `LOOKBACK_DAYS >= 1` (24 candles/day)
    - `TIMEFRAME=15m`: Need `LOOKBACK_DAYS >= 1` (96 candles/day)
    - `TIMEFRAME=1d`: Need `LOOKBACK_DAYS >= 15` (1 candle/day)

### Entry Trigger
- `ENTRY_TRIGGER_DIVISOR=5` - entry = volatility / this
- `ENTRY_TRIGGER_ATR_MULT=0.2` - entry = ATR * this (if using ATR)

### Stop Loss
- `SL_MULTIPLIER=1.5` - SL = entry_trigger * this
- `SL_ATR_MULT=1.0` - SL = ATR * this (alternative)

### Take Profit
- `TP_MEDIAN_MULT=1.0` - TP = median * this
- `TP_ATR_MULT=2.0` - TP = ATR * this

### Trend Filter
- `USE_TREND_FILTER=true` - Enable EMA/VWAP trend filter
- `EMA_PERIOD=20` - EMA period for trend filter
- `USE_VWAP_FILTER=false` - Use VWAP instead of EMA slope

### Volume Confirmation
- `USE_VOLUME_FILTER=true` - Enable volume confirmation
- `VOLUME_MULTIPLIER=1.5` - volume > avg_volume * this
- `VOLUME_PERIOD=20` - Period for avg volume calculation
- `MIN_AVG_VOLUME_USDT=100000` - Skip symbols below this 24h volume

### Position Sizing
- `USE_ATR_SIZING=true` - Use ATR-based risk sizing
- `RISK_PERCENT=0.5` - Risk % of equity per trade (0.5 = 0.5%)
- `EQUITY_USDT=1000` - Starting equity for risk calculation

### Cooldown & Trade Limits
- `COOLDOWN_CANDLES=1` - Wait N candles after trade closes
- `MAX_TRADES_PER_HOUR=5` - Maximum trades per hour
- `MAX_TRADES_PER_DAY=20` - Maximum trades per day

### Trailing Stop
- `USE_TRAILING_STOP=true` - Enable trailing stop
- `TRAILING_STOP_ACTIVATION=0.5` - Activate at 50% of TP (0.5 = 50%)
- `TRAILING_STOP_DISTANCE=0.5` - Distance from price (ATR multiplier)

### Max Loss Failsafe
- `MAX_LOSS_FAILSAFE_PCT=5.0` - Emergency close position if loss exceeds this percentage (prevents runaway losses if SL fails)

### Illiquid Symbol Handling
- `ILLIQUID_SL_MULTIPLIER=1.5` - Wider SL multiplier for illiquid symbols

## Existing Variables (unchanged)
- `BINANCE_API_KEY` - Your API key
- `BINANCE_API_SECRET` - Your API secret
- `SYMBOL=BTC/USDT` - Trading pair
- `TIMEFRAME=1h` - Candle timeframe
- `LOOKBACK_DAYS=30` - Days to look back for volatility
- `ORDER_SIZE_USDT=10` - Order size (used if USE_ATR_SIZING=false)
- `LEVERAGE=1` - Leverage multiplier
- `SLEEP_SECONDS=30` - Sleep between checks
- `DRY_RUN=true` - Simulation mode
- `USE_TESTNET=false` - Use testnet
- `USE_DASHBOARD=false` - Enable web dashboard

## Example .env file

```
# API Keys
BINANCE_API_KEY=your_key
BINANCE_API_SECRET=your_secret

# Trading Settings
SYMBOL=PIPPIN/USDT
TIMEFRAME=15m
LOOKBACK_DAYS=30
ORDER_SIZE_USDT=10
LEVERAGE=10

# Volatility Calculation
VOLATILITY_METHOD=median
ATR_PERIOD=14

# Entry/Exit Parameters
ENTRY_TRIGGER_DIVISOR=5
ENTRY_TRIGGER_ATR_MULT=0.2
SL_MULTIPLIER=1.5
SL_ATR_MULT=1.0
TP_MEDIAN_MULT=1.0
TP_ATR_MULT=2.0

# Filters
USE_TREND_FILTER=true
EMA_PERIOD=20
USE_VWAP_FILTER=false
USE_VOLUME_FILTER=true
VOLUME_MULTIPLIER=1.5
VOLUME_PERIOD=20
MIN_AVG_VOLUME_USDT=100000

# Position Sizing
USE_ATR_SIZING=true
RISK_PERCENT=0.5
EQUITY_USDT=1000

# Trade Limits
COOLDOWN_CANDLES=1
MAX_TRADES_PER_HOUR=5
MAX_TRADES_PER_DAY=20

# Trailing Stop
USE_TRAILING_STOP=true
TRAILING_STOP_ACTIVATION=0.5
TRAILING_STOP_DISTANCE=0.5
MAX_LOSS_FAILSAFE_PCT=5.0

# Other
ILLIQUID_SL_MULTIPLIER=1.5
DRY_RUN=true
USE_TESTNET=false
USE_DASHBOARD=true
```

