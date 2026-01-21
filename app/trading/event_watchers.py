"""
Event Watchers - Мониторинг триггеров для срочного анализа
Работают 24/7, отслеживают важные события
"""
import asyncio
import logging
from typing import Dict, Any, Optional, Callable, List
from datetime import datetime, timedelta
from dataclasses import dataclass
from abc import ABC, abstractmethod

from app.core.config import settings
from app.core.redis import redis_client
from .models import TriggerType

logger = logging.getLogger(__name__)


@dataclass
class TriggerEvent:
    """Событие-триггер"""
    trigger_type: TriggerType
    symbol: str
    data: Dict[str, Any]
    importance: int  # 1-10
    message: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()


class BaseWatcher(ABC):
    """Базовый класс для наблюдателей"""
    
    name: str = "base"
    check_interval: int = 60  # секунды между проверками
    
    @abstractmethod
    async def check(self) -> List[TriggerEvent]:
        """Проверить на наличие триггеров"""
        pass


class PriceWatcher(BaseWatcher):
    """Следит за резкими движениями цены"""
    
    name = "price_watcher"
    check_interval = 30  # каждые 30 секунд
    
    # Пороги для триггера
    SPIKE_THRESHOLD_5M = 3.0   # 3% за 5 минут
    SPIKE_THRESHOLD_1H = 5.0   # 5% за час
    
    def __init__(self, data_provider):
        self.provider = data_provider
        self.price_cache: Dict[str, List[Dict]] = {}
    
    async def check(self) -> List[TriggerEvent]:
        """Проверить резкие движения цены"""
        triggers = []
        symbols = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "AVAX", "LINK", "MATIC"]
        
        for symbol in symbols:
            try:
                ticker = await self.provider.get_ticker(symbol)
                current_price = ticker.get("price", 0)
                
                if current_price == 0:
                    continue
                
                # Получаем предыдущую цену из кэша
                cache_key = f"price_5m:{symbol}"
                prev_data = await redis_client.get(cache_key)
                
                if prev_data:
                    prev_price = float(prev_data)
                    change_percent = ((current_price - prev_price) / prev_price) * 100
                    
                    if abs(change_percent) >= self.SPIKE_THRESHOLD_5M:
                        direction = "📈 PUMP" if change_percent > 0 else "📉 DUMP"
                        
                        triggers.append(TriggerEvent(
                            trigger_type=TriggerType.PRICE_SPIKE,
                            symbol=symbol,
                            data={
                                "current_price": current_price,
                                "prev_price": prev_price,
                                "change_percent": change_percent,
                                "timeframe": "5m"
                            },
                            importance=8 if abs(change_percent) >= 5 else 7,
                            message=f"{direction} {symbol}: {change_percent:+.2f}% за 5 минут!"
                        ))
                        
                        logger.warning(f"🔥 PRICE SPIKE: {symbol} {change_percent:+.2f}%")
                
                # Сохраняем текущую цену
                await redis_client.set(cache_key, str(current_price), expire=300)  # 5 минут
                
            except Exception as e:
                logger.error(f"PriceWatcher error for {symbol}: {e}")
        
        return triggers


