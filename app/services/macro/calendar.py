"""
Economic Calendar
Экономический календарь через парсинг и статические данные
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# aiohttp может быть недоступен
try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False


@dataclass
class EconomicEvent:
    """Экономическое событие"""
    name: str
    datetime: datetime
    country: str
    importance: str  # low, medium, high
    actual: Optional[str] = None
    forecast: Optional[str] = None
    previous: Optional[str] = None


class EconomicCalendar:
    """
    Экономический календарь
    Парсинг через Jina Reader + AI extraction
    """
    
    INVESTING_CALENDAR_URL = "https://www.investing.com/economic-calendar/"
    
    # Важные события для отслеживания
    IMPORTANT_EVENTS = [
        # США
        "Federal Funds Rate", "FOMC", "Fed Interest Rate Decision",
        "CPI", "Core CPI", "Consumer Price Index",
        "Non-Farm Payrolls", "Nonfarm Payrolls", "NFP",
        "GDP", "Gross Domestic Product",
        "Unemployment Rate", "Initial Jobless Claims",
        "PPI", "Producer Price Index",
        "Retail Sales", "Core Retail Sales",
        "ISM Manufacturing PMI", "ISM Services PMI",
        "Fed Chair Powell Speaks", "Jackson Hole",
        
        # Глобальные
        "ECB Interest Rate Decision", "ECB Rate",
        "BOE Interest Rate Decision",
        "BOJ Interest Rate Decision",
    ]
    
    def __init__(self):
        self._cache = None
        self._cache_time = None
        self._cache_ttl = 3600  # 1 час
    
    async def get_upcoming_events(self, days: int = 7) -> List[EconomicEvent]:
        """Получить предстоящие события"""
        
        # Проверяем кэш
        if self._cache and self._cache_time:
            if datetime.utcnow() - self._cache_time < timedelta(seconds=self._cache_ttl):
                return self._filter_upcoming(self._cache, days)
        
        # Получаем события
        events = await self._fetch_events()
        
        # Если нет событий - используем fallback
        if not events:
            events = await self._get_fallback_events()
        
        # Кэшируем
        self._cache = events
        self._cache_time = datetime.utcnow()
        
        return self._filter_upcoming(events, days)
    
    async def _fetch_events(self) -> List[EconomicEvent]:
        """Получить события через парсинг"""
        
        if not AIOHTTP_AVAILABLE:
            logger.warning("aiohttp not available for calendar")
            return []
        
        try:
            # Используем Jina Reader для парсинга
            jina_url = f"https://r.jina.ai/{self.INVESTING_CALENDAR_URL}"
            
            async with aiohttp.ClientSession() as session:
                headers = {"Accept": "application/json"}
                
                async with session.get(jina_url, headers=headers, timeout=30) as response:
                    if response.status != 200:
                        logger.warning(f"Calendar fetch failed: {response.status}")
                        return []
                    
                    data = await response.json()
            
            content = data.get("data", {}).get("content", "")
            
            if not content:
                return []
            
            # Извлекаем события через AI
            events = await self._extract_events_with_ai(content)
            
            return events
            
        except Exception as e:
            logger.error(f"Calendar fetch error: {e}")
            return []
    
    async def _extract_events_with_ai(self, content: str) -> List[EconomicEvent]:
        """Извлечь события через AI"""
        
        try:
            from app.services.ai.openrouter import OpenRouterClient
        except ImportError:
            logger.warning("OpenRouterClient not available")
            return []
        
        prompt = f"""Извлеки экономические события из календаря.

ТЕКСТ КАЛЕНДАРЯ:
{content[:8000]}

ЗАДАЧА:
Найди все экономические события на ближайшую неделю.
Особое внимание на: FOMC, CPI, NFP, GDP, Fed Rate, ECB Rate

Для каждого события дай:
- name: название события
- date: дата в формате YYYY-MM-DD
- time: время в формате HH:MM (UTC)
- country: страна (US, EU, UK, JP, etc.)
- importance: важность (low, medium, high)
- forecast: прогноз (если есть)
- previous: предыдущее значение (если есть)

ФОРМАТ ОТВЕТА (строго JSON массив):
[
    {{
        "name": "Federal Funds Rate",
        "date": "2025-01-29",
        "time": "19:00",
        "country": "US",
        "importance": "high",
        "forecast": "4.50%",
        "previous": "4.50%"
    }}
]

Только важные события (medium и high importance). Максимум 20 событий.
Только JSON массив, без дополнительного текста."""

        try:
            ai_client = OpenRouterClient()
            response = await ai_client.complete(
                prompt=prompt,
                max_tokens=2000,
                temperature=0.2
            )
            
            import json
            events_data = json.loads(response)
            
            events = []
            for item in events_data:
                try:
                    dt_str = f"{item['date']} {item.get('time', '12:00')}"
                    dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
                    
                    events.append(EconomicEvent(
                        name=item["name"],
                        datetime=dt,
                        country=item.get("country", "US"),
                        importance=item.get("importance", "medium"),
                        forecast=item.get("forecast"),
                        previous=item.get("previous")
                    ))
                except Exception as e:
                    logger.debug(f"Event parse error: {e}")
                    continue
            
            return events
            
        except Exception as e:
            logger.error(f"AI extraction error: {e}")
            return []
    
    async def _get_fallback_events(self) -> List[EconomicEvent]:
        """Fallback события если парсинг не работает"""
        
        # Статические важные события на ближайший период
        now = datetime.utcnow()
        
        events = []
        
        # FOMC обычно 8 раз в год (примерные даты)
        # Это fallback - в реальности нужно обновлять
        fomc_dates = [
            datetime(2025, 1, 29, 19, 0),
            datetime(2025, 3, 19, 18, 0),
            datetime(2025, 5, 7, 18, 0),
            datetime(2025, 6, 18, 18, 0),
        ]
        
        for dt in fomc_dates:
            if dt > now:
                events.append(EconomicEvent(
                    name="FOMC Interest Rate Decision",
                    datetime=dt,
                    country="US",
                    importance="high"
                ))
        
        return events
    
    def _filter_upcoming(self, events: List[EconomicEvent], days: int) -> List[EconomicEvent]:
        """Отфильтровать предстоящие события"""
        now = datetime.utcnow()
        end = now + timedelta(days=days)
        
        upcoming = [e for e in events if now <= e.datetime <= end]
        
        # Сортируем по времени
        upcoming.sort(key=lambda x: x.datetime)
        
        return upcoming
    
    async def get_next_critical_event(self) -> Optional[EconomicEvent]:
        """Получить следующее критическое событие"""
        events = await self.get_upcoming_events(days=14)
        
        critical_keywords = ["fomc", "fed", "cpi", "nfp", "non-farm", "gdp"]
        
        for event in events:
            name_lower = event.name.lower()
            if any(kw in name_lower for kw in critical_keywords):
                return event
        
        return None


# Глобальный instance
economic_calendar = EconomicCalendar()
