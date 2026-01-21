"""
Модуль 3: News Monitor (ПРОДВИНУТЫЙ)
AI анализ тональности, важность новостей, категоризация
"""
import aiohttp
import logging
from typing import Dict, Any, List, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from .base import BaseModule, Signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class NewsItem:
    """Одна новость"""
    title: str
    body: str
    source: str
    url: str
    published_at: datetime
    sentiment: str = "neutral"  # bullish / bearish / neutral
    importance: int = 5  # 1-10
    categories: List[str] = None


@dataclass
class NewsAnalysis:
    """Результат анализа новостей"""
    total_news: int = 0
    bullish_count: int = 0
    bearish_count: int = 0
    neutral_count: int = 0
    
    avg_importance: float = 5.0
    sentiment_score: float = 0  # -100 to +100
    
    top_bullish_news: List[str] = None
    top_bearish_news: List[str] = None
    
    has_breaking_news: bool = False
    breaking_news_sentiment: str = "neutral"


class NewsModule(BaseModule):
    """Продвинутый модуль анализа новостей"""
    
    name = "news"
    weight = 0.15
    
    BASE_URL = "https://min-api.cryptocompare.com/data/v2"
    
    # Расширенные ключевые слова с весами
    BULLISH_KEYWORDS = {
        # Очень сильные (вес 3)
        "etf approved": 3, "etf approval": 3, "spot etf": 3,
        "institutional adoption": 3, "major partnership": 3,
        "legal victory": 3, "sec approved": 3,
        
        # Сильные (вес 2)
        "partnership": 2, "adoption": 2, "integration": 2,
        "upgrade successful": 2, "all-time high": 2, "ath": 2,
        "bull run": 2, "breakout": 2, "rally": 2,
        "institutional buying": 2, "whale accumulation": 2,
        
        # Умеренные (вес 1)
        "bullish": 1, "surge": 1, "pump": 1, "growth": 1,
        "positive": 1, "gains": 1, "recovery": 1,
        "support": 1, "momentum": 1, "uptrend": 1
    }
    
    BEARISH_KEYWORDS = {
        # Очень сильные (вес 3)
        "hack": 3, "hacked": 3, "exploit": 3, "stolen": 3,
        "sec lawsuit": 3, "lawsuit": 3, "fraud": 3,
        "bankruptcy": 3, "insolvent": 3, "collapse": 3,
        "rug pull": 3, "scam": 3,
        
        # Сильные (вес 2)
        "ban": 2, "banned": 2, "regulation": 2, "crackdown": 2,
        "crash": 2, "dump": 2, "selloff": 2, "sell-off": 2,
        "delisting": 2, "investigation": 2,
        "whale selling": 2, "liquidation": 2,
        
        # Умеренные (вес 1)
        "bearish": 1, "decline": 1, "drop": 1, "fall": 1,
        "negative": 1, "losses": 1, "correction": 1,
        "resistance": 1, "downtrend": 1, "fear": 1
    }
    
    # Источники по важности
    SOURCE_TIERS = {
        "tier1": ["coindesk", "cointelegraph", "bloomberg", "reuters", "wsj"],
        "tier2": ["decrypt", "theblock", "bitcoinmagazine", "coinbase"],
        "tier3": ["newsbtc", "cryptoslate", "ambcrypto"]
    }
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self._session = None
    
    async def _get_session(self):
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Закрыть HTTP сессию"""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    async def get_data(self, symbol: str) -> Dict[str, Any]:
        """Получить и проанализировать новости"""
        session = await self._get_session()
        
        params = {
            "categories": symbol,
            "api_key": self.api_key,
            "lang": "EN",
            "sortOrder": "latest"
        }
        
        try:
            async with session.get(f"{self.BASE_URL}/news/", params=params) as resp:
                if resp.status != 200:
                    return {"analysis": NewsAnalysis()}
                
                data = await resp.json()
                raw_data = data.get("Data", [])
                # Ensure raw_data is a list before slicing
                raw_news = raw_data[:20] if isinstance(raw_data, list) else []
                
                # Анализируем каждую новость
                news_items = []
                for n in raw_news:
                    item = self._analyze_single_news(n)
                    news_items.append(item)
                
                # Агрегируем результаты
                analysis = self._aggregate_news(news_items)
                
                return {
                    "analysis": analysis,
                    "news_items": news_items
                }
                
        except Exception as e:
            logger.error(f"News fetch error: {e}")
            return {"analysis": NewsAnalysis()}
    
    def _analyze_single_news(self, news: Dict) -> NewsItem:
        """Анализ одной новости"""
        title = news.get("title", "")
        body = news.get("body", "")
        source = news.get("source_info", {}).get("name", "unknown").lower()
        
        text = (title + " " + body).lower()
        
        # Подсчёт взвешенных ключевых слов
        bullish_score = 0
        bearish_score = 0
        
        for keyword, weight in self.BULLISH_KEYWORDS.items():
            if keyword in text:
                bullish_score += weight
                if keyword in title.lower():
                    bullish_score += weight  # Двойной вес если в заголовке
        
        for keyword, weight in self.BEARISH_KEYWORDS.items():
            if keyword in text:
                bearish_score += weight
                if keyword in title.lower():
                    bearish_score += weight
        
        # Определяем sentiment
        if bullish_score > bearish_score + 2:
            sentiment = "bullish"
        elif bearish_score > bullish_score + 2:
            sentiment = "bearish"
        else:
            sentiment = "neutral"
        
        # Определяем важность
        importance = 5  # базовая
        
        # По источнику
        if any(s in source for s in self.SOURCE_TIERS["tier1"]):
            importance += 3
        elif any(s in source for s in self.SOURCE_TIERS["tier2"]):
            importance += 1
        
        # По силе sentiment
        importance += min(max(bullish_score, bearish_score), 3)
        
        importance = min(importance, 10)
        
        return NewsItem(
            title=title,
            body=body[:500],
            source=source,
            url=news.get("url", ""),
            published_at=datetime.fromtimestamp(news.get("published_on", 0)),
            sentiment=sentiment,
            importance=importance,
            categories=news.get("categories", "").split("|")
        )
    
    def _aggregate_news(self, news_items: List[NewsItem]) -> NewsAnalysis:
        """Агрегация результатов анализа"""
        if not news_items:
            return NewsAnalysis()
        
        analysis = NewsAnalysis()
        analysis.total_news = len(news_items)
        
        bullish_news = []
        bearish_news = []
        
        total_importance = 0
        weighted_sentiment = 0
        
        for item in news_items:
            total_importance += item.importance
            
            if item.sentiment == "bullish":
                analysis.bullish_count += 1
                weighted_sentiment += item.importance
                bullish_news.append((item.importance, item.title[:80]))
            elif item.sentiment == "bearish":
                analysis.bearish_count += 1
                weighted_sentiment -= item.importance
                bearish_news.append((item.importance, item.title[:80]))
            else:
                analysis.neutral_count += 1
        
        analysis.avg_importance = total_importance / len(news_items)
        
        # Нормализуем sentiment score к -100...+100
        max_possible = sum(n.importance for n in news_items)
        if max_possible > 0:
            analysis.sentiment_score = (weighted_sentiment / max_possible) * 100
        
        # Топ новости
        bullish_news.sort(reverse=True)
        bearish_news.sort(reverse=True)
        
        analysis.top_bullish_news = [n[1] for n in bullish_news[:3]]
        analysis.top_bearish_news = [n[1] for n in bearish_news[:3]]
        
        # Проверка на breaking news
        recent_important = [n for n in news_items 
                          if n.importance >= 8 
                          and (datetime.now() - n.published_at) < timedelta(hours=6)]
        
        if recent_important:
            analysis.has_breaking_news = True
            # sentiment самой важной
            most_important = max(recent_important, key=lambda x: x.importance)
            analysis.breaking_news_sentiment = most_important.sentiment
        
        return analysis
    
    async def analyze(self, symbol: str) -> Signal:
        """Полный анализ новостного фона"""
        data = await self.get_data(symbol)
        analysis: NewsAnalysis = data.get("analysis", NewsAnalysis())
        
        if analysis.total_news == 0:
            return Signal(
                source=self.name,
                symbol=symbol,
                signal_type=SignalType.NEUTRAL,
                confidence=0.3,
                reason="Нет свежих новостей",
                data={}
            )
        
        # Формируем сигнал
        signals = []
        reasons = []
        
        # --- Sentiment Score ---
        if analysis.sentiment_score > 50:
            signals.append(1.5)
            reasons.append(f"📰 Сильный позитив в новостях (+{analysis.sentiment_score:.0f})")
        elif analysis.sentiment_score > 20:
            signals.append(0.8)
            reasons.append(f"📰 Позитивный фон (+{analysis.sentiment_score:.0f})")
        elif analysis.sentiment_score < -50:
            signals.append(-1.5)
            reasons.append(f"📰 Сильный негатив в новостях ({analysis.sentiment_score:.0f})")
        elif analysis.sentiment_score < -20:
            signals.append(-0.8)
            reasons.append(f"📰 Негативный фон ({analysis.sentiment_score:.0f})")
        else:
            signals.append(0)
            reasons.append(f"📰 Нейтральный фон ({analysis.sentiment_score:+.0f})")
        
        # --- Breaking News ---
        if analysis.has_breaking_news:
            if analysis.breaking_news_sentiment == "bullish":
                signals.append(1.2)
                reasons.append("🔥 BREAKING: Важная позитивная новость!")
            elif analysis.breaking_news_sentiment == "bearish":
                signals.append(-1.2)
                reasons.append("⚠️ BREAKING: Важная негативная новость!")
        
        # --- Соотношение новостей ---
        if analysis.total_news >= 5:
            bullish_ratio = analysis.bullish_count / analysis.total_news
            bearish_ratio = analysis.bearish_count / analysis.total_news
            
            if bullish_ratio > 0.6:
                signals.append(0.5)
                reasons.append(f"Позитивных: {analysis.bullish_count}/{analysis.total_news}")
            elif bearish_ratio > 0.6:
                signals.append(-0.5)
                reasons.append(f"Негативных: {analysis.bearish_count}/{analysis.total_news}")
        
        # Итоговый сигнал
        avg_signal = sum(signals) / len(signals) if signals else 0
        
        if avg_signal > 0.5:
            signal_type = SignalType.BULLISH
        elif avg_signal < -0.5:
            signal_type = SignalType.BEARISH
        else:
            signal_type = SignalType.NEUTRAL
        
        confidence = min(abs(avg_signal) / 2 + 0.3, 0.85)
        
        output_data = {
            "total_news": analysis.total_news,
            "bullish_count": analysis.bullish_count,
            "bearish_count": analysis.bearish_count,
            "sentiment_score": round(analysis.sentiment_score, 1),
            "avg_importance": round(analysis.avg_importance, 1),
            "has_breaking": analysis.has_breaking_news,
            "top_bullish": analysis.top_bullish_news[:2] if analysis.top_bullish_news else [],
            "top_bearish": analysis.top_bearish_news[:2] if analysis.top_bearish_news else []
        }
        
        return Signal(
            source=self.name,
            symbol=symbol,
            signal_type=signal_type,
            confidence=confidence,
            reason=" | ".join([r for r in reasons if r]),
            data=output_data
        )
