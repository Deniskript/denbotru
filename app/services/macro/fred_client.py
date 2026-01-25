"""
FRED API Client
Данные от Federal Reserve Economic Data
https://fred.stlouisfed.org/docs/api/fred/
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# aiohttp может быть недоступен
try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False


class FREDClient:
    """
    Клиент для FRED API (бесплатный)
    Регистрация: https://fred.stlouisfed.org/docs/api/api_key.html
    """
    
    BASE_URL = "https://api.stlouisfed.org/fred"
    
    # Важные серии данных
    SERIES = {
        "DFF": "Federal Funds Rate",
        "CPIAUCSL": "Consumer Price Index",
        "UNRATE": "Unemployment Rate",
        "GDP": "Gross Domestic Product",
        "T10Y2Y": "10Y-2Y Treasury Spread (Recession Indicator)",
        "FEDFUNDS": "Federal Funds Effective Rate",
        "MORTGAGE30US": "30-Year Mortgage Rate",
        "DTWEXBGS": "Trade Weighted Dollar Index",
    }
    
    def __init__(self, api_key: str = None):
        # FRED API key (бесплатный, нужна регистрация)
        self.api_key = api_key or "demo"
        
        self._cache = {}
        self._cache_ttl = 3600  # 1 час
    
    async def get_series(
        self, 
        series_id: str, 
        limit: int = 10
    ) -> Optional[Dict]:
        """Получить данные серии"""
        
        if not AIOHTTP_AVAILABLE:
            logger.warning("aiohttp not available for FRED")
            return None
        
        # Проверяем кэш
        if series_id in self._cache:
            cached = self._cache[series_id]
            if datetime.utcnow() - cached["time"] < timedelta(seconds=self._cache_ttl):
                return cached["data"]
        
        try:
            url = f"{self.BASE_URL}/series/observations"
            
            params = {
                "series_id": series_id,
                "api_key": self.api_key,
                "file_type": "json",
                "sort_order": "desc",
                "limit": limit
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status != 200:
                        logger.warning(f"FRED API error: {response.status}")
                        return None
                    
                    data = await response.json()
            
            observations = data.get("observations", [])
            
            if not observations:
                return None
            
            # Последнее значение
            latest = observations[0]
            previous = observations[1] if len(observations) > 1 else None
            
            result = {
                "series_id": series_id,
                "name": self.SERIES.get(series_id, series_id),
                "value": float(latest["value"]) if latest["value"] != "." else None,
                "date": latest["date"],
                "previous_value": float(previous["value"]) if previous and previous["value"] != "." else None,
                "previous_date": previous["date"] if previous else None,
            }
            
            # Рассчитываем изменение
            if result["value"] and result["previous_value"]:
                result["change"] = result["value"] - result["previous_value"]
                result["change_percent"] = (result["change"] / result["previous_value"]) * 100
            
            # Кэшируем
            self._cache[series_id] = {
                "data": result,
                "time": datetime.utcnow()
            }
            
            return result
            
        except Exception as e:
            logger.error(f"FRED API error for {series_id}: {e}")
            return None
    
    async def get_fed_rate(self) -> Optional[Dict]:
        """Получить текущую ставку ФРС"""
        return await self.get_series("DFF")
    
    async def get_cpi(self) -> Optional[Dict]:
        """Получить CPI (инфляция)"""
        return await self.get_series("CPIAUCSL")
    
    async def get_unemployment(self) -> Optional[Dict]:
        """Получить уровень безработицы"""
        return await self.get_series("UNRATE")
    
    async def get_recession_indicator(self) -> Optional[Dict]:
        """Получить индикатор рецессии (10Y-2Y spread)"""
        data = await self.get_series("T10Y2Y")
        
        if data and data.get("value") is not None:
            # Отрицательный spread = инверсия = предвестник рецессии
            spread = data["value"]
            if spread < 0:
                data["recession_signal"] = "warning"
                data["interpretation"] = "Инверсия кривой доходности - исторически предвещает рецессию"
            elif spread < 0.5:
                data["recession_signal"] = "caution"
                data["interpretation"] = "Кривая близка к инверсии"
            else:
                data["recession_signal"] = "normal"
                data["interpretation"] = "Нормальная кривая доходности"
        
        return data
    
    async def get_all_key_metrics(self) -> Dict[str, Dict]:
        """Получить все ключевые метрики"""
        
        results = {}
        
        tasks = [
            ("fed_rate", self.get_fed_rate()),
            ("cpi", self.get_cpi()),
            ("unemployment", self.get_unemployment()),
            ("recession_indicator", self.get_recession_indicator()),
        ]
        
        for name, task in tasks:
            try:
                result = await task
                if result:
                    results[name] = result
            except Exception as e:
                logger.error(f"FRED {name} error: {e}")
        
        return results
    
    async def get_macro_summary_for_crypto(self) -> Dict:
        """Сводка макро-данных с интерпретацией для крипты"""
        
        metrics = await self.get_all_key_metrics()
        
        interpretation = []
        crypto_bias = 0  # -10 to +10
        
        # Fed Rate
        if "fed_rate" in metrics:
            rate = metrics["fed_rate"].get("value", 0)
            if rate and rate > 5:
                interpretation.append(f"⚠️ Ставка ФРС высокая ({rate}%) - давление на рисковые активы")
                crypto_bias -= 3
            elif rate and rate < 2:
                interpretation.append(f"✅ Ставка ФРС низкая ({rate}%) - благоприятно для крипты")
                crypto_bias += 3
        
        # CPI (инфляция)
        if "cpi" in metrics:
            cpi_change = metrics["cpi"].get("change_percent", 0)
            if cpi_change and abs(cpi_change) > 0.5:
                if cpi_change > 0:
                    interpretation.append(f"📈 Инфляция растёт - ФРС может поднять ставки")
                    crypto_bias -= 2
                else:
                    interpretation.append(f"📉 Инфляция снижается - возможно смягчение политики")
                    crypto_bias += 2
        
        # Recession indicator
        if "recession_indicator" in metrics:
            signal = metrics["recession_indicator"].get("recession_signal")
            if signal == "warning":
                interpretation.append("🚨 Инверсия кривой доходности - риск рецессии")
                crypto_bias -= 3
            elif signal == "caution":
                interpretation.append("⚠️ Кривая доходности близка к инверсии")
                crypto_bias -= 1
        
        # Общий вердикт
        if crypto_bias >= 3:
            overall = "bullish"
            summary = "Макро-условия благоприятны для крипты"
        elif crypto_bias <= -3:
            overall = "bearish"
            summary = "Макро-условия создают давление на крипту"
        else:
            overall = "neutral"
            summary = "Макро-условия нейтральные"
        
        return {
            "metrics": metrics,
            "interpretation": interpretation,
            "crypto_bias": crypto_bias,
            "overall": overall,
            "summary": summary
        }


# Глобальный instance (без API key используется demo)
fred_client = FREDClient()
