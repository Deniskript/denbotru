"""Input validation utilities."""

import re
from typing import Optional
from app.core.constants import get_coin_by_symbol


def validate_symbol(symbol: str) -> bool:
    """Validate cryptocurrency symbol.
    
    Args:
        symbol: Symbol to validate
        
    Returns:
        True if valid
    """
    if not symbol or not isinstance(symbol, str):
        return False
    
    # Check if symbol exists in supported coins
    return get_coin_by_symbol(symbol.upper()) is not None


def validate_amount(amount_str: str) -> Optional[float]:
    """Validate and parse amount string.
    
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


def validate_price(price_str: str) -> Optional[float]:
    """Validate and parse price string.
    
    Args:
        price_str: Price as string
        
    Returns:
        Float value or None if invalid
    """
    return validate_amount(price_str)


def sanitize_input(text: str, max_length: int = 1000) -> str:
    """Sanitize user input.
    
    Args:
        text: Input text
        max_length: Maximum allowed length
        
    Returns:
        Sanitized text
    """
    if not text:
        return ""
    
    # Remove potentially dangerous characters
    text = text.strip()
    text = text[:max_length]
    
    return text
