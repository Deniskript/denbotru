from .base import BaseModule, Signal, SignalType
from .technical import TechnicalModule
from .news import NewsModule
from .market_data import MarketDataModule
from .sentiment import SentimentModule
from .whale import WhaleModule
from .aggregator import Aggregator, AggregatedAnalysis

# Глобальные экземпляры модулей
sentiment_module = SentimentModule()
news_module = NewsModule()
whale_module = WhaleModule()

__all__ = [
    "BaseModule", "Signal", "SignalType",
    "TechnicalModule", "NewsModule", "MarketDataModule", 
    "SentimentModule", "WhaleModule",
    "Aggregator", "AggregatedAnalysis",
    "sentiment_module", "news_module", "whale_module"
]
