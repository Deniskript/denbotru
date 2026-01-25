"""
News Aggregator
Агрегация новостей из всех источников
"""

import asyncio
import logging
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from collections import deque

# Импорты с обработкой ошибок
try:
    from app.services.news.telegram_monitor import telegram_monitor, TelegramNews
    TELEGRAM_AVAILABLE = True
except ImportError:
    telegram_monitor = None
    TelegramNews = None
    TELEGRAM_AVAILABLE = False

try:
    from app.services.news.news_classifier import news_classifier, ClassifiedNews, NewsImpact
    CLASSIFIER_AVAILABLE = True
except ImportError:
    news_classifier = None
    ClassifiedNews = None
    NewsImpact = None
    CLASSIFIER_AVAILABLE = False

try:
    from app.services.news.rss_parser import rss_parser
    RSS_AVAILABLE = True
except ImportError:
    rss_parser = None
    RSS_AVAILABLE = False

try:
    from app.services.news.web_scraper import web_scraper
    WEB_AVAILABLE = True
except ImportError:
    web_scraper = None
    WEB_AVAILABLE = False

logger = logging.getLogger(__name__)


@dataclass
class AggregatedNews:
    """Агрегированная новость"""
    id: str
    text: str
    source: str
    source_type: str  # telegram, rss, web, api
    url: Optional[str]
    timestamp: datetime
    
    # Классификация
    classification: Optional[ClassifiedNews] = None
    
    # Метаданные
    is_processed: bool = False
    duplicates: List[str] = field(default_factory=list)


