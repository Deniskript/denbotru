"""
Market Correlations
Данные о DXY, SPX, VIX, Gold и их корреляции с BTC
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# aiohttp может быть недоступен
try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False


class MarketData:
    """
    Получение данных традиционных рынков через Yahoo Finance
    """
    
    # Yahoo Finance символы
    SYMBOLS = {
        "DXY": "DX-Y.NYB",      # US Dollar Index
        "SPX": "^GSPC",          # S&P 500
        "VIX": "^VIX",           # Volatility Index
        "GOLD": "GC=F",          # Gold Futures
        "US10Y": "^TNX",         # 10Y Treasury Yield
        "NASDAQ": "^IXIC",       # NASDAQ
    }
    
    # Исторические корреляции с BTC (приблизительные)
    BTC_CORRELATIONS = {
        "DXY": -0.65,    # Обратная корреляция
        "SPX": 0.55,     # Прямая корреляция
        "VIX": -0.40,    # Обратная корреляция
        "GOLD": 0.30,    # Слабая прямая
        "US10Y": -0.35,  # Обратная корреляция
        "NASDAQ": 0.60,  # Прямая корреляция
    }
    
    def __init__(self):
        self._cache = {}
        self._cache_ttl = 300  # 5 минут
    
    async def get_asset_data(self, symbol: str) -> Optional[Dict]:
        """Получить данные по активу"""
        
        if not AIOHTTP_AVAILABLE:
            logger.warning("aiohttp not available")
            return None
        
        # Проверяем кэш
        if symbol in self._cache:
            cached = self._cache[symbol]
            if datetime.utcnow() - cached["time"] < timedelta(seconds=self._cache_ttl):
                return cached["data"]
        
        # Получаем данные
        yahoo_symbol = self.SYMBOLS.get(symbol, symbol)
        data = await self._fetch_yahoo_data(yahoo_symbol)
        
        if data:
            # Добавляем корреляцию и сигнал
            data["btc_correlation"] = self.BTC_CORRELATIONS.get(symbol, 0)
            data["signal"] = self._calculate_signal(symbol, data)
            
            # Кэшируем
            self._cache[symbol] = {
                "data": data,
                "time": datetime.utcnow()
            }
        
        return data
    
    async def _fetch_yahoo_data(self, symbol: str) -> Optional[Dict]:
        """Получить данные из Yahoo Finance"""
        
        if not AIOHTTP_AVAILABLE:
            return None
        
        try:
            # Yahoo Finance API endpoint
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
            
            params = {
                "interval": "1d",
                "range": "7d"
            }
            
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=headers, timeout=10) as response:
                    if response.status != 200:
                        logger.debug(f"Yahoo Finance {symbol} error: {response.status}")
                        return None
                    
                    data = await response.json()
            
            result = data.get("chart", {}).get("result", [])
            
            if not result:
                return None
            
            quote = result[0]
            meta = quote.get("meta", {})
            indicators = quote.get("indicators", {}).get("quote", [{}])[0]
            
            closes = indicators.get("close", [])
            
            if not closes or len(closes) < 2:
                return None
            
            # Фильтруем None значения
            closes = [c for c in closes if c is not None]
            
            if len(closes) < 2:
                return None
            
            current_price = closes[-1]
            prev_day_price = closes[-2] if len(closes) >= 2 else current_price
            week_ago_price = closes[0] if len(closes) >= 5 else current_price
            
            change_24h = ((current_price - prev_day_price) / prev_day_price * 100) if prev_day_price else 0
            change_7d = ((current_price - week_ago_price) / week_ago_price * 100) if week_ago_price else 0
            
            # Определяем тренд
            if change_7d > 2:
                trend = "up"
            elif change_7d < -2:
                trend = "down"
            else:
                trend = "sideways"
            
            return {
                "symbol": symbol,
                "price": current_price,
                "change_24h": change_24h,
                "change_7d": change_7d,
                "trend": trend,
                "currency": meta.get("currency", "USD")
            }
            
        except Exception as e:
            logger.debug(f"Yahoo Finance fetch error for {symbol}: {e}")
            return None
    
    def _calculate_signal(self, symbol: str, data: Dict) -> str:
        """Рассчитать сигнал для крипты на основе актива"""
        
        correlation = self.BTC_CORRELATIONS.get(symbol, 0)
        trend = data.get("trend", "sideways")
        change = data.get("change_24h", 0)
        
        # Для обратно коррелированных (DXY, VIX)
        if correlation < -0.3:
            if trend == "up" or change > 1:
                return "bearish"  # Рост DXY/VIX = плохо для крипты
            elif trend == "down" or change < -1:
                return "bullish"  # Падение DXY/VIX = хорошо для крипты
        
        # Для прямо коррелированных (SPX, NASDAQ)
        elif correlation > 0.3:
            if trend == "up" or change > 1:
                return "bullish"
            elif trend == "down" or change < -1:
                return "bearish"
        
        return "neutral"
    
    async def get_all_correlations(self) -> Dict[str, Dict]:
        """Получить данные по всем активам"""
        
        results = {}
        
        for symbol in self.SYMBOLS.keys():
            try:
                result = await self.get_asset_data(symbol)
                if result:
                    results[symbol] = result
            except Exception as e:
                logger.debug(f"Failed to get {symbol}: {e}")
        
        return results
    
    async def get_macro_summary(self) -> Dict:
        """Получить сводку по макро"""
        
        data = await self.get_all_correlations()
        
        if not data:
            return {
                "status": "error",
                "message": "Failed to fetch market data"
            }
        
        # Подсчитываем сигналы
        bullish_count = sum(1 for d in data.values() if d.get("signal") == "bullish")
        bearish_count = sum(1 for d in data.values() if d.get("signal") == "bearish")
        
        # Ключевые метрики
        vix = data.get("VIX", {}).get("price", 20)
        dxy_change = data.get("DXY", {}).get("change_24h", 0)
        spx_change = data.get("SPX", {}).get("change_24h", 0)
        
        # Общий вердикт
        if bullish_count > bearish_count + 1:
            overall = "bullish"
        elif bearish_count > bullish_count + 1:
            overall = "bearish"
        else:
            overall = "neutral"
        
        return {
            "status": "ok",
            "overall_signal": overall,
            "bullish_indicators": bullish_count,
            "bearish_indicators": bearish_count,
            "vix_level": vix,
            "vix_status": "high" if vix > 25 else ("low" if vix < 15 else "normal"),
            "dxy_change_24h": dxy_change,
            "spx_change_24h": spx_change,
            "assets": data
        }


# Глобальный instance
market_data = MarketData()
