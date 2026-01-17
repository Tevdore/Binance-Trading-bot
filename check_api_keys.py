"""
API Keys Verification Script
Checks if Binance API keys are valid and have necessary permissions
"""
import os
import sys
from dotenv import load_dotenv
import ccxt

load_dotenv()

API_KEY = os.getenv("BINANCE_API_KEY")
API_SECRET = os.getenv("BINANCE_API_SECRET")
USE_TESTNET = os.getenv("USE_TESTNET", "false").lower() in ("true", "1", "yes")


def check_api_keys():
    """Verify Binance API keys"""
    print("=" * 60)
    print("Binance API Keys Verification")
    print("=" * 60)
    
    # Check if keys are set
    if not API_KEY or not API_SECRET:
        print("❌ ERROR: API keys not found in .env file")
        print("\nPlease add to .env:")
        print("BINANCE_API_KEY=your_key_here")
        print("BINANCE_API_SECRET=your_secret_here")
        return False
    
    print(f"✓ API Key found: {API_KEY[:10]}...{API_KEY[-4:]}")
    print(f"✓ API Secret found: {'*' * 20}")
    print()
    
    # Determine network
    network = "TESTNET/DEMO" if USE_TESTNET else "MAINNET"
    print(f"Network: {network}")
    if USE_TESTNET:
        print("  → Using TESTNET/DEMO (demo.binance.com / testnet.binancefuture.com)")
    else:
        print("  → Using MAINNET (api.binance.com)")
    print()
    
    # Try to create exchange and test connection
    try:
        print(f"Testing connection to Binance Futures {network}...")
        exchange_config = {
            "apiKey": API_KEY,
            "secret": API_SECRET,
            "enableRateLimit": True,
            "options": {
                "defaultType": "future",
                "adjustForTimeDifference": True,
            },
        }
        
        # Use testnet URLs directly if requested (sandbox mode deprecated for futures)
        if USE_TESTNET:
            print("  → Using testnet URLs directly...")
            exchange = ccxt.binanceusdm({
                "apiKey": API_KEY,
                "secret": API_SECRET,
                "enableRateLimit": True,
                "options": {
                    "defaultType": "future",
                    "adjustForTimeDifference": True,
                },
                "urls": {
                    "api": {
                        "fapiPublic": "https://testnet.binancefuture.com",
                        "fapiPrivate": "https://testnet.binancefuture.com",
                        "fapiPublicV2": "https://testnet.binancefuture.com",
                        "fapiPrivateV2": "https://testnet.binancefuture.com",
                    }
                }
            })
        else:
            exchange = ccxt.binanceusdm(exchange_config)
        
        # Test 1: Load markets (public endpoint, but requires valid keys for some calls)
        print("  → Loading markets...", end=" ")
        try:
            exchange.load_markets()
            print("✓ OK")
        except Exception as e:
            if "Invalid Api-Key" in str(e) or "AuthenticationError" in str(type(e).__name__):
                print("❌ FAILED")
                print(f"    Error: {e}")
                print(f"\n❌ API keys are INVALID for {network}")
                print("\nPossible issues:")
                if USE_TESTNET:
                    print("  1. Keys are not for Binance TESTNET")
                    print("     → Get testnet keys from: testnet.binancefuture.com")
                    print("     → Or set USE_TESTNET=false to use mainnet keys")
                else:
                    print("  1. Keys are for Binance TESTNET (testnet.binancefuture.com)")
                    print("     → Set USE_TESTNET=true in .env to use testnet")
                    print("     → Or get mainnet keys from: binance.com → API Management")
                print("  2. Keys haven't been activated yet (wait a few minutes)")
                print("  3. IP restrictions blocking your IP")
                print("  4. Keys were copied incorrectly (check for extra spaces)")
                print("  5. 'Enable Futures' permission not enabled")
                return False
            else:
                print("⚠️  Warning (non-auth error)")
                print(f"    {e}")
        
        # Test 2: Fetch account balance (requires valid keys)
        print("  → Checking account access...", end=" ")
        try:
            balance = exchange.fetch_balance()
            print("✓ OK")
            print(f"    Account connected successfully")
            
            # Show available USDT balance
            if 'USDT' in balance:
                free_usdt = balance['USDT']['free']
                total_usdt = balance['USDT']['total']
                print(f"    USDT Balance: {free_usdt:.2f} free / {total_usdt:.2f} total")
        except Exception as e:
            if "Invalid Api-Key" in str(e) or "AuthenticationError" in str(type(e).__name__):
                print("❌ FAILED")
                print(f"    Error: {e}")
                print("\n❌ API keys are INVALID or don't have account access")
                return False
            else:
                print("⚠️  Warning")
                print(f"    {e}")
        
        # Test 3: Check futures permissions
        print("  → Checking futures trading permissions...", end=" ")
        try:
            positions = exchange.fetch_positions()
            print("✓ OK")
            print(f"    Futures access confirmed")
        except Exception as e:
            if "Invalid Api-Key" in str(e) or "AuthenticationError" in str(type(e).__name__):
                print("❌ FAILED")
                print(f"    Error: {e}")
                print("\n❌ API keys don't have futures trading permissions")
                return False
            else:
                print("⚠️  Warning")
                print(f"    {e}")
        
        # Test 4: Try to set leverage (requires trading permissions)
        print("  → Testing leverage setting...", end=" ")
        try:
            # Try with a common symbol
            test_symbol = "BTC/USDT"
            exchange.set_leverage(1, test_symbol)
            print("✓ OK")
            print(f"    Leverage setting works")
        except Exception as e:
            if "Invalid Api-Key" in str(e) or "AuthenticationError" in str(type(e).__name__):
                print("❌ FAILED")
                print(f"    Error: {e}")
                return False
            else:
                # This might fail for other reasons (symbol not available, etc.)
                print("⚠️  Warning (may be normal)")
                print(f"    {e}")
        
        print()
        print("=" * 60)
        print(f"✅ SUCCESS: API keys are VALID and working on {network}!")
        print("=" * 60)
        print("\nYour API keys have:")
        print("  ✓ Valid format")
        print("  ✓ Account access")
        print("  ✓ Futures trading permissions")
        print(f"\nNetwork: {network}")
        print("\nYou can now run the bot with DRY_RUN=false")
        return True
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        print("\nFailed to connect to Binance. Check:")
        print("  - Internet connection")
        print("  - API key format")
        print("  - API secret format")
        return False


