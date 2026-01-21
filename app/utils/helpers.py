"""Helper functions and utilities."""

from typing import Optional
import re


def format_price(price: float) -> str:
    """Format price with appropriate decimal places.
    
    Args:
        price: Price value
        
    Returns:
        Formatted price string
    """
    if price >= 1000:
        return f"${price:,.2f}"
    elif price >= 1:
        return f"${price:.2f}"
    elif price >= 0.01:
        return f"${price:.4f}"
    else:
        return f"${price:.8f}"


def format_percentage(value: float) -> str:
    """Format percentage change with color indicator.
    
    Args:
        value: Percentage value
        
    Returns:
        Formatted percentage string with emoji
    """
    emoji = "🟢" if value >= 0 else "🔴"
    sign = "+" if value >= 0 else ""
    return f"{emoji} {sign}{value:.2f}%"


def format_market_cap(value: float) -> str:
    """Format market cap in billions or millions.
    
    Args:
        value: Market cap value
        
    Returns:
        Formatted market cap string
    """
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    elif value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    else:
        return f"${value:,.0f}"


def validate_symbol(symbol: str) -> bool:
    """Validate cryptocurrency symbol.
    
    Args:
        symbol: Symbol to validate
        
    Returns:
        True if valid, False otherwise
    """
    # Symbol should be 2-10 uppercase letters
    pattern = r'^[A-Z]{2,10}$'
    return bool(re.match(pattern, symbol))


def parse_amount(amount_str: str) -> Optional[float]:
    """Parse amount string to float.
    
    Args:
        amount_str: Amount as string
        
    Returns:
        Float value or None if invalid
    """
    try:
        # Remove commas and spaces
        cleaned = amount_str.replace(',', '').replace(' ', '')
        value = float(cleaned)
        return value if value > 0 else None
    except (ValueError, AttributeError):
        return None
