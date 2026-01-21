"""Constants for the crypto bot application."""

from typing import Dict, List

# Supported cryptocurrencies
SUPPORTED_COINS: List[Dict[str, str]] = [
    {"symbol": "BTC", "name": "Bitcoin", "coingecko_id": "bitcoin"},
    {"symbol": "ETH", "name": "Ethereum", "coingecko_id": "ethereum"},
    {"symbol": "BNB", "name": "Binance Coin", "coingecko_id": "binancecoin"},
    {"symbol": "SOL", "name": "Solana", "coingecko_id": "solana"},
    {"symbol": "XRP", "name": "Ripple", "coingecko_id": "ripple"},
    {"symbol": "ADA", "name": "Cardano", "coingecko_id": "cardano"},
    {"symbol": "DOGE", "name": "Dogecoin", "coingecko_id": "dogecoin"},
    {"symbol": "MATIC", "name": "Polygon", "coingecko_id": "matic-network"},
    {"symbol": "LINK", "name": "Chainlink", "coingecko_id": "chainlink"},
    {"symbol": "AVAX", "name": "Avalanche", "coingecko_id": "avalanche-2"},
]

# Free tier limitations
FREE_ANALYSES_PER_DAY = 3
FREE_TIER_COINS = ["BTC", "ETH", "BNB"]
FREE_TIER_DELAY_MINUTES = 15

# Cache settings
CACHE_TTL_SECONDS = 300  # 5 minutes
CACHE_TTL_PRICE = 60  # 1 minute for prices
CACHE_TTL_ANALYSIS = 1800  # 30 minutes for AI analysis

# Rate limiting
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX_REQUESTS = 10

# Subscription
SUBSCRIPTION_PRICE_USD = 9.99
SUBSCRIPTION_DURATION_DAYS = 30

# Technical analysis parameters
RSI_PERIOD = 14
MA_PERIODS = [20, 50, 200]

# API timeouts
API_TIMEOUT_SECONDS = 30
AI_TIMEOUT_SECONDS = 60

# Logging
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


def get_coin_by_symbol(symbol: str) -> Dict[str, str] | None:
    """Get coin information by symbol.
    
    Args:
        symbol: Cryptocurrency symbol (e.g., 'BTC')
        
    Returns:
        Coin dictionary or None if not found
    """
    symbol = symbol.upper()
    for coin in SUPPORTED_COINS:
        if coin["symbol"] == symbol:
            return coin
    return None


def is_free_tier_coin(symbol: str) -> bool:
    """Check if coin is available in free tier.
    
    Args:
        symbol: Cryptocurrency symbol
        
    Returns:
        True if available in free tier
    """
    return symbol.upper() in FREE_TIER_COINS


def get_all_symbols() -> List[str]:
    """Get list of all supported symbols.
    
    Returns:
        List of cryptocurrency symbols
    """
    return [coin["symbol"] for coin in SUPPORTED_COINS]


# Список символов для быстрого доступа
SUPPORTED_SYMBOLS = [coin["symbol"] for coin in SUPPORTED_COINS]
