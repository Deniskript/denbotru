"""
News Services - Агрегация и анализ новостей
"""

import logging

logger = logging.getLogger(__name__)

__all__ = []

# Импорты с обработкой ошибок
try:
    from .telegram_monitor import telegram_monitor, TelegramMonitor, TelegramNews
    __all__.extend(["telegram_monitor", "TelegramMonitor", "TelegramNews"])
except ImportError as e:
    logger.warning(f"telegram_monitor not available: {e}")

try:
    from .news_classifier import news_classifier, NewsClassifier, ClassifiedNews, NewsImpact, NewsSentiment
    __all__.extend(["news_classifier", "NewsClassifier", "ClassifiedNews", "NewsImpact", "NewsSentiment"])
except ImportError as e:
    logger.warning(f"news_classifier not available: {e}")

try:
    from .rss_parser import rss_parser, RSSParser
    __all__.extend(["rss_parser", "RSSParser"])
except ImportError as e:
    logger.warning(f"rss_parser not available: {e}")

try:
    from .web_scraper import web_scraper, WebScraper
    __all__.extend(["web_scraper", "WebScraper"])
except ImportError as e:
    logger.warning(f"web_scraper not available: {e}")

try:
    from .aggregator import news_aggregator, NewsAggregator, AggregatedNews
    __all__.extend(["news_aggregator", "NewsAggregator", "AggregatedNews"])
except ImportError as e:
    logger.warning(f"aggregator not available: {e}")
