"""
Data Mocker - моки для внешних API
Подставляем исторические данные вместо реальных запросов к API
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)


class HistoricalDataProvider:
    """
    Провайдер исторических данных для бэктестинга.
    
    Заменяет реальные API провайдеры (Bybit, CoinGecko) историческими данными.
    Бот думает что получает реальные данные, но это данные из прошлого.
    """
    
    def __init__(self, klines: List[Dict], interval: str = "1h"):
        """
        Args:
            klines: Список свечей с полями open, high, low, close, volume, timestamp, datetime
            interval: Интервал свечей (5m, 15m, 1h, 4h, 1d)
        """
        self.klines = klines
        self.interval = interval
        self.current_index = 0
        
        logger.debug(f"HistoricalDataProvider initialized with {len(klines)} klines")
    
    def set_time(self, index: int):
        """
        Установить текущий момент симуляции
        
        Args:
            index: Индекс свечи (текущее время)
        """
        self.current_index = min(max(0, index), len(self.klines) - 1)
    
    def get_current_price(self, symbol: str = "") -> float:
        """
        Получить текущую цену
        
        Args:
            symbol: Символ (игнорируется, для совместимости)
            
        Returns:
            Цена закрытия текущей свечи
        """
        if not self.klines or self.current_index >= len(self.klines):
            return 0.0
        return float(self.klines[self.current_index].get("close", 0))
    
    def get_klines(
        self, 
        symbol: str = "", 
        interval: str = "60", 
        limit: int = 200
    ) -> List[Dict]:
        """
        Получить свечи ДО текущего момента (бот не видит будущее!)
        
        Совместимо с BybitProvider.get_klines()
        
        Args:
            symbol: Символ (игнорируется)
            interval: Интервал (игнорируется - используем interval из __init__)
            limit: Количество свечей
            
        Returns:
            Список свечей в формате Bybit API
        """
        if not self.klines:
            return []
        
        # Берём свечи ДО и ВКЛЮЧАЯ текущую
        end_idx = self.current_index + 1
        start_idx = max(0, end_idx - limit)
        
        return self.klines[start_idx:end_idx]
    
    def get_ohlcv(self, symbol: str = "", timeframe: str = "1h", limit: int = 200) -> Dict[str, List]:
        """
        Получить OHLCV данные в удобном формате
        
        Args:
            symbol: Символ
            timeframe: Таймфрейм
            limit: Лимит свечей
            
        Returns:
            Dict с массивами opens, highs, lows, closes, volumes, timestamps
        """
        klines = self.get_klines(symbol, timeframe, limit)
        
        if not klines:
            return {
                "opens": [],
                "highs": [],
                "lows": [],
                "closes": [],
                "volumes": [],
                "timestamps": []
            }
        
        return {
            "opens": [float(k.get("open", 0)) for k in klines],
            "highs": [float(k.get("high", 0)) for k in klines],
            "lows": [float(k.get("low", 0)) for k in klines],
            "closes": [float(k.get("close", 0)) for k in klines],
            "volumes": [float(k.get("volume", 0)) for k in klines],
            "timestamps": [k.get("timestamp", 0) for k in klines]
        }
    
    def get_24h_change(self, symbol: str = "") -> float:
        """
        Получить изменение за 24 часа
        
        Args:
            symbol: Символ
            
        Returns:
            Процент изменения
        """
        # Определяем сколько свечей в 24 часах
        interval_minutes = self._get_interval_minutes()
        candles_per_day = int(24 * 60 / interval_minutes) if interval_minutes else 24
        
        if self.current_index < candles_per_day:
            return 0.0
        
        old_price = float(self.klines[self.current_index - candles_per_day].get("close", 0))
        new_price = float(self.klines[self.current_index].get("close", 0))
        
        if old_price == 0:
            return 0.0
        
        return ((new_price - old_price) / old_price) * 100
    
    def get_volume_24h(self, symbol: str = "") -> float:
        """
        Получить объём за 24 часа
        
        Args:
            symbol: Символ
            
        Returns:
            Суммарный объём
        """
        interval_minutes = self._get_interval_minutes()
        candles_per_day = int(24 * 60 / interval_minutes) if interval_minutes else 24
        
        start_idx = max(0, self.current_index - candles_per_day)
        end_idx = self.current_index + 1
        
        return sum(float(k.get("volume", 0)) for k in self.klines[start_idx:end_idx])
    
    def get_market_data(self, symbol: str = "") -> Dict[str, Any]:
        """
        Получить рыночные данные в формате MarketDataModule
        
        Args:
            symbol: Символ
            
        Returns:
            Dict с рыночными данными
        """
        current_price = self.get_current_price(symbol)
        change_24h = self.get_24h_change(symbol)
        volume_24h = self.get_volume_24h(symbol)
        
        return {
            "price": current_price,
            "current_price": current_price,
            "change_24h": change_24h,
            "change_24h_percent": change_24h,
            "volume_24h": volume_24h,
            "volume_24h_usd": volume_24h * current_price,
            "market_cap": 0,  # Не доступно в историческом режиме
            "funding_rate": 0,
            "open_interest": 0,
            "long_short_ratio": 1.0
        }
    
    def _get_interval_minutes(self) -> int:
        """Получить интервал в минутах"""
        interval_map = {
            "1": 1, "1m": 1,
            "3": 3, "3m": 3,
            "5": 5, "5m": 5,
            "15": 15, "15m": 15,
            "30": 30, "30m": 30,
            "60": 60, "1h": 60,
            "120": 120, "2h": 120,
            "240": 240, "4h": 240,
            "360": 360, "6h": 360,
            "720": 720, "12h": 720,
            "D": 1440, "1d": 1440, "1D": 1440,
            "W": 10080, "1w": 10080, "1W": 10080
        }
        return interval_map.get(self.interval, 60)
    
    async def close(self):
        """Закрыть (для совместимости)"""
        pass


class MockedModuleData:
    """
    Генератор моков для модулей которые требуют внешние API
    (news, sentiment, whale)
    
    Возвращает нейтральные данные чтобы не влиять на анализ
    """
    
    @staticmethod
    def get_neutral_news() -> Dict[str, Any]:
        """
        Нейтральные новости (не влияют на решение)
        
        Returns:
            Dict с данными модуля новостей
        """
        return {
            "score": 0,
            "signal_type": "NEUTRAL",
            "confidence": 0.5,
            "news_count": 0,
            "positive_count": 0,
            "negative_count": 0,
            "sentiment": "neutral",
            "important_news": [],
            "data": {
                "score": 0,
                "news_count": 0,
                "sentiment": "neutral"
            }
        }
    
    @staticmethod
    def get_neutral_sentiment() -> Dict[str, Any]:
        """
        Нейтральный sentiment
        
        Returns:
            Dict с данными модуля sentiment
        """
        return {
            "score": 0,
            "signal_type": "NEUTRAL",
            "confidence": 0.5,
            "fear_greed_index": 50,
            "fear_greed_label": "Neutral",
            "market_sentiment": "neutral",
            "social_volume": 0,
            "data": {
                "score": 0,
                "fear_greed_index": 50,
                "market_sentiment": "neutral"
            }
        }
    
    @staticmethod
    def get_neutral_whale() -> Dict[str, Any]:
        """
        Нейтральная китовая активность
        
        Returns:
            Dict с данными модуля whale
        """
        return {
            "score": 0,
            "signal_type": "NEUTRAL",
            "confidence": 0.5,
            "large_transactions": 0,
            "whale_activity": "normal",
            "funding_rate": 0,
            "open_interest_change": 0,
            "liquidations": {"long": 0, "short": 0},
            "data": {
                "score": 0,
                "whale_activity": "normal",
                "large_transactions": 0
            }
        }
    
    @staticmethod
    def get_neutral_macro() -> Dict[str, Any]:
        """
        Нейтральные макро данные
        
        Returns:
            Dict с макро данными
        """
        return {
            "score": 0,
            "signal_type": "NEUTRAL",
            "confidence": 0.5,
            "btc_dominance": 50,
            "total_market_cap": 0,
            "market_trend": "neutral",
            "data": {
                "score": 0,
                "market_trend": "neutral"
            }
        }
    
    @staticmethod
    def get_all_neutral() -> Dict[str, Dict]:
        """
        Получить все нейтральные данные
        
        Returns:
            Dict со всеми модулями
        """
        return {
            "news": MockedModuleData.get_neutral_news(),
            "sentiment": MockedModuleData.get_neutral_sentiment(),
            "whale": MockedModuleData.get_neutral_whale(),
            "macro": MockedModuleData.get_neutral_macro()
        }


class BacktestDataProvider:
    """
    Обёртка над HistoricalDataProvider для использования в стратегиях
    
    Предоставляет интерфейс совместимый с реальными провайдерами данных
    """
    
    def __init__(self, historical_provider: HistoricalDataProvider, symbol: str):
        """
        Args:
            historical_provider: Провайдер исторических данных
            symbol: Символ для торговли
        """
        self.provider = historical_provider
        self.symbol = symbol.upper()
        self._mocked = MockedModuleData()
    
    def get_market_data(self) -> Dict[str, Any]:
        """Получить рыночные данные"""
        return self.provider.get_market_data(self.symbol)
    
    def get_technical_data(self) -> Dict[str, Any]:
        """
        Получить технические данные
        
        Возвращает сырые OHLCV которые потом обрабатываются TechnicalModule
        """
        ohlcv = self.provider.get_ohlcv(self.symbol, self.provider.interval, 200)
        
        current_price = ohlcv["closes"][-1] if ohlcv["closes"] else 0
        
        return {
            "ohlcv": ohlcv,
            "current_price": current_price,
            "data": {
                "current_price": current_price,
                "price": current_price,
                "closes": ohlcv["closes"],
                "highs": ohlcv["highs"],
                "lows": ohlcv["lows"],
                "volumes": ohlcv["volumes"]
            }
        }
    
    def get_news_data(self) -> Dict[str, Any]:
        """Получить данные новостей (нейтральные)"""
        return self._mocked.get_neutral_news()
    
    def get_whale_data(self) -> Dict[str, Any]:
        """Получить данные о китах (нейтральные)"""
        return self._mocked.get_neutral_whale()
    
    def get_macro_data(self) -> Dict[str, Any]:
        """Получить макро данные (нейтральные)"""
        return self._mocked.get_neutral_macro()
    
    def get_sentiment_data(self) -> Dict[str, Any]:
        """Получить данные sentiment (нейтральные)"""
        return self._mocked.get_neutral_sentiment()
