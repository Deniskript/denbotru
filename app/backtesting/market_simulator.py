"""
Market Simulator - симуляция рынка в прошлом для бэктестинга
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Any
from bisect import bisect_left

logger = logging.getLogger(__name__)


class MarketSimulator:
    """
    Симулятор рынка для бэктестинга
    
    Позволяет "перемещаться" во времени и получать рыночные данные
    БЕЗ информации о будущем (честный бэктест).
    """
    
    def __init__(self, symbol: str, data_file: str):
        """
        Args:
            symbol: Символ (BTC, ETH, etc.)
            data_file: Путь к JSON файлу с данными
        """
        self.symbol = symbol.upper()
        self.data_file = Path(data_file)
        
        if not self.data_file.exists():
            raise FileNotFoundError(f"Файл данных не найден: {data_file}")
        
        # Загружаем данные
        with open(self.data_file, "r") as f:
            self._raw_data = json.load(f)
        
        self.klines = self._raw_data.get("klines", [])
        self.interval = self._raw_data.get("interval", "5m")
        
        if not self.klines:
            raise ValueError("Файл данных пуст")
        
        # Создаём индекс по timestamp для быстрого поиска
        self._timestamps = [k["timestamp"] for k in self.klines]
        
        # Текущее время симуляции
        self._current_idx = 0
        self._current_time: Optional[datetime] = None
        
        # Статистика
        self.start_date = datetime.fromisoformat(self.klines[0]["datetime"])
        self.end_date = datetime.fromisoformat(self.klines[-1]["datetime"])
        
        logger.info(
            f"📊 MarketSimulator: {self.symbol} | "
            f"{len(self.klines)} свечей | "
            f"{self.start_date.date()} → {self.end_date.date()}"
        )
    
    def set_time(self, dt: datetime) -> bool:
        """
        Установить текущее время симуляции
        
        Args:
            dt: Дата и время
            
        Returns:
            True если время валидно
        """
        ts = int(dt.timestamp() * 1000)
        
        # Найти ближайшую свечу <= заданного времени
        idx = bisect_left(self._timestamps, ts)
        
        if idx > 0:
            idx -= 1
        
        if idx < 0 or idx >= len(self.klines):
            logger.warning(f"Время {dt} вне диапазона данных")
            return False
        
        self._current_idx = idx
        self._current_time = dt
        return True
    
    def get_current_time(self) -> Optional[datetime]:
        """Получить текущее время симуляции"""
        return self._current_time
    
    def get_current_price(self) -> float:
        """
        Получить текущую цену (close текущей свечи)
        
        Returns:
            Цена
        """
        if self._current_idx >= len(self.klines):
            return self.klines[-1]["close"]
        return self.klines[self._current_idx]["close"]
    
    def get_current_candle(self) -> Dict[str, Any]:
        """
        Получить текущую свечу
        
        Returns:
            Данные свечи
        """
        if self._current_idx >= len(self.klines):
            return self.klines[-1]
        return self.klines[self._current_idx]
    
    def get_klines(self, count: int = 200) -> List[Dict[str, Any]]:
        """
        Получить последние N свечей (БЕЗ будущего!)
        
        Args:
            count: Количество свечей
            
        Returns:
            Список свечей
        """
        end_idx = self._current_idx + 1  # Включая текущую
        start_idx = max(0, end_idx - count)
        return self.klines[start_idx:end_idx]
    
    def get_closes(self, count: int = 200) -> List[float]:
        """Получить closes последних N свечей"""
        klines = self.get_klines(count)
        return [k["close"] for k in klines]
    
    def get_highs(self, count: int = 200) -> List[float]:
        """Получить highs последних N свечей"""
        klines = self.get_klines(count)
        return [k["high"] for k in klines]
    
    def get_lows(self, count: int = 200) -> List[float]:
        """Получить lows последних N свечей"""
        klines = self.get_klines(count)
        return [k["low"] for k in klines]
    
    def get_volumes(self, count: int = 200) -> List[float]:
        """Получить volumes последних N свечей"""
        klines = self.get_klines(count)
        return [k["volume"] for k in klines]
    
    def get_ohlcv(self, count: int = 200) -> Dict[str, List[float]]:
        """
        Получить OHLCV данные
        
        Returns:
            Dict с массивами open, high, low, close, volume
        """
        klines = self.get_klines(count)
        return {
            "open": [k["open"] for k in klines],
            "high": [k["high"] for k in klines],
            "low": [k["low"] for k in klines],
            "close": [k["close"] for k in klines],
            "volume": [k["volume"] for k in klines],
            "timestamp": [k["timestamp"] for k in klines]
        }
    
    def get_future_price(self, hours: float) -> Optional[float]:
        """
        Получить цену через N часов (ТОЛЬКО для проверки результата!)
        
        Args:
            hours: Количество часов в будущем
            
        Returns:
            Цена или None если данных нет
        """
        if self._current_time is None:
            return None
        
        future_time = self._current_time + timedelta(hours=hours)
        future_ts = int(future_time.timestamp() * 1000)
        
        # Найти свечу в будущем
        idx = bisect_left(self._timestamps, future_ts)
        
        if idx >= len(self.klines):
            # Вышли за пределы данных
            return None
        
        return self.klines[idx]["close"]
    
    def get_price_range(self, hours: float) -> Optional[Dict[str, float]]:
        """
        Получить диапазон цен за следующие N часов
        (для проверки SL/TP)
        
        Args:
            hours: Количество часов
            
        Returns:
            Dict с min, max, close или None
        """
        if self._current_time is None:
            return None
        
        start_idx = self._current_idx + 1
        future_time = self._current_time + timedelta(hours=hours)
        future_ts = int(future_time.timestamp() * 1000)
        
        end_idx = bisect_left(self._timestamps, future_ts)
        
        if start_idx >= len(self.klines):
            return None
        
        end_idx = min(end_idx + 1, len(self.klines))
        
        if start_idx >= end_idx:
            return None
        
        future_klines = self.klines[start_idx:end_idx]
        
        return {
            "min": min(k["low"] for k in future_klines),
            "max": max(k["high"] for k in future_klines),
            "close": future_klines[-1]["close"],
            "candles": len(future_klines)
        }
    
    def advance(self, candles: int = 1) -> bool:
        """
        Продвинуть время вперёд на N свечей
        
        Args:
            candles: Количество свечей
            
        Returns:
            True если успешно, False если конец данных
        """
        new_idx = self._current_idx + candles
        
        if new_idx >= len(self.klines):
            return False
        
        self._current_idx = new_idx
        self._current_time = datetime.fromisoformat(self.klines[new_idx]["datetime"])
        return True
    
    def advance_to_time(self, dt: datetime) -> int:
        """
        Продвинуть время до указанной даты
        
        Args:
            dt: Целевая дата
            
        Returns:
            Количество пропущенных свечей
        """
        old_idx = self._current_idx
        self.set_time(dt)
        return self._current_idx - old_idx
    
    def has_more_data(self) -> bool:
        """Есть ли ещё данные впереди"""
        return self._current_idx < len(self.klines) - 1
    
    def get_progress(self) -> float:
        """
        Получить прогресс симуляции (0-100%)
        
        Returns:
            Процент пройденного пути
        """
        if len(self.klines) <= 1:
            return 100.0
        return (self._current_idx / (len(self.klines) - 1)) * 100
    
    def reset(self):
        """Сбросить симуляцию в начало"""
        self._current_idx = 0
        self._current_time = self.start_date
    
    def get_info(self) -> Dict[str, Any]:
        """Получить информацию о симуляторе"""
        return {
            "symbol": self.symbol,
            "interval": self.interval,
            "total_candles": len(self.klines),
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "current_idx": self._current_idx,
            "current_time": self._current_time.isoformat() if self._current_time else None,
            "progress": f"{self.get_progress():.1f}%"
        }
