import os
import sys
import argparse
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Ensure the root of the project is in the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.client import BinanceFuturesClient, BinanceAPIException
from bot.orders import OrderManager
from bot.validators import ValidationError
from bot.logging_config import logger

# ANSI color codes for enhanced terminal UI
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

# Print colorized helper
def print_color(text: str, color: str):
    print(f"{color}{text}{RESET}")

def print_banner():
    banner = f"""
{CYAN}{BOLD}=============================================================
*                                                           *
*              BINANCE FUTURES TRADING BOT                  *
*                  (USDT-M TESTNET)                         *
*                                                           *
============================================================={RESET}
"""
    print(banner)

def get_credentials() -> tuple:
    """Loads API key and secret key from .env file or environment variables."""
    # Find .env in the current directory or workspace directory
    dotenv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if os.path.exists(dotenv_path):
        load_dotenv(dotenv_path)
    else:
        # Check parent folder as fallback
        parent_dotenv = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
        if os.path.exists(parent_dotenv):
            load_dotenv(parent_dotenv)
            
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    return api_key, api_secret

def display_wallet_balance(client: BinanceFuturesClient):
    """Fetches and displays current USDT wallet balance on Testnet."""
    try:
        balances = client.get_balance()
        usdt_balance = None
        for b in balances:
            if b.get("asset") == "USDT":
                usdt_balance = b
                break
        
        print_color("\n--- Wallet Balance Information ---", BLUE)
        if usdt_balance:
            balance = float(usdt_balance.get("balance", 0))
            available = float(usdt_balance.get("availableBalance", 0))
            unrealized_pnl = float(usdt_balance.get("crossUnPnl", 0))
            
            print(f"Asset:             USDT")
            print(f"Account Balance:   {GREEN if balance >= 0 else RED}{balance:.4f} USDT{RESET}")
            print(f"Available Balance: {GREEN}{available:.4f} USDT{RESET}")
            print(f"Unrealized PnL:    {YELLOW if unrealized_pnl == 0 else (GREEN if unrealized_pnl > 0 else RED)}{unrealized_pnl:.4f} USDT{RESET}")
        else:
            print("USDT balance not found in the account balances list.")
        print("-" * 34)
    except BinanceAPIException as api_err:
        print_color(f"Could not retrieve wallet balance: {api_err.message}", RED)
    except Exception as e:
        print_color(f"Unexpected error retrieving balance: {e}", RED)

def run_interactive_menu(client: BinanceFuturesClient):
    """Runs the interactive console menu loop."""
    manager = OrderManager(client)
    
    # Run dynamic clock sync on start and print connection details
    print_color("Connected to Binance Futures Testnet successfully.", GREEN)
    print(f"Server Clock Offset: {client.time_offset} ms")
    display_wallet_balance(client)
    
    # Pre-fetch exchange info to speed up validation during order entry
    manager.validator.fetch_exchange_metadata()

    while True:
        print_banner()
        print("1. Place MARKET Order")
        print("2. Place LIMIT Order")
        print("3. Place STOP_LIMIT Order (Trigger Conditional)")
        print("4. View Wallet Balance & Check Clock Sync")
        print("5. Exit")
        
        choice = input(f"\nSelect option (1-5): ").strip()
        
        if choice == "5":
            print_color("Exiting trading bot. Goodbye!", YELLOW)
            break
            
        elif choice == "4":
            try:
                client._sync_clock()
                print(f"Adjusted Server Clock Offset: {client.time_offset} ms")
            except Exception as e:
                print_color(f"Re-sync failed: {e}", RED)
            display_wallet_balance(client)
            input("\nPress Enter to return to main menu...")
            continue
            
        elif choice in ["1", "2", "3"]:
            order_type = "MARKET" if choice == "1" else ("LIMIT" if choice == "2" else "STOP_LIMIT")
            print_color(f"\n--- Place {order_type} Order ---", BLUE)
            
            # Prompts
            symbol = input("Symbol (e.g. BTCUSDT, ETHUSDT) [BTCUSDT]: ").strip().upper()
            if not symbol:
                symbol = "BTCUSDT"
                
            side = input("Side (BUY/SELL): ").strip().upper()
            while side not in ["BUY", "SELL"]:
                print_color("Invalid side. Must enter BUY or SELL.", RED)
                side = input("Side (BUY/SELL): ").strip().upper()
                
            try:
                qty_input = input("Quantity (e.g. 0.005): ").strip()
                quantity = float(qty_input)
            except ValueError:
                print_color("Invalid number format for Quantity.", RED)
                input("\nPress Enter to continue...")
                continue
                
            price = None
            if order_type in ["LIMIT", "STOP_LIMIT"]:
                try:
                    price_input = input("Limit Price (USDT): ").strip()
                    price = float(price_input)
                except ValueError:
                    print_color("Invalid number format for Limit Price.", RED)
                    input("\nPress Enter to continue...")
                    continue
                    
            stop_price = None
            if order_type == "STOP_LIMIT":
                try:
                    stop_input = input("Stop Trigger Price (USDT): ").strip()
                    stop_price = float(stop_input)
                except ValueError:
                    print_color("Invalid number format for Stop Price.", RED)
                    input("\nPress Enter to continue...")
                    continue
            
            # Pre-validation (checks parameters before submitting)
            try:
                validated = manager.validator.validate_and_format(
                    symbol=symbol,
                    side=side,
                    order_type=order_type,
                    quantity=quantity,
                    price=price,
                    stop_price=stop_price
                )
                
                # Show confirmation prompt to avoid mistakes
                print_color("\n--- Order Confirmation ---", YELLOW)
                print(f"Symbol:      {validated['symbol']}")
                print(f"Side:        {validated['side']}")
                print(f"Order Type:  {validated['type']}")
                print(f"Quantity:    {validated['quantity']}")
                if validated['price'] is not None:
                    print(f"Limit Price: {validated['price']} USDT")
                if validated['stop_price'] is not None:
                    print(f"Stop Price:  {validated['stop_price']} USDT")
                print("-" * 26)
                
                confirm = input(f"{BOLD}Execute this order? (y/N): {RESET}").strip().lower()
                if confirm in ["y", "yes"]:
                    print("Sending order execution request...")
                    response = manager.execute_order(
                        symbol=validated['symbol'],
                        side=validated['side'],
                        order_type=validated['type'],
                        quantity=validated['quantity'],
                        price=validated['price'],
                        stop_price=validated['stop_price']
                    )
                    
                    order_id = response.get("orderId")
                    status = response.get("status")
                    exec_qty = response.get("executedQty")
                    avg_price = response.get("avgPrice", "N/A")
                    
                    print_color("\n[SUCCESS] Order executed successfully on Binance Testnet!", GREEN)
                    print(f"Order ID:     {order_id}")
                    print(f"Status:       {status}")
                    print(f"Executed Qty: {exec_qty}")
                    print(f"Avg Price:    {avg_price} USDT")
                else:
                    print_color("Order execution cancelled by user.", YELLOW)
                    
            except ValidationError as ve:
                print_color(f"\n[VALIDATION FAILED] {ve}", RED)
            except BinanceAPIException as api_err:
                print_color(f"\n[API ERROR] {api_err.message} (Code: {api_err.code})", RED)
            except Exception as e:
                print_color(f"\n[UNEXPECTED ERROR] {e}", RED)
                
            input("\nPress Enter to return to main menu...")
            
        else:
            print_color("Invalid option. Please choose between 1 and 5.", RED)
            input("\nPress Enter to continue...")

