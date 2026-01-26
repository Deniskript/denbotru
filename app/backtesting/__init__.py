"""
Backtesting module for Crypto AI Trader Bot

Компоненты:
- HistoricalDataLoader: загрузка данных с Bybit
- MarketSimulator: симуляция рынка в прошлом
- Backtester: главный движок бэктеста с Decision Brain
- BrainAdapter: адаптер для подключения реальной логики бота
- HistoricalDataProvider: провайдер исторических данных
- BacktestReporter: генерация детальных отчётов
"""

from .data_loader import HistoricalDataLoader
from .market_simulator import MarketSimulator
from .backtester import Backtester, BacktestTrade, BacktestResults, run_brain_backtest
from .reporter import BacktestReporter
from .data_mocker import HistoricalDataProvider, MockedModuleData, BacktestDataProvider
from .brain_adapter import BrainAdapter, BrainSignal

__all__ = [
    # Загрузка данных
    "HistoricalDataLoader",
    
    # Симуляция
    "MarketSimulator",
    "HistoricalDataProvider",
    "MockedModuleData",
    "BacktestDataProvider",
    
    # Brain
    "BrainAdapter",
    "BrainSignal",
    
    # Бэктестер
    "Backtester",
    "BacktestTrade",
    "BacktestResults",
    "run_brain_backtest",
    
    # Отчёты
    "BacktestReporter",
]
