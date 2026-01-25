"""
RSS Parser
Парсинг RSS лент крипто-изданий
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List

# aiohttp может быть недоступен
try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False

logger = logging.getLogger(__name__)

# Проверяем наличие feedparser
try:
    import feedparser
    FEEDPARSER_AVAILABLE = True
except ImportError:
    FEEDPARSER_AVAILABLE = False
    logger.warning("feedparser not installed. RSS parsing disabled.")


class RSSParser:
    """
    Парсер RSS лент
    """
    
    RSS_FEEDS = {
        "coindesk": {
            "url": "https://www.coindesk.com/arc/outboundfeeds/rss/",
            "priority": "high"
        },
        "cointelegraph": {
            "url": "https://cointelegraph.com/rss",
            "priority": "high"
        },
        "decrypt": {
            "url": "https://decrypt.co/feed",
            "priority": "medium"
        },
        "theblock": {
            "url": "https://www.theblock.co/rss.xml",
            "priority": "high"
        },
        "bitcoinmagazine": {
            "url": "https://bitcoinmagazine.com/feed",
            "priority": "medium"
        }
    }
    
    def __init__(self):
        self._cache = {}
        self._cache_ttl = 300  # 5 минут
    
    async def fetch_all(self) -> List[Dict]:
        """Получить новости из всех RSS"""
        if not FEEDPARSER_AVAILABLE or not AIOHTTP_AVAILABLE:
            logger.warning("feedparser or aiohttp not available")
            return []
        
        all_news = []
        
        tasks = [
            self._fetch_feed(name, config)
            for name, config in self.RSS_FEEDS.items()
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, list):
                all_news.extend(result)
            elif isinstance(result, Exception):
                logger.error(f"RSS fetch error: {result}")
        
        return all_news
    
    async def _fetch_feed(self, name: str, config: Dict) -> List[Dict]:
        """Получить новости из одного RSS"""
        if not FEEDPARSER_AVAILABLE or not AIOHTTP_AVAILABLE:
            return []
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(config["url"], timeout=15) as response:
                    if response.status != 200:
                        logger.warning(f"RSS {name} returned {response.status}")
                        return []
                    
                    content = await response.text()
            
            feed = feedparser.parse(content)
            
            news = []
            for entry in feed.entries[:20]:  # Последние 20
                try:
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        published = datetime(*entry.published_parsed[:6])
                    else:
                        published = datetime.utcnow()
                except Exception:
                    published = datetime.utcnow()
                
                news.append({
                    "title": entry.get("title", ""),
                    "summary": entry.get("summary", "")[:500] if entry.get("summary") else "",
                    "url": entry.get("link", ""),
                    "source": name,
                    "published": published,
                    "priority": config["priority"]
                })
            
            return news
            
        except Exception as e:
            logger.error(f"RSS {name} error: {e}")
            return []


# Глобальный instance
rss_parser = RSSParser()