class NewsAggregator:
    """
    Главный агрегатор новостей из всех источников
    """
    
    def __init__(self):
        self._news_buffer: deque = deque(maxlen=1000)
        self._lock = asyncio.Lock()
        self._is_running = False
        self._tasks: List[asyncio.Task] = []
        
        # Для дедупликации
        self._seen_hashes: deque = deque(maxlen=5000)
        
        # Callbacks
        self._on_critical_news: List[Callable] = []
        self._on_high_impact_news: List[Callable] = []
    
    async def start(self):
        """Запустить агрегатор"""
        if self._is_running:
            return
        
        logger.info("Starting News Aggregator...")
        self._is_running = True
        
        # Запускаем источники
        self._tasks = []
        
        if TELEGRAM_AVAILABLE:
            self._tasks.append(asyncio.create_task(self._run_telegram_monitor()))
        
        if RSS_AVAILABLE:
            self._tasks.append(asyncio.create_task(self._run_rss_fetcher()))
        
        if WEB_AVAILABLE:
            self._tasks.append(asyncio.create_task(self._run_web_scraper()))
        
        self._tasks.append(asyncio.create_task(self._run_api_fetcher()))
        
        if CLASSIFIER_AVAILABLE:
            self._tasks.append(asyncio.create_task(self._run_processor()))
        
        logger.info("News Aggregator started")
    
    async def stop(self):
        """Остановить агрегатор"""
        self._is_running = False
        
        for task in self._tasks:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        
        if TELEGRAM_AVAILABLE and telegram_monitor:
            await telegram_monitor.stop()
        logger.info("News Aggregator stopped")
    
    async def _run_telegram_monitor(self):
        """Мониторинг Telegram"""
        if not TELEGRAM_AVAILABLE or not telegram_monitor:
            logger.warning("Telegram monitoring not available")
            return
        
        try:
            # Подписываемся на новости
            telegram_monitor.on_news(self._handle_telegram_news)
            
            # Запускаем мониторинг
            await telegram_monitor.start()
            
            # Держим задачу живой
            while self._is_running:
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.error(f"Telegram monitor error: {e}")
    
    async def _handle_telegram_news(self, news: TelegramNews):
        """Обработка новости из Telegram"""
        # Проверяем дубликат
        news_hash = self._get_hash(news.text)
        if news_hash in self._seen_hashes:
            return
        
        self._seen_hashes.append(news_hash)
        
        # Создаём агрегированную новость
        aggregated = AggregatedNews(
            id=f"tg_{news.channel_id}_{news.message_id}",
            text=news.text,
            source=f"@{news.channel_username}",
            source_type="telegram",
            url=None,
            timestamp=news.timestamp
        )
        
        # Добавляем в буфер
        async with self._lock:
            self._news_buffer.append(aggregated)
    
    async def _run_rss_fetcher(self):
        """Фетчер RSS"""
        while self._is_running:
            try:
                news_items = await rss_parser.fetch_all()
                
                for item in news_items:
                    news_hash = self._get_hash(item.get("title", ""))
                    if news_hash in self._seen_hashes:
                        continue
                    
                    self._seen_hashes.append(news_hash)
                    
                    aggregated = AggregatedNews(
                        id=f"rss_{hash(item.get('url', ''))}",
                        text=item.get("title", "") + ". " + item.get("summary", ""),
                        source=item.get("source", "rss"),
                        source_type="rss",
                        url=item.get("url"),
                        timestamp=item.get("published", datetime.utcnow())
                    )
                    
                    async with self._lock:
                        self._news_buffer.append(aggregated)
                
            except Exception as e:
                logger.error(f"RSS fetcher error: {e}")
            
            await asyncio.sleep(300)  # Каждые 5 минут
    
    async def _run_web_scraper(self):
        """AI веб-скрапер"""
        while self._is_running:
            try:
                news_items = await web_scraper.scrape_top_sites()
                
                for item in news_items:
                    news_hash = self._get_hash(item.get("title", ""))
                    if news_hash in self._seen_hashes:
                        continue
                    
                    self._seen_hashes.append(news_hash)
                    
                    aggregated = AggregatedNews(
                        id=f"web_{hash(item.get('url', ''))}",
                        text=item.get("title", "") + ". " + item.get("content", ""),
                        source=item.get("source", "web"),
                        source_type="web",
                        url=item.get("url"),
                        timestamp=datetime.utcnow()
                    )
                    
                    async with self._lock:
                        self._news_buffer.append(aggregated)
                
            except Exception as e:
                logger.error(f"Web scraper error: {e}")
            
            await asyncio.sleep(600)  # Каждые 10 минут
    
    async def _run_api_fetcher(self):
        """Фетчер из API (CryptoCompare)"""
        while self._is_running:
            try:
                from app.modules.news import NewsModule
                news_module = NewsModule()
                
                for symbol in ["BTC", "ETH", "SOL"]:
                    try:
                        result = await news_module.deep_analyze(symbol)
                        
                        for item in result.get("data", {}).get("important_news", []):
                            title = item.get("title", "")
                            if not title:
                                continue
                            
                            news_hash = self._get_hash(title)
                            if news_hash in self._seen_hashes:
                                continue
                            
                            self._seen_hashes.append(news_hash)
                            
                            aggregated = AggregatedNews(
                                id=f"api_{hash(item.get('url', ''))}",
                                text=title,
                                source=item.get("source", "CryptoCompare"),
                                source_type="api",
                                url=item.get("url"),
                                timestamp=datetime.utcnow()
                            )
                            
                            async with self._lock:
                                self._news_buffer.append(aggregated)
                    except Exception as e:
                        logger.debug(f"API fetch for {symbol} error: {e}")
                
            except Exception as e:
                logger.error(f"API fetcher error: {e}")
            
            await asyncio.sleep(300)  # Каждые 5 минут
    
    async def _run_processor(self):
        """Обработчик новостей (классификация)"""
        while self._is_running:
            try:
                # Берём необработанные новости
                to_process = []
                async with self._lock:
                    for news in self._news_buffer:
                        if not news.is_processed:
                            to_process.append(news)
                
                for news in to_process[:10]:  # Обрабатываем по 10 за раз
                    try:
                        # Классифицируем
                        classification = await news_classifier.classify(
                            text=news.text,
                            source=news.source,
                            timestamp=news.timestamp.isoformat() if news.timestamp else None,
                            use_ai=False  # Отключаем AI для скорости, используем эвристики
                        )
                        
                        news.classification = classification
                        news.is_processed = True
                        
                        # Уведомляем о важных новостях
                        if classification.impact == NewsImpact.CRITICAL:
                            await self._notify_critical(news)
                        elif classification.impact == NewsImpact.HIGH:
                            await self._notify_high_impact(news)
                        
                    except Exception as e:
                        logger.error(f"Classification error: {e}")
                        news.is_processed = True  # Пропускаем
                    
                    await asyncio.sleep(0.1)  # Rate limiting
                
            except Exception as e:
                logger.error(f"Processor error: {e}")
            
            await asyncio.sleep(5)
    
    async def _notify_critical(self, news: AggregatedNews):
        """Уведомить о критической новости"""
        logger.warning(f"CRITICAL NEWS: {news.text[:100]}")
        for callback in self._on_critical_news:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(news)
                else:
                    callback(news)
            except Exception as e:
                logger.error(f"Critical callback error: {e}")
    
    async def _notify_high_impact(self, news: AggregatedNews):
        """Уведомить о важной новости"""
        logger.info(f"HIGH IMPACT NEWS: {news.text[:100]}")
        for callback in self._on_high_impact_news:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(news)
                else:
                    callback(news)
            except Exception as e:
                logger.error(f"High impact callback error: {e}")
    
    def on_critical_news(self, callback: Callable):
        """Подписка на критические новости"""
        self._on_critical_news.append(callback)
    
    def on_high_impact_news(self, callback: Callable):
        """Подписка на важные новости"""
        self._on_high_impact_news.append(callback)
    
    def _get_hash(self, text: str) -> str:
        """Хэш для дедупликации"""
        # Нормализуем текст
        normalized = text.lower().strip()[:200]
        return hashlib.md5(normalized.encode()).hexdigest()
    
    async def get_recent_news(
        self,
        limit: int = 50,
        min_impact: str = None,
        coins: List[str] = None,
        hours: int = 24
    ) -> List[AggregatedNews]:
        """Получить последние новости"""
        since = datetime.utcnow() - timedelta(hours=hours)
        
        async with self._lock:
            news = [
                n for n in self._news_buffer
                if n.timestamp and n.timestamp.replace(tzinfo=None) >= since
            ]
        
        # Фильтры
        if min_impact:
            impact_order = ["low", "medium", "high", "critical"]
            min_idx = impact_order.index(min_impact) if min_impact in impact_order else 0
            news = [
                n for n in news
                if n.classification and impact_order.index(n.classification.impact.value) >= min_idx
            ]
        
        if coins:
            coins_upper = [c.upper() for c in coins]
            news = [
                n for n in news
                if n.classification and any(c in coins_upper for c in n.classification.mentioned_coins)
            ]
        
        # Сортируем
        news.sort(key=lambda x: (
            x.classification.impact_score if x.classification else 0,
            x.timestamp
        ), reverse=True)
        
        return news[:limit]
    
    async def get_news_summary(self, coins: List[str] = None) -> Dict:
        """Получить сводку новостей"""
        news = await self.get_recent_news(limit=100, coins=coins, hours=24)
        
        critical_count = sum(1 for n in news if n.classification and n.classification.impact == NewsImpact.CRITICAL)
        high_count = sum(1 for n in news if n.classification and n.classification.impact == NewsImpact.HIGH)
        
        # Общий sentiment
        sentiments = [n.classification.sentiment_score for n in news if n.classification]
        avg_sentiment = sum(sentiments) / len(sentiments) if sentiments else 0
        
        return {
            "total_news": len(news),
            "critical_count": critical_count,
            "high_impact_count": high_count,
            "average_sentiment": avg_sentiment,
            "sentiment_label": "bullish" if avg_sentiment > 0.2 else ("bearish" if avg_sentiment < -0.2 else "neutral"),
            "top_news": [
                {
                    "text": n.text[:200],
                    "source": n.source,
                    "impact": n.classification.impact.value if n.classification else "unknown",
                    "sentiment": n.classification.sentiment.value if n.classification else "unknown"
                }
                for n in news[:5]
            ]
        }


# Глобальный instance
news_aggregator = NewsAggregator()
