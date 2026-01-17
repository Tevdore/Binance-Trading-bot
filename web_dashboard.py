"""
Web-based Trading Bot Dashboard
Opens in a browser window, separate from terminal logs
"""
import threading
import time
from flask import Flask, render_template_string
from typing import Optional, Dict
import webbrowser


# HTML template for the dashboard
DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Trading Bot Dashboard</title>
    <meta http-equiv="refresh" content="2">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #1a1a1a;
            color: #e0e0e0;
            padding: 20px;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        .header {
            text-align: center;
            margin-bottom: 20px;
            color: #4CAF50;
            font-size: 24px;
        }
        .grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 20px;
            margin-bottom: 20px;
        }
        .panel {
            background: #2a2a2a;
            border: 2px solid #444;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        }
        .panel h2 {
            color: #4CAF50;
            margin-bottom: 15px;
            border-bottom: 2px solid #444;
            padding-bottom: 10px;
        }
        .stat-row {
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid #333;
        }
        .stat-label {
            font-weight: bold;
            color: #aaa;
        }
        .stat-value {
            color: #e0e0e0;
        }
        .positive { color: #4CAF50; }
        .negative { color: #f44336; }
        .warning { color: #ff9800; }
        .status-open { color: #4CAF50; font-weight: bold; }
        .status-closed { color: #ff9800; }
        .move-positive { color: #4CAF50; }
        .move-negative { color: #f44336; }
        .move-neutral { color: #ff9800; }
        .trade-history {
            margin-top: 20px;
        }
        .trade-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }
        .trade-table th {
            background: #333;
            color: #4CAF50;
            padding: 10px;
            text-align: left;
            border-bottom: 2px solid #444;
        }
        .trade-table td {
            padding: 8px 10px;
            border-bottom: 1px solid #333;
        }
        .trade-table tr:hover {
            background: #333;
        }
        .trade-side-long { color: #4CAF50; font-weight: bold; }
        .trade-side-short { color: #f44336; font-weight: bold; }
        .trade-tp { color: #4CAF50; }
        .trade-sl { color: #f44336; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🤖 Trading Bot Dashboard</h1>
            <p>Auto-refreshing every 2 seconds</p>
        </div>
        
        <div class="grid">
            <!-- Market Data Panel -->
            <div class="panel">
                <h2>📊 Market Data</h2>
                <div class="stat-row">
                    <span class="stat-label">Price:</span>
                    <span class="stat-value">{{ market_data.price }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Candle Move:</span>
                    <span class="stat-value move-{{ market_data.move_class }}">{{ market_data.candle_move }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Entry Trigger:</span>
                    <span class="stat-value">±{{ market_data.entry_trigger }}%</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Avg Move:</span>
                    <span class="stat-value">{{ market_data.avg_move }}%</span>
                </div>
            </div>
            
            <!-- Position Panel -->
            <div class="panel">
                <h2>💰 Position</h2>
                {% if position.status == 'open' %}
                <div class="stat-row">
                    <span class="stat-label">Status:</span>
                    <span class="stat-value status-open">OPEN</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Side:</span>
                    <span class="stat-value">{{ position.side.upper() }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Entry Price:</span>
                    <span class="stat-value">{{ position.entry_price }}</span>
                </div>
                {% else %}
                <div class="stat-row">
                    <span class="stat-label">Status:</span>
                    <span class="stat-value status-closed">NO POSITION</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Waiting for signal...</span>
                </div>
                {% endif %}
                <div class="stat-row" style="margin-top: 10px; border-top: 2px solid #444; padding-top: 10px;">
                    <span class="stat-label">Order Size:</span>
                    <span class="stat-value">{{ trading_config.order_size }} USDT</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Leverage:</span>
                    <span class="stat-value">{{ trading_config.leverage }}x</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Position Size:</span>
                    <span class="stat-value">{{ trading_config.position_size }} USDT</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Capital Required:</span>
                    <span class="stat-value">{{ trading_config.capital_required }} USDT</span>
                </div>
            </div>
            
            <!-- Statistics Panel -->
            <div class="panel">
                <h2>📈 Statistics</h2>
                {% if stats.total_trades > 0 %}
                <div class="stat-row">
                    <span class="stat-label">Total Trades:</span>
                    <span class="stat-value">{{ stats.total_trades }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Win Rate:</span>
                    <span class="stat-value {{ stats.wr_class }}">{{ stats.win_rate }}%</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Wins / Losses:</span>
                    <span class="stat-value">{{ stats.wins }}W / {{ stats.losses }}L</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Total PnL:</span>
                    <span class="stat-value {{ stats.pnl_class }}">{{ stats.total_pnl }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Gross PnL (No Fees):</span>
                    <span class="stat-value {{ stats.gross_pnl_class }}">{{ stats.total_gross_pnl }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">ROI (Capital):</span>
                    <span class="stat-value {{ stats.roi_class }}">{{ stats.roi_percent }}%</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Avg PnL/Trade:</span>
                    <span class="stat-value {{ stats.avg_pnl_class }}">{{ stats.avg_pnl_per_trade }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Profit Factor:</span>
                    <span class="stat-value">{{ stats.profit_factor }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Significance:</span>
                    <span class="stat-value {{ stats.sig_class }}">{{ stats.significance }}</span>
                </div>
                {% else %}
                <div class="stat-row">
                    <span class="stat-value warning">No trades yet</span>
                </div>
                {% endif %}
            </div>
            
            <!-- Metrics Panel -->
            <div class="panel">
                <h2>🔍 Metrics</h2>
                {% if stats.total_trades > 0 %}
                <div class="stat-row">
                    <span class="stat-label">Avg Win:</span>
                    <span class="stat-value positive">{{ stats.avg_win }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Avg Loss:</span>
                    <span class="stat-value negative">{{ stats.avg_loss }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Std Deviation:</span>
                    <span class="stat-value">{{ stats.std_dev }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">t-statistic:</span>
                    <span class="stat-value">{{ stats.t_statistic }}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Confidence:</span>
                    <span class="stat-value">{{ stats.confidence_level }}</span>
                </div>
                {% else %}
                <div class="stat-row">
                    <span class="stat-value warning">Waiting for data...</span>
                </div>
                {% endif %}
            </div>
        </div>
        
        <!-- Trade History Panel -->
        <div class="panel trade-history">
            <h2>📋 Trade History (Last 20 Trades)</h2>
            {% if trade_history %}
            <table class="trade-table">
                <thead>
                    <tr>
                        <th>Time</th>
                        <th>Side</th>
                        <th>Entry</th>
                        <th>Exit</th>
                        <th>Exit Reason</th>
                        <th>Amount</th>
                        <th>PnL</th>
                        <th>Fees</th>
                    </tr>
                </thead>
                <tbody>
                    {% for trade in trade_history %}
                    <tr>
                        <td>{{ trade.time }}</td>
                        <td class="trade-side-{{ trade.side }}">{{ trade.side.upper() }}</td>
                        <td>{{ trade.entry_price }}</td>
                        <td>{{ trade.exit_price }}</td>
                        <td class="trade-{{ trade.exit_reason.lower() }}">{{ trade.exit_reason }}</td>
                        <td>{{ trade.amount }}</td>
                        <td class="{{ trade.pnl_class }}">{{ trade.net_pnl }}</td>
                        <td>{{ trade.fees }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <div class="stat-row">
                <span class="stat-value warning">No trades yet</span>
            </div>
            {% endif %}
        </div>
    </div>
</body>
</html>
"""


class WebDashboard:
    """Web-based dashboard that runs in a browser window"""
    
    def __init__(self, port: int = 5000):
        self.app = Flask(__name__)
        self.port = port
        self.server_thread = None
        self.running = False
        
        # Data storage
        self.market_data = {
            'price': 0.0,
            'candle_move': 0.0,
            'entry_trigger': 0.0,
            'avg_move': 0.0
        }
        self.position = {
            'status': 'closed',
            'side': None,
            'entry_price': 0.0
        }
        self.stats = {}
        self.trade_history = []
        self.trading_config = {
            'order_size': 0.0,
            'leverage': 1,
            'position_size': 0.0
        }
        
        # Setup routes
        self.app.route('/')(self.index)
        
    def index(self):
        """Render dashboard page"""
        # Prepare data for template
        move_class = 'positive' if self.market_data['candle_move'] >= self.market_data['entry_trigger'] else 'negative' if self.market_data['candle_move'] <= -self.market_data['entry_trigger'] else 'neutral'
        
        market_data_formatted = {
            'price': f"{self.market_data['price']:.4f}",
            'candle_move': f"{self.market_data['candle_move']:+.2f}%",
            'entry_trigger': f"{self.market_data['entry_trigger']:.2f}",
            'avg_move': f"{self.market_data['avg_move']:.2f}",
            'move_class': move_class
        }
        
        position_formatted = {
            'status': 'open' if self.position['side'] else 'closed',
            'side': self.position['side'] or '',
            'entry_price': f"{self.position['entry_price']:.4f}" if self.position['entry_price'] else "0.0000"
        }
        
        if self.stats and self.stats.get('total_trades', 0) > 0:
            # Calculate ROI: (Total PnL / Capital Required) * 100
            capital_required = self.trading_config.get('order_size', 1.0)
            if capital_required > 0:
                roi_percent = (self.stats['total_pnl'] / capital_required) * 100
            else:
                roi_percent = 0.0
            
            total_gross_pnl = self.stats.get('total_gross_pnl', self.stats['total_pnl'])
            stats_formatted = {
                'total_trades': self.stats['total_trades'],
                'win_rate': f"{self.stats['win_rate']*100:.1f}",
                'wins': self.stats['wins'],
                'losses': self.stats['losses'],
                'total_pnl': f"{self.stats['total_pnl']:+.4f} USDT",
                'total_gross_pnl': f"{total_gross_pnl:+.4f} USDT",
                'gross_pnl_class': 'positive' if total_gross_pnl > 0 else 'negative',
                'roi_percent': f"{roi_percent:+.2f}",
                'roi_class': 'positive' if roi_percent > 0 else 'negative',
                'avg_pnl_per_trade': f"{self.stats['avg_pnl_per_trade']:+.4f} USDT",
                'profit_factor': f"{self.stats['profit_factor']:.2f}",
                'avg_win': f"{self.stats['avg_win']:+.4f} USDT",
                'avg_loss': f"{self.stats['avg_loss']:.4f} USDT",
                'std_dev': f"{self.stats['std_dev']:.4f} USDT",
                't_statistic': f"{self.stats['t_statistic']:.2f}",
                'confidence_level': self.stats['confidence_level'],
                'significance': '✓ Significant' if self.stats['is_significant'] else ('⚠ Not Significant' if self.stats['has_enough_samples'] else f'Need {30 - self.stats["total_trades"]} more trades'),
                'pnl_class': 'positive' if self.stats['total_pnl'] > 0 else 'negative',
                'avg_pnl_class': 'positive' if self.stats['avg_pnl_per_trade'] > 0 else 'negative',
                'wr_class': 'positive' if self.stats['win_rate'] > 0.5 else ('negative' if self.stats['win_rate'] < 0.4 else 'warning'),
                'sig_class': 'positive' if self.stats['is_significant'] else 'warning'
            }
        else:
            stats_formatted = {'total_trades': 0}
        
        # Format trade history
        trade_history_formatted = []
        for trade in self.trade_history[-20:]:  # Last 20 trades
            # Format timestamp
            if 'timestamp' in trade:
                from datetime import datetime
                dt = datetime.fromtimestamp(trade['timestamp'])
                time_str = dt.strftime('%H:%M:%S')
            else:
                time_str = 'N/A'
            
            trade_history_formatted.append({
                'time': time_str,
                'side': trade.get('side', 'N/A'),
                'entry_price': f"{trade.get('entry_price', 0):.4f}",
                'exit_price': f"{trade.get('exit_price', 0):.4f}",
                'exit_reason': trade.get('exit_reason', 'N/A'),
                'amount': f"{trade.get('amount', 0):.6f}",
                'net_pnl': f"{trade.get('net_pnl', 0):+.4f} USDT",
                'fees': f"{trade.get('fees', 0):.4f} USDT",
                'pnl_class': 'positive' if trade.get('net_pnl', 0) > 0 else 'negative'
            })
        
        # Format trading config
        trading_config_formatted = {
            'order_size': f"{self.trading_config.get('order_size', 0):.2f}",
            'leverage': self.trading_config.get('leverage', 1),
            'position_size': f"{self.trading_config.get('position_size', 0):.2f}",
            'capital_required': f"{self.trading_config.get('order_size', 0):.2f}"
        }
        
        return render_template_string(
            DASHBOARD_HTML,
            market_data=market_data_formatted,
            position=position_formatted,
            stats=stats_formatted,
            trade_history=trade_history_formatted,
            trading_config=trading_config_formatted
        )
    
    def update_market_data(self, price: float, candle_move: float, entry_trigger: float, avg_move: float):
        """Update market data"""
        self.market_data = {
            'price': price,
            'candle_move': candle_move,
            'entry_trigger': entry_trigger,
            'avg_move': avg_move
        }
    
    def update_position(self, side: Optional[str], entry_price: float = 0.0):
        """Update position information"""
        self.position = {
            'status': 'open' if side else 'closed',
            'side': side,
            'entry_price': entry_price
        }
    
    def update_stats(self, stats: dict):
        """Update statistics"""
        self.stats = stats
    
    def update_trade_history(self, trade_history: list):
        """Update trade history"""
        self.trade_history = trade_history
    
    def update_trading_config(self, order_size: float, leverage: int):
        """Update trading configuration"""
        self.trading_config = {
            'order_size': order_size,
            'leverage': leverage,
            'position_size': order_size * leverage,
            'capital_required': order_size
        }
    
    def start(self):
        """Start the web server in a separate thread"""
        if self.running:
            return
        
        def run_server():
            self.app.run(host='127.0.0.1', port=self.port, debug=False, use_reloader=False)
        
        self.server_thread = threading.Thread(target=run_server, daemon=True)
        self.server_thread.start()
        self.running = True
        
        # Open browser after a short delay
        time.sleep(1)
        url = f'http://127.0.0.1:{self.port}'
        print(f"\n🌐 Dashboard opened at: {url}")
        print("   (Terminal logs continue below...)\n")
        webbrowser.open(url)
    
    def stop(self):
        """Stop the web server"""
        self.running = False


# Global web dashboard instance
web_dashboard = WebDashboard()