class FundingWatcher(BaseWatcher):
    """Следит за экстремальным Funding Rate"""
    
    name = "funding_watcher"
    check_interval = 300  # каждые 5 минут
    
    EXTREME_POSITIVE = 0.1   # 0.1% = много лонгов
    EXTREME_NEGATIVE = -0.1  # -0.1% = много шортов
    
    def __init__(self, data_provider):
        self.provider = data_provider
    
    async def check(self) -> List[TriggerEvent]:
        """Проверить экстремальный funding rate"""
        triggers = []
        symbols = ["BTC", "ETH", "SOL", "BNB", "XRP"]
        
        for symbol in symbols:
            try:
                funding = await self.provider.get_funding_rate(symbol)
                rate = funding.get("funding_rate_percent", 0)
                
                if rate >= self.EXTREME_POSITIVE:
                    triggers.append(TriggerEvent(
                        trigger_type=TriggerType.FUNDING_EXTREME,
                        symbol=symbol,
                        data={"funding_rate": rate, "direction": "positive"},
                        importance=7,
                        message=f"⚠️ {symbol} Funding Rate ВЫСОКИЙ: {rate:.4f}% - много лонгов, риск дампа"
                    ))
                    logger.warning(f"🔥 FUNDING EXTREME: {symbol} {rate:.4f}%")
                    
                elif rate <= self.EXTREME_NEGATIVE:
                    triggers.append(TriggerEvent(
                        trigger_type=TriggerType.FUNDING_EXTREME,
                        symbol=symbol,
                        data={"funding_rate": rate, "direction": "negative"},
                        importance=7,
                        message=f"🔥 {symbol} Funding Rate НЕГАТИВНЫЙ: {rate:.4f}% - много шортов, возможен сквиз"
                    ))
                    logger.warning(f"🔥 FUNDING EXTREME: {symbol} {rate:.4f}%")
                    
            except Exception as e:
                logger.error(f"FundingWatcher error for {symbol}: {e}")
        
        return triggers


class NewsWatcher(BaseWatcher):
    """Следит за важными новостями"""
    
    name = "news_watcher"
    check_interval = 120  # каждые 2 минуты
    
    IMPORTANCE_THRESHOLD = 8  # Только очень важные новости
    
    # Ключевые слова для срочных новостей
    URGENT_KEYWORDS = [
        "etf approved", "etf approval", "sec approved",
        "hack", "hacked", "exploit", "stolen",
        "ban", "banned", "lawsuit",
        "partnership with", "major partnership",
        "bankruptcy", "insolvent"
    ]
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self._session = None
        self.seen_news: set = set()  # Уже обработанные новости
    
    async def check(self) -> List[TriggerEvent]:
        """Проверить важные новости"""
        import aiohttp
        
        triggers = []
        
        try:
            if self._session is None or self._session.closed:
                self._session = aiohttp.ClientSession()
            
            params = {
                "api_key": self.api_key,
                "lang": "EN",
                "sortOrder": "latest"
            }
            
            async with self._session.get(
                "https://min-api.cryptocompare.com/data/v2/news/",
                params=params
            ) as resp:
                if resp.status != 200:
                    return triggers
                
                data = await resp.json()
                raw_data = data.get("Data", [])
                news_list = raw_data[:10] if isinstance(raw_data, list) else []
                
                for news in news_list:
                    news_id = news.get("id", "")
                    
                    # Пропускаем уже обработанные
                    if news_id in self.seen_news:
                        continue
                    
                    self.seen_news.add(news_id)
                    
                    # Ограничиваем размер кэша
                    if len(self.seen_news) > 1000:
                        self.seen_news = set(list(self.seen_news)[-500:])
                    
                    title = news.get("title", "").lower()
                    body = news.get("body", "").lower()
                    text = title + " " + body
                    
                    # Проверяем на срочные ключевые слова
                    is_urgent = False
                    matched_keyword = ""
                    
                    for keyword in self.URGENT_KEYWORDS:
                        if keyword in text:
                            is_urgent = True
                            matched_keyword = keyword
                            break
                    
                    if is_urgent:
                        # Определяем монету
                        categories = news.get("categories", "")
                        symbol = "BTC"  # По умолчанию
                        
                        for s in ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE"]:
                            if s in categories.upper() or s.lower() in text:
                                symbol = s
                                break
                        
                        # Определяем sentiment
                        is_positive = any(k in matched_keyword for k in ["approved", "partnership"])
                        
                        triggers.append(TriggerEvent(
                            trigger_type=TriggerType.BREAKING_NEWS,
                            symbol=symbol,
                            data={
                                "title": news.get("title", ""),
                                "source": news.get("source_info", {}).get("name", ""),
                                "url": news.get("url", ""),
                                "keyword": matched_keyword,
                                "sentiment": "positive" if is_positive else "negative"
                            },
                            importance=9,
                            message=f"🚨 BREAKING: {news.get('title', '')[:100]}"
                        ))
                        
                        logger.warning(f"🔥 BREAKING NEWS: {news.get('title', '')[:50]}")
                        
        except Exception as e:
            logger.error(f"NewsWatcher error: {e}")
        
        return triggers


