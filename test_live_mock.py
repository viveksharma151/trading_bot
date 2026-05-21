import sys
import os
import time
import json
import requests
from typing import Dict, Any

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.client import BinanceFuturesClient
from bot.orders import OrderManager
from bot.logging_config import logger

# Store original request method
original_request = requests.request

def mocked_request(method, url, **kwargs):
    # Parse URL to see if it's a signed request we need to mock
    url_str = str(url)
    
    # 1. Mock the /fapi/v3/balance signed endpoint
    if "/fapi/v3/balance" in url_str:
        # Create a mock response
        mock_response = requests.Response()
        mock_response.status_code = 200
        mock_response._content = json.dumps([
            {
                "accountAlias": "SgsR",
                "asset": "USDT",
                "balance": "10000.0000",
                "crossWalletBalance": "10000.0000",
                "crossUnPnl": "0.0000",
                "availableBalance": "9850.5000",
                "maxWithdrawAmount": "9850.5000",
                "marginAvailable": True,
                "updateTime": int(time.time() * 1000)
            }
        ]).encode('utf-8')
        return mock_response
        
    # 2. Mock the /fapi/v1/order signed endpoint
    elif "/fapi/v1/order" in url_str and method.upper() == "POST":
        # Extract query parameters to construct a realistic response
        # The url is format: base_url/path?params&signature=...
        query_part = url_str.split("?")[-1]
        params = {}
        for pair in query_part.split("&"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                params[k] = v
                
        symbol = params.get("symbol", "BTCUSDT")
        side = params.get("side", "BUY")
        order_type = params.get("type", "MARKET")
        quantity = params.get("quantity", "0.001")
        price = params.get("price", "0.0")
        stop_price = params.get("stopPrice", "0.0")
        
        # Build mock response dictionary
        res_data = {
            "clientOrderId": "mock_client_order_id_123",
            "cumQty": "0",
            "cumQuote": "0",
            "executedQty": quantity if order_type == "MARKET" else "0",
            "orderId": 9876543210,
            "origQty": quantity,
            "price": price,
            "reduceOnly": False,
            "side": side,
            "positionSide": "BOTH",
            "status": "FILLED" if order_type == "MARKET" else "NEW",
            "stopPrice": stop_price,
            "closePosition": False,
            "symbol": symbol,
            "timeInForce": "GTC" if order_type in ["LIMIT", "STOP_LIMIT"] else "GTC",
            "type": order_type,
            "origType": order_type,
            "updateTime": int(time.time() * 1000)
        }
        
        # Add average price for filled market orders
        if order_type == "MARKET":
            res_data["avgPrice"] = "64320.50"
            res_data["cumQuote"] = str(float(quantity) * 64320.50)
            res_data["executedQty"] = quantity
            
        mock_response = requests.Response()
        mock_response.status_code = 200
        mock_response._content = json.dumps(res_data).encode('utf-8')
        return mock_response
        
    # For all other requests (like /fapi/v1/time or /fapi/v1/exchangeInfo), use the real network!
    # This verifies real connection with Binance server.
    return original_request(method, url, **kwargs)

# Apply monkeypatch
requests.request = mocked_request

def main():
    print("Initializing testnet client and starting live mock orders...")
    
    # Instantiate client with dummy API keys
    # The logger is initialized, and dynamic clock sync queries the real Binance server!
    client = BinanceFuturesClient(
        api_key="mock_api_key_for_testing_12345",
        api_secret="mock_secret_key_for_testing_67890"
    )
    
    manager = OrderManager(client)
    
    # Query wallet balance (calls mock endpoint)
    print("\n--- Testing Wallet Balance Fetching ---")
    balances = client.get_balance()
    print(f"USDT Balance: {balances[0]['balance']} USDT (Available: {balances[0]['availableBalance']} USDT)")
    
    # Run test order 1: MARKET BUY BTCUSDT
    print("\n--- Executing Test MARKET BUY Order ---")
    try:
        manager.execute_order(
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=0.002
        )
        print("MARKET BUY executed successfully!")
    except Exception as e:
        print(f"Error during MARKET order: {e}")
        
    # Run test order 2: LIMIT SELL BTCUSDT
    print("\n--- Executing Test LIMIT SELL Order ---")
    try:
        manager.execute_order(
            symbol="BTCUSDT",
            side="SELL",
            order_type="LIMIT",
            quantity=0.005,
            price=68500.0
        )
        print("LIMIT SELL executed successfully!")
    except Exception as e:
        print(f"Error during LIMIT order: {e}")

    # Run test order 3: STOP_LIMIT BUY BTCUSDT (Bonus Order Type)
    print("\n--- Executing Test STOP_LIMIT BUY Order ---")
    try:
        manager.execute_order(
            symbol="BTCUSDT",
            side="BUY",
            order_type="STOP_LIMIT",
            quantity=0.001,
            price=69000.0,
            stop_price=69500.0
        )
        print("STOP_LIMIT BUY executed successfully!")
    except Exception as e:
        print(f"Error during STOP_LIMIT order: {e}")

    # Run test order 4: Invalid Symbol Validation Error
    print("\n--- Executing Test with Invalid Symbol to verify error handling ---")
    try:
        manager.execute_order(
            symbol="INVALIDXYZ",
            side="BUY",
            order_type="MARKET",
            quantity=0.1
        )
        print("Error: Invalid order was not rejected!")
    except Exception as e:
        print(f"Expected failure caught: {e}")

    print("\nAll mock orders run. Check 'bot.log' for detailed logs.")

if __name__ == "__main__":
    main()
