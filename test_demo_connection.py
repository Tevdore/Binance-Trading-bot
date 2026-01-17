"""
Test Demo Binance Connection
Tries different API endpoints to find which one works with demo keys
"""
import os
from dotenv import load_dotenv
import ccxt

load_dotenv()

API_KEY = os.getenv("BINANCE_API_KEY")
API_SECRET = os.getenv("BINANCE_API_SECRET")

if not API_KEY or not API_SECRET:
    print("Error: Set BINANCE_API_KEY and BINANCE_API_SECRET in .env")
    exit(1)

print("=" * 70)
print("Testing Demo Binance API Connection")
print("=" * 70)
print(f"API Key: {API_KEY[:10]}...{API_KEY[-4:]}")
print()

# Test 1: Mainnet API
print("Test 1: Mainnet API (api.binance.com)")
print("-" * 70)
try:
    exchange = ccxt.binanceusdm({
        "apiKey": API_KEY,
        "secret": API_SECRET,
        "enableRateLimit": True,
        "options": {"defaultType": "future"},
    })
    exchange.load_markets()
    balance = exchange.fetch_balance()
    print("✅ SUCCESS: Keys work with MAINNET API")
    print(f"   USDT Balance: {balance.get('USDT', {}).get('free', 0):.2f}")
    print("\n   → Use: USE_TESTNET=false in .env")
    exit(0)
except Exception as e:
    error_str = str(e)
    if "Invalid Api-Key" in error_str:
        print("❌ FAILED: Invalid API keys for mainnet")
    else:
        print(f"⚠️  Error: {e}")

print()

# Test 2: Testnet API
print("Test 2: Testnet API (testnet.binancefuture.com)")
print("-" * 70)
try:
    exchange = ccxt.binanceusdm({
        "apiKey": API_KEY,
        "secret": API_SECRET,
        "enableRateLimit": True,
        "options": {"defaultType": "future"},
    })
    # Override URLs to testnet
    exchange.urls = {
        'api': {
            'fapiPublic': 'https://testnet.binancefuture.com',
            'fapiPrivate': 'https://testnet.binancefuture.com',
            'fapiPublicV2': 'https://testnet.binancefuture.com',
            'fapiPrivateV2': 'https://testnet.binancefuture.com',
        }
    }
    exchange.hostname = 'testnet.binancefuture.com'
    
    exchange.load_markets()
    balance = exchange.fetch_balance()
    print("✅ SUCCESS: Keys work with TESTNET API")
    print(f"   USDT Balance: {balance.get('USDT', {}).get('free', 0):.2f}")
    print("\n   → Use: USE_TESTNET=true in .env")
    exit(0)
except Exception as e:
    error_str = str(e)
    if "Invalid Api-Key" in error_str:
        print("❌ FAILED: Invalid API keys for testnet")
    else:
        print(f"⚠️  Error: {e}")

print()
print("=" * 70)
print("❌ API keys don't work with either mainnet or testnet")
print("=" * 70)
print("\nPossible issues:")
print("1. Keys from demo.binance.com might not support API access")
print("2. Keys might need to be created from main binance.com site")
print("3. Keys might be expired or revoked")
print("\nRecommendation:")
print("- Get API keys from binance.com (main site), not demo.binance.com")
print("- Enable 'Enable Futures' permission")
print("- Use DRY_RUN=true to test strategy without real API keys")

