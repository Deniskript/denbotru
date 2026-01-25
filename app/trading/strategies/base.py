"""
Base Trading Strategy
Базовый класс для всех торговых стратегий
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from enum import Enum

logger = logging.getLogger(__name__)


class SignalDirection(Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    NEUTRAL = "NEUTRAL"


class SignalStrength(Enum):
    STRONG = "strong"
    MODERATE = "moderate"
    WEAK = "weak"


@dataclass
class StrategySignal:
    """Сигнал от стратегии"""
    direction: SignalDirection
    strength: SignalStrength
    score: float  # -100 to +100
    confidence: float  # 0 to 1
    
    entry_price: float
    stop_loss: float
    take_profit: float
    
    # Для частичного закрытия
    take_profit_levels: List[Tuple[float, float]] = field(default_factory=list)  # [(price, % to close), ...]
    
    # Метаданные
    strategy_name: str = ""
    timeframe: str = ""
    reasoning: str = ""
    indicators_used: List[str] = field(default_factory=list)
    
    # Риск-менеджмент
    risk_percent: float = 1.0
    position_size_usd: float = 0.0
    risk_reward_ratio: float = 2.0
    
    # Условия
    valid_until: Optional[datetime] = None
    invalidation_price: Optional[float] = None


@dataclass
class StrategyConfig:
    """Конфигурация стратегии"""
    # Таймфреймы
    primary_timeframes: List[str] = field(default_factory=list)
    confirmation_timeframes: List[str] = field(default_factory=list)
    
    # Индикаторы
    primary_indicators: List[str] = field(default_factory=list)
    confirmation_indicators: List[str] = field(default_factory=list)
    
    # Пороги (снижены для лучшей генерации сигналов)
    min_score_threshold: int = 30
    min_confidence_threshold: float = 0.4
    
    # Risk
    default_risk_percent: float = 1.0
    max_risk_percent: float = 2.0
    default_rr_ratio: float = 2.0
    
    # TP/SL
    stop_loss_atr_multiplier: float = 1.5
    take_profit_atr_multiplier: float = 3.0
    use_trailing_stop: bool = False
    trailing_stop_percent: float = 1.0
    
    # Фильтры
    check_higher_timeframe_trend: bool = True
    check_volume: bool = True
    check_volatility: bool = True
    avoid_news_events: bool = True
    news_blackout_hours: int = 4


class BaseStrategy(ABC):
    """
    Базовый класс торговой стратегии
    """
    
    def __init__(self, config: StrategyConfig = None):
        self.config = config or StrategyConfig()
        self.name = "BaseStrategy"
        self.description = ""
    
    @abstractmethod
    async def analyze(
        self, 
        symbol: str, 
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        whale_data: Dict,
        macro_data: Dict
    ) -> Optional[StrategySignal]:
        """
        Анализ и генерация сигнала
        
        Args:
            symbol: Торговая пара
            market_data: Рыночные данные (цена, объём, etc.)
            technical_data: Технический анализ
            news_data: Новости
            whale_data: Активность китов
            macro_data: Макро-факторы
        
        Returns:
            StrategySignal или None если нет сигнала
        """
        pass
    
    @abstractmethod
    def get_required_indicators(self) -> List[str]:
        """Список необходимых индикаторов"""
        pass
    
    @abstractmethod
    def get_required_timeframes(self) -> List[str]:
        """Список необходимых таймфреймов"""
        pass
    
    def calculate_position_size(
        self,
        account_balance: float,
        risk_percent: float,
        entry_price: float,
        stop_loss: float
    ) -> float:
        """Расчёт размера позиции"""
        risk_amount = account_balance * (risk_percent / 100)
        price_risk = abs(entry_price - stop_loss) / entry_price
        
        if price_risk == 0:
            return 0
        
        position_size = risk_amount / price_risk
        
        return position_size
    
    def calculate_risk_reward(
        self,
        entry_price: float,
        stop_loss: float,
        take_profit: float
    ) -> float:
        """Расчёт Risk/Reward"""
        risk = abs(entry_price - stop_loss)
        reward = abs(take_profit - entry_price)
        
        if risk == 0:
            return 0
        
        return reward / risk
    
    def _check_filters(
        self,
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        macro_data: Dict
    ) -> Tuple[bool, str]:
        """
        Проверка фильтров перед входом
        
        Returns:
            (passed: bool, reason: str)
        """
        
        # Проверка новостей
        if self.config.avoid_news_events:
            critical_hours = macro_data.get("data", {}).get("critical_event_hours")
            if critical_hours and critical_hours <= self.config.news_blackout_hours:
                return False, f"Critical event in {critical_hours}h"
        
        # Проверка макро
        if macro_data.get("data", {}).get("should_stop_trading"):
            return False, "Macro conditions unfavorable"
        
        # Проверка волатильности
        if self.config.check_volatility:
            atr_percent = technical_data.get("data", {}).get("atr_percent", 0)
            if atr_percent > 5:  # Слишком высокая волатильность
                return False, f"Volatility too high: {atr_percent:.1f}%"
        
        # Проверка объёма (смягчённый порог для криптовалют)
        if self.config.check_volume:
            volume_ratio = technical_data.get("data", {}).get("volume_ratio", 1)
            if volume_ratio < 0.2:  # Слишком низкий объём (было 0.5)
                return False, f"Volume too low: {volume_ratio:.1f}x"
        
        return True, "All filters passed"
