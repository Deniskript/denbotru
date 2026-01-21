"""CoinGecko API data provider."""

import aiohttp
import logging
from typing import Dict, Any, Optional, List

from app.services.data_providers.base import DataProvider
from app.core.redis import redis_client
from app.core.constants import CACHE_TTL_PRICE, get_coin_by_symbol
from app.core.config import settings

logger = logging.getLogger(__name__)


class CoinGeckoProvider(DataProvider):
    """CoinGecko API provider for cryptocurrency data."""
    
    def __init__(self):
        """Initialize CoinGecko provider."""
        self.base_url = "https://api.coingecko.com/api/v3"
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session.
        
        Returns:
            Active aiohttp session
        """
        if self.session is None or self.session.closed:
            headers = {}
            if settings.coingecko_api_key:
                headers["x-cg-pro-api-key"] = settings.coingecko_api_key
            self.session = aiohttp.ClientSession(headers=headers)
        return self.session
    
    async def get_price(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get current price for a cryptocurrency.
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Price data dictionary or None
        """
        # Check cache first
        cache_key = f"coingecko:price:{symbol}"
        cached = await redis_client.get_json(cache_key)
        if cached:
            logger.debug(f"Cache hit for {symbol} price")
            return cached
        
        coin = get_coin_by_symbol(symbol)
        if not coin:
            logger.error(f"Unknown symbol: {symbol}")
            return None
        
        try:
            session = await self._get_session()
            url = f"{self.base_url}/simple/price"
            params = {
                'ids': coin['coingecko_id'],
                'vs_currencies': 'usd',
                'include_24hr_change': 'true',
                'include_24hr_vol': 'true',
                'include_market_cap': 'true'
            }
            
            async with session.get(url, params=params, timeout=30) as response:
                if response.status == 200:
                    data = await response.json()
                    result = data.get(coin['coingecko_id'])
                    
                    if result:
                        # Cache result
                        await redis_client.set_json(cache_key, result, CACHE_TTL_PRICE)
                        return result
                else:
                    logger.error(f"CoinGecko API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error fetching price from CoinGecko: {e}")
            return None
    
    async def get_ohlcv(self, symbol: str, interval: str = "1d", limit: int = 100) -> Optional[List[List]]:
        """Get OHLCV data (not directly supported by CoinGecko free tier).
        
        Args:
            symbol: Cryptocurrency symbol
            interval: Time interval
            limit: Number of candles
            
        Returns:
            OHLCV data or None
        """
        coin = get_coin_by_symbol(symbol)
        if not coin:
            return None
        
        try:
            session = await self._get_session()
            url = f"{self.base_url}/coins/{coin['coingecko_id']}/market_chart"
            params = {
                'vs_currency': 'usd',
                'days': min(limit, 365)
            }
            
            async with session.get(url, params=params, timeout=30) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get('prices', [])
                else:
                    logger.error(f"CoinGecko API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error fetching OHLCV from CoinGecko: {e}")
            return None
    
    async def get_market_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get comprehensive market data.
        
        Args:
            symbol: Cryptocurrency symbol
            
        Returns:
            Market data dictionary or None
        """
        # Check cache
        cache_key = f"coingecko:market:{symbol}"
        cached = await redis_client.get_json(cache_key)
        if cached:
            logger.debug(f"Cache hit for {symbol} market data")
            return cached
        
        coin = get_coin_by_symbol(symbol)
        if not coin:
            return None
        
        try:
            session = await self._get_session()
            url = f"{self.base_url}/coins/{coin['coingecko_id']}"
            params = {
                'localization': 'false',
                'tickers': 'false',
                'community_data': 'false',
                'developer_data': 'false'
            }
            
            async with session.get(url, params=params, timeout=30) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Extract relevant data
                    market_data = data.get('market_data', {})
                    result = {
                        'symbol': symbol,
                        'name': coin['name'],
                        'current_price': market_data.get('current_price', {}).get('usd'),
                        'market_cap': market_data.get('market_cap', {}).get('usd'),
                        'total_volume': market_data.get('total_volume', {}).get('usd'),
                        'price_change_24h': market_data.get('price_change_percentage_24h'),
                        'price_change_7d': market_data.get('price_change_percentage_7d'),
                        'price_change_30d': market_data.get('price_change_percentage_30d'),
                        'high_24h': market_data.get('high_24h', {}).get('usd'),
                        'low_24h': market_data.get('low_24h', {}).get('usd'),
                        'ath': market_data.get('ath', {}).get('usd'),
                        'atl': market_data.get('atl', {}).get('usd'),
                    }
                    
                    # Cache result
                    await redis_client.set_json(cache_key, result, CACHE_TTL_PRICE)
                    return result
                else:
                    logger.error(f"CoinGecko API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error fetching market data from CoinGecko: {e}")
            return None
    
    async def close(self):
        """Close aiohttp session."""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("CoinGecko provider session closed")


# Global instance
coingecko_provider = CoinGeckoProvider()
