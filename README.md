# Algorithmic Cryptocurrency Trading Bot

An advanced algorithmic trading bot for Binance Futures with volatility-based entry/exit signals, dynamic risk management, real-time web dashboard, and comprehensive backtesting framework with intra-candle simulation.

## Features

- **Volatility-Based Strategy**: Uses ATR (Average True Range) and median absolute move for adaptive entry/exit thresholds
- **Dynamic Risk Management**: ATR-based position sizing, trailing stops, and configurable take profit/stop loss
- **Trend & Volume Filters**: EMA slope and volume confirmation to reduce false signals
- **Real-Time Monitoring**: Web-based dashboard with live statistics and position tracking
- **Advanced Backtesting**: Intra-candle exit simulation using 1-minute data for realistic results
- **Multi-Environment Support**: Works with Binance mainnet, testnet, and demo accounts
- **Production-Ready**: Comprehensive error handling, logging, and failsafe mechanisms

## Installation

### Prerequisites

- Python 3.8 or higher
- Binance Futures API keys (for live trading)

### Setup

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd trading-bot
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure the bot**
   - Edit `config.py` to adjust trading parameters (symbol, timeframe, risk settings, etc.)
   - Create `.env` file with your API keys:
     ```bash
     # Create .env file
     BINANCE_API_KEY=your_api_key_here
     BINANCE_API_SECRET=your_api_secret_here
     ```

## Quick Start

### 1. Test API Connection

```bash
python check_api_keys.py
```

### 2. Run Backtest (Recommended First Step)

```bash
python backtest.py
```

This will simulate your strategy on historical data and show performance metrics.

### 3. Start Trading Bot

**Dry Run Mode (Simulation - No Real Trades)**
```bash
# Set DRY_RUN=True in config.py
python bot.py
```

**Live Trading Mode**
```bash
# Set DRY_RUN=False in config.py
# Ensure you have API keys in .env
python bot.py
```

### 4. Monitor Performance

If `USE_DASHBOARD=True` in `config.py`, the web dashboard will automatically open in your browser at `http://localhost:5000`.

## Usage

### Main Scripts

- **`bot.py`** - Main trading bot (runs continuously)
- **`backtest.py`** - Backtest strategy on historical data
- **`check_api_keys.py`** - Validate Binance API keys
- **`fetch_trade_history.py`** - Export past trades from Binance
- **`web_dashboard.py`** - Web dashboard server (auto-started by bot.py)

### Trading Strategy Overview

The bot uses a multi-factor approach:

1. **Volatility Calculation**: Computes market volatility using ATR or median absolute move
2. **Entry Signal**: Triggers when price movement exceeds volatility-scaled threshold
3. **Trend Filter**: Requires EMA slope or VWAP alignment (optional)
4. **Volume Confirmation**: Ensures volume spike accompanies price move (optional)
5. **Position Sizing**: Calculates position size based on risk percentage and stop loss distance
6. **Exit Management**: 
   - Take Profit: Multiple of volatility metric
   - Stop Loss: Volatility-scaled protection
   - Trailing Stop: Activates after reaching 50% of TP target

### Backtesting

The backtesting framework uses 1-minute historical data to simulate precise TP/SL hits within candles, providing realistic performance metrics:

```bash
python backtest.py
```

**Key Metrics Reported:**
- Total trades executed
- Win rate and profit factor
- Average profit/loss per trade
- Statistical significance (t-statistic)
- Gross PnL (before fees) vs Net PnL (after fees)

## File Structure

```
.
├── bot.py                 # Main trading bot
├── backtest.py            # Backtesting script
├── config.py              # Trading parameters (public, editable)
├── web_dashboard.py       # Web dashboard server
├── check_api_keys.py      # API key validation utility
├── fetch_trade_history.py # Trade history exporter
├── requirements.txt       # Python dependencies
├── README.md             # This file
└── .env                  # API keys only (not committed to git)
```

## Configuration

Configuration is split into two files:

1. **`config.py`** - All trading parameters (public, editable, committed to git)
2. **`.env`** - API keys only (private, not committed to git)

### Quick Setup

**1. Edit trading parameters in `config.py`:**
```python
SYMBOL = "BTC/USDT"
TIMEFRAME = "5m"
DRY_RUN = True  # Set to False for live trading
USE_TESTNET = True  # Set to False for mainnet
```

