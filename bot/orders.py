from typing import Dict, Any, Optional
from bot.logging_config import logger
from bot.client import BinanceFuturesClient, BinanceAPIException
from bot.validators import BinanceOrderValidator, ValidationError

class OrderManager:
    """
    Coordinates validation and execution of orders on the Binance Futures Testnet.
    """
    def __init__(self, client: BinanceFuturesClient):
        self.client = client
        self.validator = BinanceOrderValidator(client)

    def execute_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Validates the parameters, prints a summary, and executes the order.
        Returns the exchange response or details on failure.
        """
        # 1. Validation and formatting step
        try:
            logger.info("Starting order parameters validation...")
            valid_params = self.validator.validate_and_format(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                stop_price=stop_price
            )
            logger.info("Order parameters successfully validated and adjusted.")
        except ValidationError as ve:
            logger.error(f"Validation failure: {ve}")
            raise ve

        # Extract formatted parameters
        f_symbol = valid_params["symbol"]
        f_side = valid_params["side"]
        f_type = valid_params["type"]
        f_qty = valid_params["quantity"]
        f_price = valid_params["price"]
        f_stop_price = valid_params["stop_price"]

        # Print request summary to console/logs
        summary_lines = [
            "\n" + "=" * 50,
            "               ORDER REQUEST SUMMARY",
            "=" * 50,
            f"Symbol:         {f_symbol}",
            f"Side:           {f_side}",
            f"Order Type:     {f_type}",
            f"Quantity:       {f_qty}",
        ]
        if f_price is not None:
            summary_lines.append(f"Price:          {f_price} USDT")
        if f_stop_price is not None:
            summary_lines.append(f"Stop Price:     {f_stop_price} USDT")
        
        summary_lines.append("=" * 50 + "\n")
        summary_msg = "\n".join(summary_lines)
        logger.info(summary_msg)

        # 2. Execution step
        try:
            # Set timeInForce to GTC (Good 'Til Cancelled) for LIMIT and STOP_LIMIT orders
            time_in_force = "GTC" if f_type in ["LIMIT", "STOP_LIMIT"] else None
            
            # Place the order using the client wrapper
            response = self.client.place_order(
                symbol=f_symbol,
                side=f_side,
                order_type=f_type,
                quantity=f_qty,
                price=f_price,
                stop_price=f_stop_price,
                time_in_force=time_in_force
            )
            
            # Extract key details from successful response
            order_id = response.get("orderId")
            status = response.get("status")
            exec_qty = response.get("executedQty")
            avg_price = response.get("avgPrice")
            
            # Print response summary
            success_lines = [
                "\n" + "+" * 50,
                "            ORDER EXECUTION SUCCESSFUL",
                "+" * 50,
                f"Order ID:       {order_id}",
                f"Status:         {status}",
                f"Executed Qty:   {exec_qty}",
                f"Avg Price:      {avg_price} USDT",
                "+" * 50 + "\n"
            ]
            success_msg = "\n".join(success_lines)
            logger.info(success_msg)
            
            return response
            
        except BinanceAPIException as api_err:
            error_lines = [
                "\n" + "!" * 50,
                "              ORDER EXECUTION FAILED",
                "!" * 50,
                f"Error Message:  {api_err.message}",
                f"API Error Code: {api_err.code}",
                f"HTTP Status:    {api_err.status_code}",
                "!" * 50 + "\n"
            ]
            error_msg = "\n".join(error_lines)
            logger.error(error_msg)
            raise api_err
        except Exception as e:
            logger.exception("Unexpected error during order placement.")
            raise e