def main():
    """Main execution router."""
    parser = argparse.ArgumentParser(
        description="Binance Futures Trading Bot (USDT-M Testnet) - Place and test orders with robust validation.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Start the interactive UI
  python cli.py --interactive
  
  # Scripted MARKET order execution
  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.002
  
  # Scripted LIMIT order execution
  python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.002 --price 52500
  
  # Scripted STOP_LIMIT order execution
  python cli.py --symbol BTCUSDT --side SELL --type STOP_LIMIT --quantity 0.002 --price 59000 --stop-price 59500
"""
    )
    
    parser.add_argument("-i", "--interactive", action="store_true", help="Launch interactive menu console mode.")
    parser.add_argument("-s", "--symbol", type=str, help="Trading pair (e.g. BTCUSDT).")
    parser.add_argument("-d", "--side", type=str, choices=["BUY", "SELL"], help="Trade direction (BUY or SELL).")
    parser.add_argument("-t", "--type", type=str, choices=["MARKET", "LIMIT", "STOP_LIMIT"], help="Order execution type.")
    parser.add_argument("-q", "--quantity", type=float, help="Trade order volume.")
    parser.add_argument("-p", "--price", type=float, help="Limit price (required for LIMIT & STOP_LIMIT).")
    parser.add_argument("--stop-price", type=float, help="Trigger price (required for STOP_LIMIT).")
    
    args = parser.parse_args()
    
    # 1. Credentials Setup
    api_key, api_secret = get_credentials()
    
    if not api_key or not api_secret:
        print_color("[CRITICAL ERROR] Binance API credentials not found.", RED)
        print("Please configure BINANCE_API_KEY and BINANCE_API_SECRET in a '.env' file in this folder.")
        print(f"Refer to '.env.template' for configuration structure.")
        sys.exit(1)
        
    # 2. Client Initialization
    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    except Exception as e:
        print_color(f"[CRITICAL ERROR] Failed to connect to Binance server: {e}", RED)
        sys.exit(1)
        
    # 3. Determine Mode
    # If interactive flag is specified, OR if no script arguments are passed, open menu
    is_interactive = args.interactive or (
        args.symbol is None and
        args.side is None and
        args.type is None and
        args.quantity is None
    )
    
    if is_interactive:
        run_interactive_menu(client)
    else:
        # Scripted Mode
        if not args.symbol or not args.side or not args.type or args.quantity is None:
            print_color("[ERROR] Missing required arguments for scripted execution.", RED)
            print("Must specify: --symbol, --side, --type, and --quantity")
            parser.print_help()
            sys.exit(1)
            
        manager = OrderManager(client)
        try:
            response = manager.execute_order(
                symbol=args.symbol,
                side=args.side,
                order_type=args.type,
                quantity=args.quantity,
                price=args.price,
                stop_price=args.stop_price
            )
            
            # Print brief single-line summary for scripted pipelines
            order_id = response.get("orderId")
            status = response.get("status")
            print_color(f"[SUCCESS] Order Placed! ID: {order_id} | Status: {status}", GREEN)
            
        except ValidationError as ve:
            print_color(f"[VALIDATION FAILED] {ve}", RED)
            sys.exit(2)
        except BinanceAPIException as api_err:
            print_color(f"[API ERROR] {api_err.message} (Code: {api_err.code})", RED)
            sys.exit(3)
        except Exception as e:
            print_color(f"[UNEXPECTED ERROR] {e}", RED)
            sys.exit(4)

if __name__ == "__main__":
    main()
