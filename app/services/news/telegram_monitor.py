"""
Telegram Channel Monitor
Мониторинг крипто-каналов в реальном времени через Telethon
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Callable
from dataclasses import dataclass, field
import re
import os

logger = logging.getLogger(__name__)

# Проверяем наличие telethon
try:
    from telethon import TelegramClient, events
    from telethon.tl.types import Channel, Message
    from telethon.errors import FloodWaitError, ChannelPrivateError
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False
    logger.warning("Telethon not installed. Telegram monitoring disabled.")


@dataclass
class TelegramNews:
    """Новость из Telegram"""
    channel_id: int
    channel_name: str
    channel_username: str
    message_id: int
    text: str
    timestamp: datetime
    has_media: bool = False
    views: int = 0
    forwards: int = 0
    # Аналитика
    impact_score: float = 0.0
    sentiment: float = 0.0
    categories: List[str] = field(default_factory=list)
    mentioned_coins: List[str] = field(default_factory=list)
    is_urgent: bool = False


class TelegramMonitor:
    """
    Мониторинг Telegram каналов для получения крипто-новостей
    """
    
    # Каналы для мониторинга (username без @)
    CHANNELS = {
        # 🔥 Срочные новости
        "tier10k": {"priority": "critical", "lang": "en"},
        "WuBlockchain": {"priority": "critical", "lang": "en"},
        "CryptoNewsAlerts": {"priority": "high", "lang": "en"},
        
        # 🐋 Whale alerts
        "whale_alert_io": {"priority": "high", "lang": "en"},
        
        # 📊 Аналитика
        "CoinGlass_org": {"priority": "high", "lang": "en"},
        "cryptoquant_official": {"priority": "medium", "lang": "en"},
        
        # 📰 Новости
        "coinaborat": {"priority": "medium", "lang": "ru"},
        "bits_media": {"priority": "medium", "lang": "ru"},
        
        # 🏛️ Макро
        "WatcherGuru": {"priority": "medium", "lang": "en"},
    }
    
    # Ключевые слова для определения важности
    URGENT_KEYWORDS = [
        "breaking", "urgent", "alert", "just in", "flash",
        "hack", "exploit", "rug", "scam", "arrest",
        "sec", "lawsuit", "ban", "approved", "etf",
        "срочно", "взлом", "скам"
    ]
    
    COIN_PATTERNS = [
        r'\b(BTC|Bitcoin)\b',
        r'\b(ETH|Ethereum)\b',
        r'\b(SOL|Solana)\b',
        r'\b(BNB|Binance)\b',
        r'\b(XRP|Ripple)\b',
        r'\b(DOGE|Dogecoin)\b',
        r'\b(ADA|Cardano)\b',
        r'\b(AVAX|Avalanche)\b',
        r'\b(LINK|Chainlink)\b',
    ]
    
    def __init__(
        self,
        api_id: int = 38720193,
        api_hash: str = "7188ac99e92f4b6e190cd9a3c3bfd603",
        session_name: str = "crypto_news_bot"
    ):
        self.api_id = api_id
        self.api_hash = api_hash
        self.session_name = session_name
        
        self.client: Optional[object] = None
        self.is_running = False
        self._callbacks: List[Callable] = []
        self._news_buffer: List[TelegramNews] = []
        self._buffer_lock = asyncio.Lock()
        self._subscribed_channels: Dict = {}
        
        # Компилируем regex паттерны
        self._coin_regex = [re.compile(p, re.IGNORECASE) for p in self.COIN_PATTERNS]
        self._urgent_pattern = re.compile(
            '|'.join(self.URGENT_KEYWORDS), 
            re.IGNORECASE
        )
    
    async def start(self):
        """Запустить мониторинг"""
        if not TELETHON_AVAILABLE:
            logger.error("Telethon not available. Install with: pip install telethon")
            return
        
        if self.is_running:
            logger.warning("Telegram monitor already running")
            return
        
        try:
            logger.info("Starting Telegram monitor...")
            
            # Создаём директорию для сессий
            sessions_dir = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'sessions')
            os.makedirs(sessions_dir, exist_ok=True)
            session_path = os.path.join(sessions_dir, self.session_name)
            
            # Создаём клиент
            self.client = TelegramClient(
                session_path,
                self.api_id,
                self.api_hash
            )
            
            await self.client.start()
            
            # Подписываемся на каналы
            await self._subscribe_to_channels()
            
            if self._subscribed_channels:
                # Регистрируем обработчик новых сообщений
                @self.client.on(events.NewMessage(chats=list(self._subscribed_channels.keys())))
                async def handle_new_message(event):
                    await self._process_message(event.message, event.chat)
            
            self.is_running = True
            logger.info(f"Telegram monitor started, watching {len(self._subscribed_channels)} channels")
            
        except Exception as e:
            logger.error(f"Failed to start Telegram monitor: {e}")
            raise
    
    async def stop(self):
        """Остановить мониторинг"""
        if not self.is_running:
            return
        
        self.is_running = False
        
        if self.client:
            await self.client.disconnect()
            self.client = None
        
        logger.info("Telegram monitor stopped")
    
    async def _subscribe_to_channels(self):
        """Подписаться на каналы"""
        if not TELETHON_AVAILABLE:
            return
        
        self._subscribed_channels = {}
        
        for username, config in self.CHANNELS.items():
            try:
                entity = await self.client.get_entity(username)
                
                if isinstance(entity, Channel):
                    self._subscribed_channels[entity.id] = {
                        "username": username,
                        "title": entity.title,
                        **config
                    }
                    logger.info(f"Subscribed to @{username} ({entity.title})")
                    
            except ChannelPrivateError:
                logger.warning(f"Channel @{username} is private, skipping")
            except FloodWaitError as e:
                logger.warning(f"Flood wait {e.seconds}s, waiting...")
                await asyncio.sleep(e.seconds)
            except Exception as e:
                logger.debug(f"Failed to subscribe to @{username}: {e}")
    
    async def _process_message(self, message, chat):
        """Обработать новое сообщение"""
        if not TELETHON_AVAILABLE:
            return
        
        if not message.text:
            return
        
        channel_info = self._subscribed_channels.get(chat.id, {})
        
        # Создаём объект новости
        news = TelegramNews(
            channel_id=chat.id,
            channel_name=chat.title,
            channel_username=channel_info.get("username", ""),
            message_id=message.id,
            text=message.text,
            timestamp=message.date,
            has_media=message.media is not None,
            views=message.views or 0,
            forwards=message.forwards or 0
        )
        
        # Анализируем
        news.mentioned_coins = self._extract_coins(message.text)
        news.is_urgent = self._is_urgent(message.text)
        news.impact_score = self._calculate_impact(news, channel_info)
        
        # Добавляем в буфер
        async with self._buffer_lock:
            self._news_buffer.append(news)
            # Ограничиваем буфер
            if len(self._news_buffer) > 1000:
                self._news_buffer = self._news_buffer[-500:]
        
        # Вызываем callbacks для срочных новостей
        if news.is_urgent or news.impact_score >= 70:
            await self._notify_callbacks(news)
        
        logger.info(f"New message from @{news.channel_username}: {news.text[:100]}...")
    
    def _extract_coins(self, text: str) -> List[str]:
        """Извлечь упомянутые монеты"""
        coins = []
        for regex in self._coin_regex:
            matches = regex.findall(text)
            coins.extend([m.upper() if isinstance(m, str) else m[0].upper() for m in matches])
        return list(set(coins))
    
    def _is_urgent(self, text: str) -> bool:
        """Проверить срочность"""
        return bool(self._urgent_pattern.search(text))
    
    def _calculate_impact(self, news: TelegramNews, channel_info: Dict) -> float:
        """Рассчитать impact score"""
        score = 0.0
        
        # Базовый score от приоритета канала
        priority_scores = {"critical": 40, "high": 30, "medium": 20, "low": 10}
        score += priority_scores.get(channel_info.get("priority", "low"), 10)
        
        # Срочность
        if news.is_urgent:
            score += 30
        
        # Упоминание конкретных монет
        if news.mentioned_coins:
            score += 10
        
        # Views/forwards (нормализуем)
        if news.views > 10000:
            score += 10
        if news.forwards > 100:
            score += 10
        
        return min(100, score)
    
    async def _notify_callbacks(self, news: TelegramNews):
        """Уведомить подписчиков о важной новости"""
        for callback in self._callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(news)
                else:
                    callback(news)
            except Exception as e:
                logger.error(f"Callback error: {e}")
    
    def on_news(self, callback: Callable):
        """Подписаться на новости"""
        self._callbacks.append(callback)
    
    async def get_recent_news(
        self, 
        limit: int = 50,
        min_impact: float = 0,
        coins: List[str] = None
    ) -> List[TelegramNews]:
        """Получить последние новости"""
        async with self._buffer_lock:
            news = self._news_buffer.copy()
        
        # Фильтруем
        if min_impact > 0:
            news = [n for n in news if n.impact_score >= min_impact]
        
        if coins:
            coins_upper = [c.upper() for c in coins]
            news = [n for n in news if any(c in coins_upper for c in n.mentioned_coins)]
        
        # Сортируем по времени
        news.sort(key=lambda x: x.timestamp, reverse=True)
        
        return news[:limit]
    
    async def fetch_history(self, hours: int = 24) -> List[TelegramNews]:
        """Загрузить историю сообщений"""
        if not self.client or not TELETHON_AVAILABLE:
            return []
        
        all_news = []
        since = datetime.utcnow() - timedelta(hours=hours)
        
        for channel_id, channel_info in self._subscribed_channels.items():
            try:
                async for message in self.client.iter_messages(
                    channel_id,
                    limit=100,
                    offset_date=datetime.utcnow()
                ):
                    if message.date.replace(tzinfo=None) < since:
                        break
                    
                    if not message.text:
                        continue
                    
                    news = TelegramNews(
                        channel_id=channel_id,
                        channel_name=channel_info.get("title", ""),
                        channel_username=channel_info.get("username", ""),
                        message_id=message.id,
                        text=message.text,
                        timestamp=message.date,
                        has_media=message.media is not None,
                        views=message.views or 0,
                        forwards=message.forwards or 0
                    )
                    
                    news.mentioned_coins = self._extract_coins(message.text)
                    news.is_urgent = self._is_urgent(message.text)
                    news.impact_score = self._calculate_impact(news, channel_info)
                    
                    all_news.append(news)
                
                await asyncio.sleep(1)  # Rate limiting
                
            except Exception as e:
                logger.error(f"Failed to fetch history for {channel_info.get('username')}: {e}")
        
        return sorted(all_news, key=lambda x: x.timestamp, reverse=True)


# Глобальный instance
telegram_monitor = TelegramMonitor()
