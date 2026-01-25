"""
AI Web Scraper
Парсинг сайтов через AI (OpenRouter) и Jina Reader
"""

import asyncio
import logging
import json
from datetime import datetime
from typing import Dict, List, Optional

# aiohttp может быть недоступен
try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False

logger = logging.getLogger(__name__)


class WebScraper:
    """
    AI-powered веб-скрапер через Jina Reader API
    """
    
    # Сайты для скрапинга
    SITES = {
        "investing_news": {
            "url": "https://www.investing.com/news/cryptocurrency-news",
            "priority": "high"
        },
        "coindesk_markets": {
            "url": "https://www.coindesk.com/markets",
            "priority": "high"
        }
    }
    
    # Jina Reader API (бесплатно)
    JINA_READER_URL = "https://r.jina.ai/"
    
    def __init__(self):
        self._session = None
    
    async def _get_session(self):
        if not AIOHTTP_AVAILABLE:
            return None
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    async def scrape_top_sites(self) -> List[Dict]:
        """Скрапинг топ сайтов"""
        if not AIOHTTP_AVAILABLE:
            logger.warning("aiohttp not available for web scraping")
            return []
        
        all_news = []
        
        for name, config in self.SITES.items():
            try:
                news = await self._scrape_site(name, config["url"])
                all_news.extend(news)
            except Exception as e:
                logger.error(f"Scrape {name} error: {e}")
            
            await asyncio.sleep(2)  # Rate limiting
        
        return all_news
    
    async def _scrape_site(self, name: str, url: str) -> List[Dict]:
        """Скрапинг одного сайта через Jina Reader"""
        try:
            jina_url = f"{self.JINA_READER_URL}{url}"
            
            session = await self._get_session()
            headers = {
                "Accept": "application/json"
            }
            
            async with session.get(jina_url, headers=headers, timeout=30) as response:
                if response.status != 200:
                    logger.warning(f"Jina returned {response.status} for {url}")
                    return []
                
                data = await response.json()
            
            # Парсим результат
            content = data.get("data", {}).get("content", "")
            
            if not content:
                return []
            
            # Извлекаем новости через AI
            news = await self._extract_news_with_ai(content, name, url)
            
            return news
            
        except Exception as e:
            logger.error(f"Scrape error for {url}: {e}")
            return []
    
    async def _extract_news_with_ai(
        self, 
        content: str, 
        source: str, 
        url: str
    ) -> List[Dict]:
        """Извлечь новости из контента через AI"""
        
        try:
            from app.services.ai.openrouter import OpenRouterClient
        except ImportError:
            logger.warning("OpenRouterClient not available for web scraping")
            return []
        
        prompt = f"""Извлеки последние крипто-новости из текста страницы.

ТЕКСТ:
{content[:5000]}

ЗАДАЧА:
Найди 5-10 самых важных новостей о криптовалютах.
Для каждой новости дай:
- title: заголовок
- summary: краткое описание (1-2 предложения)

ФОРМАТ ОТВЕТА (строго JSON массив):
[
    {{"title": "Заголовок новости", "summary": "Краткое описание"}},
    ...
]

Только JSON массив, без дополнительного текста."""

        try:
            ai_client = OpenRouterClient()
            response = await ai_client.complete(
                prompt=prompt,
                max_tokens=1000,
                temperature=0.3
            )
            
            news_list = json.loads(response)
            
            return [
                {
                    "title": item.get("title", ""),
                    "content": item.get("summary", ""),
                    "source": source,
                    "url": url,
                    "timestamp": datetime.utcnow()
                }
                for item in news_list
                if item.get("title")
            ]
            
        except Exception as e:
            logger.error(f"AI extraction error: {e}")
            return []


# Глобальный instance
web_scraper = WebScraper()
