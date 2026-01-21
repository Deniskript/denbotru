"""
Базовый класс для всех модулей анализа
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum
from datetime import datetime


class SignalType(str, Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"


@dataclass
class Signal:
    """Единый формат сигнала от любого модуля"""
    source: str                    # Название модуля
    symbol: str                    # BTC, ETH
    signal_type: SignalType        # bullish/bearish/neutral
    confidence: float              # 0.0 - 1.0
    reason: str                    # Почему такой сигнал
    data: Dict[str, Any]           # Сырые данные
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()
    
    def to_dict(self) -> Dict:
        return {
            "source": self.source,
            "symbol": self.symbol,
            "signal_type": self.signal_type.value,
            "confidence": self.confidence,
            "reason": self.reason,
            "data": self.data,
            "timestamp": self.timestamp.isoformat()
        }


class BaseModule(ABC):
    """Базовый класс модуля"""
    
    name: str = "base"
    weight: float = 1.0  # Вес в агрегаторе
    
    @abstractmethod
    async def analyze(self, symbol: str) -> Signal:
        """Анализировать монету и вернуть сигнал"""
        pass
    
    @abstractmethod
    async def get_data(self, symbol: str) -> Dict[str, Any]:
        """Получить сырые данные"""
        pass
