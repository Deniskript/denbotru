"""
Trading Strategies Module
Все торговые стратегии
"""

from typing import List

from app.trading.strategies.base import (
    BaseStrategy,
    StrategyConfig,
    StrategySignal,
    SignalDirection,
    SignalStrength
)
from app.trading.strategies.scalping import ScalpingStrategy
from app.trading.strategies.swing import SwingStrategy
from app.trading.strategies.hold import HoldStrategy
from app.trading.strategies.smart_money import SmartMoneyStrategy
from app.trading.strategies.divergence import DivergenceStrategy


# Маппинг режимов к стратегиям
STRATEGY_MAP = {
    "SCALPING": ScalpingStrategy,
    "SWING": SwingStrategy,
    "HOLD": HoldStrategy,
    "POSITION": SwingStrategy,  # Alias
    "SMC": SmartMoneyStrategy,
    "SMART_MONEY": SmartMoneyStrategy,
    "DIVERGENCE": DivergenceStrategy,
}

# Комбинированные режимы (используют несколько стратегий)
COMBINED_MODES = {
    "ADVANCED_SWING": [SwingStrategy, SmartMoneyStrategy, DivergenceStrategy],
    "PRO_SCALPING": [ScalpingStrategy, SmartMoneyStrategy],
    "FULL_AUTO": [SwingStrategy, SmartMoneyStrategy, DivergenceStrategy, HoldStrategy],
}


def get_strategy(mode: str) -> BaseStrategy:
    """Получить стратегию по режиму"""
    strategy_class = STRATEGY_MAP.get(mode.upper(), SwingStrategy)
    return strategy_class()


def get_strategies_for_mode(mode: str) -> List[BaseStrategy]:
    """Получить список стратегий для комбинированного режима"""
    if mode.upper() in COMBINED_MODES:
        return [cls() for cls in COMBINED_MODES[mode.upper()]]
    return [get_strategy(mode)]


__all__ = [
    "BaseStrategy",
    "StrategyConfig",
    "StrategySignal",
    "SignalDirection",
    "SignalStrength",
    "ScalpingStrategy",
    "SwingStrategy",
    "HoldStrategy",
    "SmartMoneyStrategy",
    "DivergenceStrategy",
    "get_strategy",
    "get_strategies_for_mode",
    "STRATEGY_MAP",
    "COMBINED_MODES"
]