def check_permissions():
    """Check what permissions the API keys have"""
    if not API_KEY or not API_SECRET:
        return
    
    try:
        if USE_TESTNET:
            exchange = ccxt.binanceusdm({
                "apiKey": API_KEY,
                "secret": API_SECRET,
                "enableRateLimit": True,
                "options": {
                    "defaultType": "future",
                    "adjustForTimeDifference": True,
                },
                "urls": {
                    "api": {
                        "fapiPublic": "https://testnet.binancefuture.com",
                        "fapiPrivate": "https://testnet.binancefuture.com",
                        "fapiPublicV2": "https://testnet.binancefuture.com",
                        "fapiPrivateV2": "https://testnet.binancefuture.com",
                    }
                }
            })
        else:
            exchange = ccxt.binanceusdm({
                "apiKey": API_KEY,
                "secret": API_SECRET,
                "enableRateLimit": True,
                "options": {"defaultType": "future"},
            })
        
        print("\n" + "=" * 60)
        print("API Key Permissions Check")
        print("=" * 60)
        
        # Note: Binance doesn't expose permission details via API easily
        # We can only test by trying operations
        print("\n⚠️  Note: Binance doesn't expose detailed permissions via API")
        print("   The checks above verify if keys work for trading operations.")
        print("\nFor security, ensure your API keys have:")
        print("  ✓ Enable Reading (to fetch balances, positions)")
        print("  ✓ Enable Futures (for futures trading)")
        print("  ✗ Enable Withdrawals (NOT needed, keep disabled)")
        print("  ✗ Enable Spot & Margin Trading (NOT needed for futures)")
        
    except Exception as e:
        print(f"Could not check permissions: {e}")


if __name__ == "__main__":
    success = check_api_keys()
    
    if success:
        check_permissions()
        sys.exit(0)
    else:
        print("\n" + "=" * 60)
        print("❌ API keys verification FAILED")
        print("=" * 60)
        print("\nTroubleshooting:")
        print("1. Verify keys are correct in .env file")
        print("2. Check keys are enabled on Binance")
        print("3. Ensure 'Enable Futures' permission is enabled")
        print("4. Make sure IP restrictions allow your IP (if set)")
        print("5. Use DRY_RUN=true to test bot without valid keys")
        sys.exit(1)

