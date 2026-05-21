import math
from typing import Tuple, Dict, Any, Optional
from bot.logging_config import logger
from bot.client import BinanceFuturesClient

class ValidationError(Exception):
    """Exception raised when input validation fails."""
    pass

def count_decimal_places(value_str: str) -> int:
    """
    Counts decimal places of a string representation of a float.
    E.g., '0.00100' -> 3 (after stripping trailing zeros)
    """
    # Normalize string to strip trailing zeros and spaces
    normalized = value_str.strip().rstrip('0')
    if '.' not in normalized:
        return 0
    return len(normalized.split('.')[1])

def round_step(value: float, step: float) -> float:
    """
    Rounds a value to the nearest step size, ensuring precision consistency.
    """
    if step <= 0:
        return value
    # To avoid floating point inaccuracies, use string formatting / decimal count
    precision = count_decimal_places(f"{step:.10f}".rstrip('0'))
    
    # Calculate how many steps fit in the value
    steps = round(value / step)
    rounded = steps * step
    
    # Format to correct decimal places to eliminate float drift (e.g. 0.005000000004)
    return round(rounded, precision)

class BinanceOrderValidator:
    """
    Validates and formats order parameters using live Binance exchange metadata.
    """
    def __init__(self, client: BinanceFuturesClient):
        self.client = client
        self.exchange_info: Optional[Dict[str, Any]] = None
        self.symbols_map: Dict[str, Dict[str, Any]] = {}

    def fetch_exchange_metadata(self) -> None:
        """Fetches and caches the exchange info from Binance."""
        if not self.exchange_info:
            try:
                logger.info("Fetching exchange metadata for validation...")
                self.exchange_info = self.client.get_exchange_info()
                if self.exchange_info and "symbols" in self.exchange_info:
                    for sym in self.exchange_info["symbols"]:
                        self.symbols_map[sym["symbol"].upper()] = sym
                logger.info(f"Loaded metadata for {len(self.symbols_map)} symbols.")
            except Exception as e:
                logger.warning(f"Could not load exchange metadata: {e}. Strict validation might be bypassed.")

    def validate_and_format(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Validates the trading order parameters against the exchange rules.
        Adjusts quantities and prices to the nearest tick/step size.
        Returns a dictionary of validated and formatted arguments.
        """
        symbol = symbol.upper().strip()
        side = side.upper().strip()
        order_type = order_type.upper().strip()

        # 1. Basic type and enum validation
        if not symbol:
            raise ValidationError("Symbol must not be empty.")
        if side not in ["BUY", "SELL"]:
            raise ValidationError(f"Invalid side '{side}'. Must be BUY or SELL.")
        if order_type not in ["MARKET", "LIMIT", "STOP_LIMIT"]:
            raise ValidationError(f"Invalid order type '{order_type}'. Must be MARKET, LIMIT, or STOP_LIMIT.")
        if quantity <= 0:
            raise ValidationError("Quantity must be greater than zero.")
        if order_type in ["LIMIT", "STOP_LIMIT"] and (price is None or price <= 0):
            raise ValidationError(f"Price is required and must be > 0 for {order_type} orders.")
        if order_type == "STOP_LIMIT" and (stop_price is None or stop_price <= 0):
            raise ValidationError("Stop price is required and must be > 0 for STOP_LIMIT orders.")

        # Ensure we have exchange metadata
        self.fetch_exchange_metadata()

        # If we failed to get symbols map, do simple validations only
        if not self.symbols_map:
            logger.warning("Bypassing exchange filter validation due to empty metadata.")
            return {
                "symbol": symbol,
                "side": side,
                "type": order_type,
                "quantity": quantity,
                "price": price,
                "stop_price": stop_price
            }

        # 2. Check if symbol exists and is active
        if symbol not in self.symbols_map:
            raise ValidationError(f"Symbol '{symbol}' not found on Binance Futures.")
        
        sym_data = self.symbols_map[symbol]
        if sym_data.get("status") != "TRADING":
            raise ValidationError(f"Symbol '{symbol}' is not currently active for trading. Status: {sym_data.get('status')}")

        # Parse Filters
        filters = sym_data.get("filters", [])
        price_filter = {}
        lot_size_filter = {}
        min_notional_filter = {}

        for f in filters:
            f_type = f.get("filterType")
            if f_type == "PRICE_FILTER":
                price_filter = f
            elif f_type == "LOT_SIZE":
                lot_size_filter = f
            elif f_type == "MIN_NOTIONAL":
                min_notional_filter = f

        # Extract values
        tick_size = float(price_filter.get("tickSize", 0)) if price_filter else 0.0
        min_price = float(price_filter.get("minPrice", 0)) if price_filter else 0.0
        max_price = float(price_filter.get("maxPrice", 0)) if price_filter else 0.0

        step_size = float(lot_size_filter.get("stepSize", 0)) if lot_size_filter else 0.0
        min_qty = float(lot_size_filter.get("minQty", 0)) if lot_size_filter else 0.0
        max_qty = float(lot_size_filter.get("maxQty", 0)) if lot_size_filter else 0.0

        min_notional = float(min_notional_filter.get("notional", 0)) if min_notional_filter else 0.0

        # Adjust Quantity according to LOT_SIZE rules
        final_qty = quantity
        if step_size > 0:
            final_qty = round_step(quantity, step_size)
            logger.debug(f"Quantity rounded from {quantity} to {final_qty} based on step size {step_size}")

        if min_qty > 0 and final_qty < min_qty:
            raise ValidationError(f"Quantity {final_qty} is less than the minimum quantity allowed: {min_qty}")
        if max_qty > 0 and final_qty > max_qty:
            raise ValidationError(f"Quantity {final_qty} is greater than the maximum quantity allowed: {max_qty}")

        # Adjust Price / Stop Price according to PRICE_FILTER rules
        final_price = price
        if price is not None and tick_size > 0:
            final_price = round_step(price, tick_size)
            logger.debug(f"Price rounded from {price} to {final_price} based on tick size {tick_size}")
            
            if min_price > 0 and final_price < min_price:
                raise ValidationError(f"Price {final_price} is less than the minimum price allowed: {min_price}")
            if max_price > 0 and final_price > max_price:
                raise ValidationError(f"Price {final_price} is greater than the maximum price allowed: {max_price}")

        final_stop_price = stop_price
        if stop_price is not None and tick_size > 0:
            final_stop_price = round_step(stop_price, tick_size)
            logger.debug(f"Stop price rounded from {stop_price} to {final_stop_price} based on tick size {tick_size}")
            
            if min_price > 0 and final_stop_price < min_price:
                raise ValidationError(f"Stop price {final_stop_price} is less than the minimum price allowed: {min_price}")
            if max_price > 0 and final_stop_price > max_price:
                raise ValidationError(f"Stop price {final_stop_price} is greater than the maximum price allowed: {max_price}")

        # Check Notional Value (Quantity * Price) for Limit/Stop Orders
        test_price = final_price if final_price is not None else final_stop_price
        # For market orders, we might not have a price, but if we do we check notional.
        # Otherwise, the exchange handles it.
        if test_price and final_qty and min_notional > 0:
            notional = final_qty * test_price
            if notional < min_notional:
                raise ValidationError(
                    f"Order notional value ({notional:.2f} USDT) is less than the minimum notional value allowed: {min_notional} USDT. "
                    f"Please increase quantity or price."
                )

        return {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": final_qty,
            "price": final_price,
            "stop_price": final_stop_price
        }
