"""Base abstract class for data providers."""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from datetime import datetime


class DataProvider(ABC):
    """Abstract base class for cryptocurrency data providers."""
    
    @abstractmethod
    async def get_price(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current price for a cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol (e.g., 'BTC')
            
        Returns:
            Dictionary with price data or None
        """
        pass
    
    @abstractmethod
    async def get_ohlcv(self, symbol: str, interval: str = "1d", limit: int = 100) -> Optional[List[List]]:
        """Get OHLCV (candlestick) data.
        
        Args:
            symbol: Cryptocurrency symbol
            interval: Time interval (e.g., '1h', '1d')
            limit: Number of candles
            
        Returns:
            List of OHLCV data or None
        """
        pass
    
    @abstractmethod
    async def get_market_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get comprehensive market data.
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Dictionary with market data or None
        """
        pass
    
    @abstractmethod
    async def close(self):
        """Close provider connections."""
        pass
