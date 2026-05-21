import hashlib
import hmac
import time
import urllib.parse
import requests
from bot.logging_config import setup_logging, logger

class BinanceAPIException(Exception):
    """
    Custom exception class for Binance Futures API errors.
    """
    def __init__(self, message, code=None, status_code=None, raw_response=None):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.raw_response = raw_response
        super().__init__(self.message)

    def __str__(self):
        return f"BinanceAPIException(status_code={self.status_code}, code={self.code}): {self.message}"


class BinanceFuturesClient:
    """
    Client for interacting with the Binance Futures Testnet (USDT-M).
    Manages API keys, HMAC signatures, dynamic server time synchronization, and requests.
    """
    def __init__(self, api_key: str, api_secret: str, base_url: str = "https://testnet.binancefuture.com"):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        
        # Configure and initialize the logging system with API masking
        setup_logging(api_key, api_secret)
        
        logger.info("Initializing Binance Futures Client...")
        
        # Run server time synchronization to calculate clock drift offset
        self.time_offset = 0
        try:
            self.time_offset = self._sync_clock()
        except Exception as e:
            logger.warning(f"Clock synchronization failed: {e}. Defaulting to zero offset.")

    def _sync_clock(self) -> int:
        """
        Synchronizes local clock with Binance server clock to prevent timestamp errors.
        Returns the calculated drift offset in milliseconds (server_time - local_time).
        """
        url = f"{self.base_url}/fapi/v1/time"
        logger.debug(f"Syncing clock with server: {url}")
        
        start_time = time.time()
        response = requests.get(url, timeout=5)
        rtt = (time.time() - start_time) * 1000
        
        if response.status_code != 200:
            raise BinanceAPIException(
                f"Failed to fetch server time. HTTP {response.status_code}",
                status_code=response.status_code
            )
            
        data = response.json()
        server_time = data["serverTime"]
        
        # Approximate offset accounting for half of the round trip time
        local_time = int(time.time() * 1000)
        drift = int(server_time - (local_time - (rtt / 2)))
        
        logger.info(f"System clock sync complete. Server time: {server_time}, Local time: {local_time}, RTT: {rtt:.2f}ms, Calculated Drift Offset: {drift}ms")
        return drift

    def _request(self, method: str, path: str, params: dict = None, signed: bool = False) -> dict:
        """
        Low-level helper to execute request with proper error handling, logging, and signatures.
        """
        if params is None:
            params = {}
        else:
            # Avoid modifying the caller's parameter dict
            params = params.copy()
            
        # 1. Attach signature and timestamp if signed endpoint
        if signed:
            # Apply dynamic offset to the request timestamp
            params["timestamp"] = int(time.time() * 1000) + self.time_offset
            if "recvWindow" not in params:
                params["recvWindow"] = 5000
                
            # Create query string
            query_string = urllib.parse.urlencode(params)
            
            # Generate HMAC-SHA256 signature
            signature = hmac.new(
                self.api_secret.encode("utf-8"),
                query_string.encode("utf-8"),
                hashlib.sha256
            ).hexdigest()
            
            # Construct final URL with signature appended at the end
            url = f"{self.base_url}{path}?{query_string}&signature={signature}"
        else:
            if params:
                url = f"{self.base_url}{path}?{urllib.parse.urlencode(params)}"
            else:
                url = f"{self.base_url}{path}"

        headers = {
            "Content-Type": "application/json",
            "X-MBX-APIKEY": self.api_key
        }

        # Log outgoing request safely (our logging config scrubs credentials automatically)
        logger.debug(f"API Request: {method} {path} | Params: {params}")

        try:
            response = requests.request(method, url, headers=headers, timeout=10)
            status_code = response.status_code
            raw_content = response.text
            
            logger.debug(f"API Response Raw: HTTP {status_code} | Body: {raw_content}")

            # Parse JSON response
            try:
                response_json = response.json()
            except ValueError as ve:
                logger.error(f"Failed to parse JSON response: {ve}. Raw body: {raw_content}")
                raise BinanceAPIException(
                    f"Invalid JSON response from server: {raw_content}",
                    status_code=status_code,
                    raw_response=raw_content
                )

            # Check for API failure codes in response
            if status_code != 200:
                error_msg = response_json.get("msg", "Unknown error")
                error_code = response_json.get("code")
                logger.error(f"Binance API returned error {error_code}: {error_msg}")
                raise BinanceAPIException(
                    error_msg,
                    code=error_code,
                    status_code=status_code,
                    raw_response=response_json
                )

            return response_json

        except requests.exceptions.RequestException as req_err:
            logger.exception("Network connection failure during API request.")
            raise BinanceAPIException(
                f"Network connection failure: {req_err}",
                status_code=None
            )
        except Exception as e:
            if not isinstance(e, BinanceAPIException):
                logger.exception("Unexpected error during API request execution.")
                raise BinanceAPIException(f"Unexpected request error: {e}")
            raise e

    def get_exchange_info(self) -> dict:
        """
        Fetch exchange rules, trade filters, and precision requirements for symbols.
        Endpoint: GET /fapi/v1/exchangeInfo (unsigned)
        """
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_balance(self) -> list:
        """
        Fetch the current user wallet balance.
        Endpoint: GET /fapi/v3/balance (signed)
        """
        return self._request("GET", "/fapi/v3/balance", signed=True)

    def place_order(self, symbol: str, side: str, order_type: str, quantity: float,
                    price: float = None, stop_price: float = None, time_in_force: str = None) -> dict:
        """
        Submits an order to the Binance Futures Testnet.
        Endpoint: POST /fapi/v1/order (signed)
        """
        params = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": order_type.upper(),
            "quantity": str(quantity)
        }

        # Add optional parameters based on order type
        if price is not None:
            params["price"] = str(price)
            
        if stop_price is not None:
            params["stopPrice"] = str(stop_price)

        if time_in_force is not None:
            params["timeInForce"] = time_in_force
            
        logger.info(f"Submitting {order_type} {side} order for {quantity} {symbol}...")
        return self._request("POST", "/fapi/v1/order", params=params, signed=True)
