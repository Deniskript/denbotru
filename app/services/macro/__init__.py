"""
Macro Analysis Services
"""

import logging

logger = logging.getLogger(__name__)

__all__ = []

try:
    from .macro_analyzer import macro_analyzer, MacroAnalyzer, MacroSentiment, MacroAnalysisResult
    __all__.extend(["macro_analyzer", "MacroAnalyzer", "MacroSentiment", "MacroAnalysisResult"])
except ImportError as e:
    logger.warning(f"macro_analyzer not available: {e}")

try:
    from .calendar import economic_calendar, EconomicCalendar, EconomicEvent
    __all__.extend(["economic_calendar", "EconomicCalendar", "EconomicEvent"])
except ImportError as e:
    logger.warning(f"calendar not available: {e}")

try:
    from .market_correlations import market_data, MarketData
    __all__.extend(["market_data", "MarketData"])
except ImportError as e:
    logger.warning(f"market_correlations not available: {e}")

try:
    from .fred_client import fred_client, FREDClient
    __all__.extend(["fred_client", "FREDClient"])
except ImportError as e:
    logger.warning(f"fred_client not available: {e}")
