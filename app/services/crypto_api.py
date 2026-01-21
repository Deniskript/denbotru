"""Crypto API service for fetching market data."""

import aiohttp
import logging
from typing import Optional, Dict, Any

from app.config import settings

logger = logging.getLogger(__name__)


class CryptoAPIService:
    """Service for interacting with crypto APIs."""
    
    def __init__(self):
        """Initialize API service."""
        self.coingecko_base_url = "https://api.coingecko.com/api/v3"
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Close aiohttp session."""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def get_price(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current price for a cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol (e.g., 'BTC', 'ETH')
            
        Returns:
            Dictionary with price data or None if error
        """
        try:
            session = await self.get_session()
            
            # Convert symbol to CoinGecko ID (simplified)
            coin_id = symbol.lower()
            if coin_id == 'btc':
                coin_id = 'bitcoin'
            elif coin_id == 'eth':
                coin_id = 'ethereum'
            
            url = f"{self.coingecko_base_url}/simple/price"
            params = {
                'ids': coin_id,
                'vs_currencies': 'usd',
                'include_24hr_change': 'true',
                'include_market_cap': 'true'
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get(coin_id)
                else:
                    logger.error(f"CoinGecko API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error fetching price: {e}")
            return None
    
    async def get_coin_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Dictionary with coin data or None if error
        """
        try:
            session = await self.get_session()
            
            coin_id = symbol.lower()
            if coin_id == 'btc':
                coin_id = 'bitcoin'
            elif coin_id == 'eth':
                coin_id = 'ethereum'
            
            url = f"{self.coingecko_base_url}/coins/{coin_id}"
            params = {
                'localization': 'false',
                'tickers': 'false',
                'community_data': 'false',
                'developer_data': 'false'
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"CoinGecko API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error fetching coin info: {e}")
            return None


# Global instance
crypto_api = CryptoAPIService()
