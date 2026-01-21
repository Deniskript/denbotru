"""
Bybit API Data Provider
https://bybit-exchange.github.io/docs/v5/intro
"""

import aiohttp
import logging
from typing import Optional, Dict, List, Any
from datetime import datetime, timedelta

from .base import DataProvider

logger = logging.getLogger(__name__)


class BybitProvider(DataProvider):
    """Bybit API провайдер для получения рыночных данных"""
    
    BASE_URL = "https://api.bybit.com"
    
    # Официально поддерживаемые символы
    SUPPORTED_SYMBOLS = [
        "BTC", "ETH", "SOL", "BNB", "XRP", 
        "ADA", "DOGE", "AVAX", "LINK", "MATIC",
        "DOT", "UNI", "ATOM", "LTC", "BCH"
    ]
    
    # Маппинг наших символов на Bybit
    SYMBOL_MAP = {
        "BTC": "BTCUSDT",
        "ETH": "ETHUSDT",
        "BNB": "BNBUSDT",
        "SOL": "SOLUSDT",
        "XRP": "XRPUSDT",
        "ADA": "ADAUSDT",
        "DOGE": "DOGEUSDT",
        "MATIC": "MATICUSDT",
        "LINK": "LINKUSDT",
        "AVAX": "AVAXUSDT",
        "DOT": "DOTUSDT",
        "UNI": "UNIUSDT",
        "ATOM": "ATOMUSDT",
        "LTC": "LTCUSDT",
        "BCH": "BCHUSDT",
    }
    
    def __init__(self, api_key: str = "", api_secret: str = ""):
        self.api_key = api_key
        self.api_secret = api_secret
        self._session: Optional[aiohttp.ClientSession] = None
    
    @classmethod
    def is_symbol_supported(cls, symbol: str) -> bool:
        """Проверить поддерживается ли символ"""
        return symbol.upper() in cls.SUPPORTED_SYMBOLS
    
    def _validate_symbol(self, symbol: str) -> str:
        """Валидировать и вернуть верхний регистр символа"""
        symbol = symbol.upper()
        if symbol not in self.SUPPORTED_SYMBOLS:
            logger.warning(f"Symbol {symbol} not in supported list, trying anyway")
        return symbol
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Получить или создать HTTP сессию"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={"Content-Type": "application/json"}
            )
        return self._session
    
    async def close(self):
        """Закрыть сессию"""
        if self._session and not self._session.closed:
            await self._session.close()
    
    def _get_bybit_symbol(self, symbol: str) -> str:
        """Конвертировать символ в формат Bybit"""
        return self.SYMBOL_MAP.get(symbol.upper(), f"{symbol.upper()}USDT")
    
    async def _request(self, endpoint: str, params: Dict = None) -> Dict:
        """Выполнить запрос к Bybit API"""
        session = await self._get_session()
        url = f"{self.BASE_URL}{endpoint}"
        
        try:
            async with session.get(url, params=params, timeout=10) as response:
                data = await response.json()
                
                if data.get("retCode") != 0:
                    # Не логируем ошибки для некоторых endpoint'ов (они ожидаемы)
                    ret_msg = data.get('retMsg', '')
                    if 'Not supported' not in ret_msg:
                        logger.warning(f"Bybit API: {ret_msg} for {params}")
                    return {}
                
                return data.get("result", {})
        except Exception as e:
            logger.warning(f"Bybit request error for {endpoint}: {e}")
            return {}
    
    async def get_price(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Получить текущую цену"""
        ticker = await self.get_ticker(symbol)
        if ticker and ticker.get("price"):
            return {
                "usd": ticker["price"],
                "usd_24h_change": ticker.get("price_change_percent_24h", 0)
            }
        return None
    
    async def get_ticker(self, symbol: str) -> Dict[str, Any]:
        """Получить полные данные тикера"""
        bybit_symbol = self._get_bybit_symbol(symbol)
        
        # Spot данные
        spot_data = await self._request("/v5/market/tickers", {
            "category": "spot",
            "symbol": bybit_symbol
        })
        
        result = {
            "symbol": symbol,
            "price": 0,
            "price_change_24h": 0,
            "price_change_percent_24h": 0,
            "high_24h": 0,
            "low_24h": 0,
            "volume_24h": 0,
            "volume_24h_usd": 0,
        }
        
        if spot_data and spot_data.get("list"):
            ticker = spot_data["list"][0]
            result.update({
                "price": float(ticker.get("lastPrice", 0)),
                "price_change_24h": float(ticker.get("price24hPcnt", 0)) * float(ticker.get("lastPrice", 0)),
                "price_change_percent_24h": float(ticker.get("price24hPcnt", 0)) * 100,
                "high_24h": float(ticker.get("highPrice24h", 0)),
                "low_24h": float(ticker.get("lowPrice24h", 0)),
                "volume_24h": float(ticker.get("volume24h", 0)),
                "volume_24h_usd": float(ticker.get("turnover24h", 0)),
            })
        
        return result
    
    async def get_funding_rate(self, symbol: str) -> Dict[str, Any]:
        """Получить Funding Rate (фьючерсы)"""
        bybit_symbol = self._get_bybit_symbol(symbol)
        
        data = await self._request("/v5/market/tickers", {
            "category": "linear",
            "symbol": bybit_symbol
        })
        
        result = {
            "symbol": symbol,
            "funding_rate": 0,
            "funding_rate_percent": 0,
            "next_funding_time": None,
            "predicted_rate": 0,
        }
        
        if data and data.get("list"):
            ticker = data["list"][0]
            funding_rate = float(ticker.get("fundingRate", 0))
            result.update({
                "funding_rate": funding_rate,
                "funding_rate_percent": funding_rate * 100,
                "predicted_rate": float(ticker.get("fundingRate", 0)) * 100,
            })
        
        return result
    
    async def get_open_interest(self, symbol: str) -> Dict[str, Any]:
        """Получить Open Interest"""
        bybit_symbol = self._get_bybit_symbol(symbol)
        
        data = await self._request("/v5/market/open-interest", {
            "category": "linear",
            "symbol": bybit_symbol,
            "intervalTime": "1h",
            "limit": 1
        })
        
        result = {
            "symbol": symbol,
            "open_interest": 0,
            "open_interest_value": 0,
        }
        
        if data and data.get("list"):
            oi_data = data["list"][0]
            result.update({
                "open_interest": float(oi_data.get("openInterest", 0)),
                "open_interest_value": float(oi_data.get("openInterest", 0)),
            })
        
        return result
    
    async def get_long_short_ratio(self, symbol: str) -> Dict[str, Any]:
        """Получить Long/Short Ratio"""
        bybit_symbol = self._get_bybit_symbol(symbol)
        
        data = await self._request("/v5/market/account-ratio", {
            "category": "linear",
            "symbol": bybit_symbol,
            "period": "1h",
            "limit": 1
        })
        
        result = {
            "symbol": symbol,
            "long_ratio": 50,
            "short_ratio": 50,
            "long_short_ratio": 1.0,
        }
        
        if data and data.get("list"):
            ratio_data = data["list"][0]
            buy_ratio = float(ratio_data.get("buyRatio", 0.5))
            sell_ratio = float(ratio_data.get("sellRatio", 0.5))
            result.update({
                "long_ratio": buy_ratio * 100,
                "short_ratio": sell_ratio * 100,
                "long_short_ratio": buy_ratio / sell_ratio if sell_ratio > 0 else 1.0,
            })
        
        return result
    
    async def get_ohlcv(
        self, 
        symbol: str, 
        interval: str = "1h",
        limit: int = 100
    ) -> List[List]:
        """Получить свечи (OHLCV) - для совместимости с базовым классом"""
        klines = await self.get_klines(symbol, interval, limit)
        # Конвертируем в формат [[timestamp, open, high, low, close, volume], ...]
        return [[k["timestamp"], k["open"], k["high"], k["low"], k["close"], k["volume"]] for k in klines]
    
    async def get_klines(
        self, 
        symbol: str, 
        interval: str = "1h",
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Получить свечи (OHLCV) в виде словарей"""
        bybit_symbol = self._get_bybit_symbol(symbol)
        
        # Маппинг интервалов
        interval_map = {
            "1m": "1", "5m": "5", "15m": "15", "30m": "30",
            "1h": "60", "4h": "240", "1d": "D", "1w": "W"
        }
        bybit_interval = interval_map.get(interval, "60")
        
        data = await self._request("/v5/market/kline", {
            "category": "spot",
            "symbol": bybit_symbol,
            "interval": bybit_interval,
            "limit": limit
        })
        
        klines = []
        if data and data.get("list"):
            for k in reversed(data["list"]):  # Bybit возвращает в обратном порядке
                klines.append({
                    "timestamp": int(k[0]),
                    "open": float(k[1]),
                    "high": float(k[2]),
                    "low": float(k[3]),
                    "close": float(k[4]),
                    "volume": float(k[5]),
                })
        
        return klines
    
    async def get_orderbook(self, symbol: str, limit: int = 25) -> Dict[str, Any]:
        """Получить стакан заявок"""
        bybit_symbol = self._get_bybit_symbol(symbol)
        
        data = await self._request("/v5/market/orderbook", {
            "category": "spot",
            "symbol": bybit_symbol,
            "limit": limit
        })
        
        result = {
            "symbol": symbol,
            "bids": [],
            "asks": [],
            "bid_volume": 0,
            "ask_volume": 0,
        }
        
        if data:
            bids = [[float(b[0]), float(b[1])] for b in data.get("b", [])]
            asks = [[float(a[0]), float(a[1])] for a in data.get("a", [])]
            
            result.update({
                "bids": bids,
                "asks": asks,
                "bid_volume": sum(b[1] for b in bids),
                "ask_volume": sum(a[1] for a in asks),
            })
        
        return result
    
    async def get_recent_trades(self, symbol: str, limit: int = 50) -> List[Dict]:
        """Получить последние сделки"""
        bybit_symbol = self._get_bybit_symbol(symbol)
        
        data = await self._request("/v5/market/recent-trade", {
            "category": "spot",
            "symbol": bybit_symbol,
            "limit": limit
        })
        
        trades = []
        if data and data.get("list"):
            for t in data["list"]:
                trades.append({
                    "price": float(t.get("price", 0)),
                    "qty": float(t.get("size", 0)),
                    "side": t.get("side", "").lower(),
                    "time": int(t.get("time", 0)),
                })
        
        return trades
    
    async def get_market_data(self, symbol: str) -> Dict[str, Any]:
        """Получить полные рыночные данные для анализа"""
        ticker = await self.get_ticker(symbol)
        funding = await self.get_funding_rate(symbol)
        oi = await self.get_open_interest(symbol)
        ls_ratio = await self.get_long_short_ratio(symbol)
        
        return {
            "symbol": symbol,
            "price": ticker.get("price", 0),
            "price_change_24h": ticker.get("price_change_percent_24h", 0),
            "volume_24h": ticker.get("volume_24h_usd", 0),
            "high_24h": ticker.get("high_24h", 0),
            "low_24h": ticker.get("low_24h", 0),
            "funding_rate": funding.get("funding_rate_percent", 0),
            "open_interest": oi.get("open_interest_value", 0),
            "long_ratio": ls_ratio.get("long_ratio", 50),
            "short_ratio": ls_ratio.get("short_ratio", 50),
            "long_short_ratio": ls_ratio.get("long_short_ratio", 1.0),
        }


# Глобальный экземпляр
bybit_provider = BybitProvider()
