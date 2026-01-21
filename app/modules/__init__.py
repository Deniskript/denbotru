from .base import BaseModule, Signal, SignalType
from .technical import TechnicalModule
from .news import NewsModule
from .market_data import MarketDataModule
from .sentiment import SentimentModule
from .whale import WhaleModule
from .aggregator import Aggregator, AggregatedAnalysis

__all__ = [
    "BaseModule", "Signal", "SignalType",
    "TechnicalModule", "NewsModule", "MarketDataModule", 
    "SentimentModule", "WhaleModule",
    "Aggregator", "AggregatedAnalysis"
]