class SentimentWatcher(BaseWatcher):
    """Следит за экстремальным Fear & Greed Index"""
    
    name = "sentiment_watcher"
    check_interval = 3600  # каждый час
    
    EXTREME_FEAR = 15
    EXTREME_GREED = 85
    
    def __init__(self):
        self._session = None
        self.last_value: Optional[int] = None
    
    async def check(self) -> List[TriggerEvent]:
        """Проверить экстремальный Fear & Greed"""
        import aiohttp
        
        triggers = []
        
        try:
            if self._session is None or self._session.closed:
                self._session = aiohttp.ClientSession()
            
            async with self._session.get("https://api.alternative.me/fng/") as resp:
                if resp.status != 200:
                    return triggers
                
                data = await resp.json()
                fng_data = data.get("data", [{}])[0]
                value = int(fng_data.get("value", 50))
                
                # Проверяем только если значение изменилось значительно
                if self.last_value and abs(value - self.last_value) < 5:
                    return triggers
                
                self.last_value = value
                
                if value <= self.EXTREME_FEAR:
                    triggers.append(TriggerEvent(
                        trigger_type=TriggerType.SENTIMENT_EXTREME,
                        symbol="MARKET",
                        data={
                            "fear_greed": value,
                            "classification": "Extreme Fear",
                            "signal": "bullish"  # Контр-индикатор
                        },
                        importance=8,
                        message=f"🔥 EXTREME FEAR: Fear & Greed = {value} - исторически хорошее время для покупки!"
                    ))
                    logger.warning(f"🔥 SENTIMENT EXTREME: Fear & Greed = {value}")
                    
                elif value >= self.EXTREME_GREED:
                    triggers.append(TriggerEvent(
                        trigger_type=TriggerType.SENTIMENT_EXTREME,
                        symbol="MARKET",
                        data={
                            "fear_greed": value,
                            "classification": "Extreme Greed",
                            "signal": "bearish"  # Контр-индикатор
                        },
                        importance=8,
                        message=f"⚠️ EXTREME GREED: Fear & Greed = {value} - рынок перегрет, осторожность!"
                    ))
                    logger.warning(f"🔥 SENTIMENT EXTREME: Fear & Greed = {value}")
                    
        except Exception as e:
            logger.error(f"SentimentWatcher error: {e}")
        
        return triggers


class EventWatcherManager:
    """Менеджер всех наблюдателей"""
    
    def __init__(self, data_provider, news_api_key: str):
        self.watchers: List[BaseWatcher] = [
            PriceWatcher(data_provider),
            FundingWatcher(data_provider),
            NewsWatcher(news_api_key),
            SentimentWatcher()
        ]
        
        self.on_trigger: Optional[Callable] = None  # Callback при триггере
        self._running = False
    
    def set_trigger_callback(self, callback: Callable):
        """Установить callback для обработки триггеров"""
        self.on_trigger = callback
    
    async def start(self):
        """Запустить все наблюдатели"""
        self._running = True
        logger.info("🚀 Event Watchers started")
        
        tasks = [self._run_watcher(watcher) for watcher in self.watchers]
        await asyncio.gather(*tasks)
    
    async def stop(self):
        """Остановить наблюдатели"""
        self._running = False
        logger.info("🛑 Event Watchers stopped")
    
    async def _run_watcher(self, watcher: BaseWatcher):
        """Запустить отдельный наблюдатель"""
        while self._running:
            try:
                triggers = await watcher.check()
                
                for trigger in triggers:
                    logger.info(f"🔔 Trigger: {trigger.trigger_type.value} - {trigger.symbol}")
                    
                    if self.on_trigger:
                        await self.on_trigger(trigger)
                
            except Exception as e:
                logger.error(f"Watcher {watcher.name} error: {e}")
            
            await asyncio.sleep(watcher.check_interval)