**2. Add API keys to `.env` file:**
```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

**Note:** `.env` can override `config.py` values if needed (backwards compatible).

## Strategy Parameters

### Volatility Methods

- **`median`** (default): Robust to outliers, uses median absolute move
- **`atr`**: Average True Range, captures intra-bar range including wicks
- **`mean`**: Simple average (less robust)

### Risk Management

- **ATR-Based Sizing**: Position size calculated from risk percentage and stop loss distance
- **Trailing Stops**: Automatically adjusts stop loss as position moves favorably
- **Max Loss Failsafe**: Emergency close if loss exceeds threshold (prevents runaway losses)

### Filters

- **Trend Filter**: EMA slope or VWAP alignment requirement
- **Volume Filter**: Requires volume spike confirmation
- **Illiquid Symbol Protection**: Wider stops for low-volume pairs

## Safety Features

- **Dry Run Mode**: Test strategy without real money
- **Max Trade Limits**: Prevents overtrading (max trades per hour/day)
- **Cooldown Period**: Waits between trades to avoid rapid re-entry
- **Position Tracking**: Monitors open positions and updates trailing stops
- **Error Handling**: Graceful handling of API errors and network issues

## Troubleshooting

### API Key Errors

Run `python check_api_keys.py` to validate your API keys and test connection.

### "Margin is insufficient"

- Reduce `ORDER_SIZE_USDT` or `RISK_PERCENT` in `config.py`
- Check your account balance
- Ensure `USE_TESTNET=True` in `config.py` if using testnet

### "Reach max stop order limit"

The bot automatically cancels old orders before placing new ones. If this persists, manually cancel orders on Binance.

### Backtest Shows Few Trades

- Check `LOOKBACK_DAYS` in `config.py` provides enough historical data
- Verify `ENTRY_TRIGGER_DIVISOR` in `config.py` isn't too high (makes entry harder)
- Ensure filters in `config.py` aren't too restrictive

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Disclaimer

This software is for educational purposes only. Trading cryptocurrencies involves substantial risk of loss. Use at your own risk. The authors are not responsible for any financial losses.

## License

MIT License - see LICENSE file for details

---

## Configuration Reference

### Trading Parameters (`config.py`)

All trading parameters are defined in `config.py`. This file is public and can be edited directly. API keys remain in `.env` for security.

**Note:** You can still override `config.py` values using `.env` variables if needed (backwards compatible).

#### API Configuration

**Note:** API keys go in `.env` file (not `config.py`)

| Variable | Location | Default | Description |
|----------|----------|---------|-------------|
| `BINANCE_API_KEY` | `.env` | - | Your Binance API key (required for live trading) |
| `BINANCE_API_SECRET` | `.env` | - | Your Binance API secret (required for live trading) |
| `USE_TESTNET` | `config.py` | `False` | Use Binance testnet (`True`/`False`) |

#### Trading Settings (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `SYMBOL` | `"BTC/USDT"` | Trading pair (e.g., `"BTC/USDT"`, `"ETH/USDT"`) |
| `TIMEFRAME` | `"1h"` | Candle timeframe (`"1m"`, `"5m"`, `"15m"`, `"1h"`, `"4h"`, `"1d"`) |
| `LOOKBACK_DAYS` | `30` | Days of historical data for volatility calculation |
| `ORDER_SIZE_USDT` | `10` | Order size in USDT (used if `USE_ATR_SIZING=False`) |
| `LEVERAGE` | `1` | Leverage multiplier (1 = no leverage) |
| `SLEEP_SECONDS` | `30` | Seconds to wait between market checks |
| `DRY_RUN` | `True` | Simulation mode - no real trades (`True`/`False`) |

#### Volatility Calculation (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `VOLATILITY_METHOD` | `"median"` | Method: `"median"`, `"atr"`, or `"mean"` |
| `ATR_PERIOD` | `14` | ATR calculation period |
| `MEDIAN_PERIOD` | `0` | Median period (0 = use all candles, None = use ATR_PERIOD) |

**Important**: Ensure `LOOKBACK_DAYS` provides enough candles for `ATR_PERIOD`:
- Minimum days = `ceil((ATR_PERIOD + 1) / candles_per_day)`
- Example: `TIMEFRAME=1d` needs `LOOKBACK_DAYS >= 15` for `ATR_PERIOD=14`

#### Entry Trigger (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `ENTRY_TRIGGER_DIVISOR` | `5` | Entry threshold = volatility / this value |
| `ENTRY_TRIGGER_ATR_MULT` | `0.2` | Entry threshold = ATR × this (if using ATR method) |

#### Stop Loss (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `SL_MULTIPLIER` | `1.5` | Stop loss = entry_trigger × this |
| `SL_ATR_MULT` | `1.0` | Stop loss = ATR × this (alternative method) |

#### Take Profit (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `TP_MEDIAN_MULT` | `1.0` | Take profit = median × this |
| `TP_ATR_MULT` | `2.0` | Take profit = ATR × this |

#### Trend Filter (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `USE_TREND_FILTER` | `True` | Enable EMA/VWAP trend filter (`True`/`False`) |
| `EMA_PERIOD` | `20` | EMA period for trend filter |
| `USE_VWAP_FILTER` | `False` | Use VWAP instead of EMA slope (`True`/`False`) |

#### Volume Confirmation (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `USE_VOLUME_FILTER` | `True` | Enable volume confirmation (`True`/`False`) |
| `VOLUME_MULTIPLIER` | `1.5` | Require volume > avg_volume × this |
| `VOLUME_PERIOD` | `20` | Period for average volume calculation |
| `MIN_AVG_VOLUME_USDT` | `100000` | Skip symbols below this 24h volume |

#### Position Sizing (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `USE_ATR_SIZING` | `True` | Use ATR-based risk sizing (`True`/`False`) |
| `RISK_PERCENT` | `0.5` | Risk % of equity per trade (0.5 = 0.5%) |
| `EQUITY_USDT` | `1000` | Starting equity for risk calculation |

#### Cooldown & Trade Limits (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `COOLDOWN_CANDLES` | `1` | Wait N candles after trade closes before new entry |
| `MAX_TRADES_PER_HOUR` | `5` | Maximum trades per hour |
| `MAX_TRADES_PER_DAY` | `20` | Maximum trades per day |

#### Trailing Stop (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `USE_TRAILING_STOP` | `True` | Enable trailing stop (`True`/`False`) |
| `TRAILING_STOP_ACTIVATION` | `0.5` | Activate at 50% of TP (0.5 = 50%) |
| `TRAILING_STOP_DISTANCE` | `0.5` | Distance from price (ATR multiplier) |

#### Safety Features (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `MAX_LOSS_FAILSAFE_PCT` | `3.0` | Emergency close if loss exceeds this % |
| `ILLIQUID_SL_MULTIPLIER` | `1.5` | Wider SL multiplier for illiquid symbols |

#### Dashboard (`config.py`)

| Variable | Default | Description |
|----------|---------|-------------|
| `USE_DASHBOARD` | `True` | Enable web dashboard (`True`/`False`) |

### Example Configuration

**`.env` file (API keys only):**
```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

