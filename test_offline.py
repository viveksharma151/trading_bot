import sys
import os
import logging
from typing import Dict, Any

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.client import BinanceFuturesClient
from bot.validators import BinanceOrderValidator, ValidationError, round_step, count_decimal_places
from bot.logging_config import sanitize_message

def test_decimal_counting():
    print("Testing decimal counting...")
    assert count_decimal_places("0.00100") == 3
    assert count_decimal_places("0.0001") == 4
    assert count_decimal_places("1") == 0
    assert count_decimal_places("1.25") == 2
    print("-> Decimal counting passed!")

def test_round_step():
    print("Testing round step size...")
    assert round_step(64321.4392, 0.1) == 64321.4
    assert round_step(0.12345, 0.001) == 0.123
    assert round_step(1.000007, 1.0) == 1.0
    print("-> Round step passed!")

def test_sanitization():
    print("Testing logging masking/sanitization...")
    api_key = "abcdef1234567890api_key"
    secret_key = "secret_key_1234567890abcdef"
    
    # Test query signature sanitization
    test_msg = "GET https://demo-fapi.binance.com/fapi/v1/order?symbol=BTCUSDT&timestamp=170000&signature=d7a8f9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8"
    sanitized = sanitize_message(test_msg, api_key, secret_key)
    assert "signature=********" in sanitized
    assert "d7a8f" not in sanitized
    
    # Test api key in header sanitization
    test_header_msg = "Headers: {'Content-Type': 'application/json', 'X-MBX-APIKEY': 'abcdef1234567890api_key'}"
    sanitized_header = sanitize_message(test_header_msg, api_key, secret_key)
    assert "'X-MBX-APIKEY': '********'" in sanitized_header
    assert api_key not in sanitized_header
    
    print("-> Logging sanitization passed!")

def test_mock_validation():
    print("Testing validation and formatting with mock exchange filters...")
    # Instantiate client with dummy credentials
    client = BinanceFuturesClient("dummy_api_key", "dummy_secret")
    validator = BinanceOrderValidator(client)
    
    # Inject mock symbols map into validator to avoid live exchangeInfo call for offline test
    validator.symbols_map = {
        "BTCUSDT": {
            "symbol": "BTCUSDT",
            "status": "TRADING",
            "filters": [
                {
                    "filterType": "PRICE_FILTER",
                    "minPrice": "0.10",
                    "maxPrice": "100000.00",
                    "tickSize": "0.10"
                },
                {
                    "filterType": "LOT_SIZE",
                    "minQty": "0.001",
                    "maxQty": "1000.000",
                    "stepSize": "0.001"
                },
                {
                    "filterType": "MIN_NOTIONAL",
                    "notional": "5.00"
                }
            ]
        }
    }
    validator.exchange_info = {"symbols": []} # Mark loaded
    
    # Test valid LIMIT order validation
    res = validator.validate_and_format("BTCUSDT", "BUY", "LIMIT", 0.0025, 52345.67)
    assert res["symbol"] == "BTCUSDT"
    assert res["side"] == "BUY"
    assert res["type"] == "LIMIT"
    assert res["quantity"] == 0.002  # Rounded to stepSize 0.001
    assert res["price"] == 52345.7  # Rounded to tickSize 0.10
    
    # Test quantity too small
    try:
        validator.validate_and_format("BTCUSDT", "BUY", "LIMIT", 0.0005, 52345.67)
        assert False, "Should raise ValidationError for minQty"
    except ValidationError as e:
        assert "less than the minimum quantity" in str(e)
        
    # Test notional too small
    try:
        validator.validate_and_format("BTCUSDT", "BUY", "LIMIT", 0.001, 2000.00)
        assert False, "Should raise ValidationError for minNotional"
    except ValidationError as e:
        assert "less than the minimum notional value" in str(e)
        
    print("-> Validation tests passed!")

if __name__ == "__main__":
    print("Running offline test suite...")
    test_decimal_counting()
    test_round_step()
    test_sanitization()
    test_mock_validation()
    print("\nAll offline verification tests completed successfully!")
