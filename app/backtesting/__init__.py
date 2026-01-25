"""
Backtesting module for Crypto AI Trader Bot

Компоненты:
- HistoricalDataLoader: загрузка данных с Bybit
- MarketSimulator: симуляция рынка в прошлом
- Backtester: главный движок бэктеста
- BacktestReporter: генерация отчётов
"""

from .data_loader import HistoricalDataLoader
from .market_simulator import MarketSimulator
from .backtester import Backtester, BacktestTrade, BacktestResults
from .reporter import BacktestReporter

__all__ = [
    "HistoricalDataLoader",
    "MarketSimulator",
    "Backtester",
    "BacktestTrade",
    "BacktestResults",
    "BacktestReporter",
]