**`config.py` file (trading parameters):**
```python
# Trading Settings
SYMBOL = "BTC/USDT"
TIMEFRAME = "5m"
LOOKBACK_DAYS = 30
ORDER_SIZE_USDT = 100
LEVERAGE = 1
SLEEP_SECONDS = 30
DRY_RUN = True
USE_TESTNET = False

# Volatility Calculation
VOLATILITY_METHOD = "median"
ATR_PERIOD = 14
MEDIAN_PERIOD = 0

# Entry/Exit Parameters
ENTRY_TRIGGER_DIVISOR = 5
ENTRY_TRIGGER_ATR_MULT = 0.2
SL_MULTIPLIER = 1.5
SL_ATR_MULT = 1.0
TP_MEDIAN_MULT = 1.0
TP_ATR_MULT = 2.0

# Filters
USE_TREND_FILTER = True
EMA_PERIOD = 20
USE_VWAP_FILTER = False
USE_VOLUME_FILTER = True
VOLUME_MULTIPLIER = 1.5
VOLUME_PERIOD = 20
MIN_AVG_VOLUME_USDT = 100000

# Position Sizing
USE_ATR_SIZING = True
RISK_PERCENT = 0.5
EQUITY_USDT = 1000

# Trade Limits
COOLDOWN_CANDLES = 1
MAX_TRADES_PER_HOUR = 5
MAX_TRADES_PER_DAY = 20

# Trailing Stop
USE_TRAILING_STOP = True
TRAILING_STOP_ACTIVATION = 0.5
TRAILING_STOP_DISTANCE = 0.5
MAX_LOSS_FAILSAFE_PCT = 3.0

# Other
ILLIQUID_SL_MULTIPLIER = 1.5
USE_DASHBOARD = True
```

**Note:** You can still override `config.py` values using `.env` variables if needed (backwards compatible).

