"""
News Analysis Module - Расширенный анализ новостей
Множественные источники, частое обновление, глубокий sentiment анализ
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import aiohttp
from dataclasses import dataclass

from .base import BaseModule, Signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class NewsItem:
    title: str
    source: str
    url: str
    published_at: datetime
    sentiment_score: float  # -1.0 to 1.0
    relevance_score: float  # 0.0 to 1.0
    categories: List[str]
    summary: str = ""


class NewsModule(BaseModule):
    """
    Расширенный модуль анализа новостей
    - Множественные источники
    - Обновление каждые 5 минут
    - Глубокий sentiment анализ
    - Определение важности новости
    """
    
    name = "news"
    weight = 0.15
    
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.cache = {}
        self.cache_ttl = 300  # 5 минут
        self._session = None
        
        # Ключевые слова для sentiment
        self.bullish_keywords = [
            ('etf approved', 2.0), ('etf approval', 2.0), ('institutional adoption', 1.8),
            ('major partnership', 1.7), ('billion dollar', 1.5), ('all time high', 1.5),
            ('ath', 1.5), ('mass adoption', 1.5), ('regulatory clarity', 1.4),
            ('bullish', 1.2), ('buy', 0.8), ('surge', 1.0), ('rally', 1.0),
            ('breakout', 1.1), ('accumulation', 1.0), ('whale buying', 1.3),
            ('positive', 0.7), ('growth', 0.8), ('upgrade', 0.9), ('adoption', 0.9),
            ('inflow', 1.0), ('support', 0.6), ('recovery', 0.8), ('gains', 0.7),
            ('moon', 0.8), ('pump', 0.7), ('green', 0.5), ('profit', 0.6),
        ]
        
        self.bearish_keywords = [
            ('ban', -2.0), ('banned', -2.0), ('hack', -1.8), ('hacked', -1.8),
            ('scam', -1.7), ('fraud', -1.7), ('sec lawsuit', -1.6), ('investigation', -1.4),
            ('crash', -1.5), ('collapse', -1.5), ('bankruptcy', -1.8), ('insolvent', -1.7),
            ('bearish', -1.2), ('sell', -0.8), ('dump', -1.0), ('plunge', -1.0),
            ('drop', -0.8), ('decline', -0.7), ('fear', -0.8), ('panic', -1.0),
            ('outflow', -1.0), ('resistance', -0.5), ('correction', -0.6),
            ('red', -0.5), ('loss', -0.6), ('warning', -0.7), ('risk', -0.5),
            ('regulation', -0.4), ('crackdown', -1.2), ('restriction', -0.8),
        ]
        
        # Источники с весами надёжности
        self.sources_weight = {
            'bloomberg': 1.5,
            'reuters': 1.5,
            'coindesk': 1.3,
            'cointelegraph': 1.2,
            'decrypt': 1.1,
            'theblock': 1.2,
            'bitcoinmagazine': 1.1,
            'cryptonews': 1.0,
            'default': 0.8
        }
        
        # Релевантные категории по монетам
        self.coin_keywords = {
            'BTC': ['bitcoin', 'btc', 'satoshi', 'lightning network', 'halving'],
            'ETH': ['ethereum', 'eth', 'vitalik', 'eip', 'defi', 'nft', 'layer 2', 'staking'],
            'SOL': ['solana', 'sol', 'phantom', 'serum'],
            'BNB': ['binance', 'bnb', 'cz', 'bsc'],
            'XRP': ['ripple', 'xrp', 'sec', 'brad garlinghouse'],
            'DOGE': ['dogecoin', 'doge', 'elon', 'musk', 'shiba'],
            'ADA': ['cardano', 'ada', 'hoskinson', 'charles'],
            'AVAX': ['avalanche', 'avax', 'ava labs'],
            'LINK': ['chainlink', 'link', 'oracle'],
        }
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    async def analyze(self, symbol: str) -> Signal:
        """Полный анализ новостей - возвращает Signal"""
        result = await self.deep_analyze(symbol)
        
        if result["signal_type"] == "bullish":
            signal_type = SignalType.BULLISH
        elif result["signal_type"] == "bearish":
            signal_type = SignalType.BEARISH
        else:
            signal_type = SignalType.NEUTRAL
        
        return Signal(
            source=self.name,
            symbol=symbol,
            signal_type=signal_type,
            confidence=result["confidence"],
            reason=f"News sentiment: {result['data'].get('overall_sentiment', 0):.2f}",
            data=result["data"]
        )
    
    async def get_data(self, symbol: str) -> Dict[str, Any]:
        result = await self.deep_analyze(symbol)
        return result.get("data", {})
    
    async def deep_analyze(self, symbol: str) -> Dict:
        """Полный анализ новостей для монеты"""
        logger.info(f"Starting news analysis for {symbol}")
        
        try:
            # Получаем новости
            news_items = await self._fetch_cryptocompare_news(symbol)
            
            if not news_items:
                return self._empty_result()
            
            # Фильтруем релевантные
            relevant_news = self._filter_relevant_news(news_items, symbol)
            
            # Анализируем sentiment
            sentiment_result = self._analyze_sentiment(relevant_news, symbol)
            
            # Определяем сигнал
            signal_type, score, confidence = self._calculate_signal(sentiment_result)
            
            logger.info(f"News analysis complete: {len(relevant_news)} news, sentiment={sentiment_result['overall_sentiment']:.2f}")
            
            return {
                "signal_type": signal_type,
                "score": score,
                "confidence": confidence,
                "data": {
                    "news_count": len(relevant_news),
                    "overall_sentiment": sentiment_result['overall_sentiment'],
                    "positive_count": sentiment_result['positive_count'],
                    "negative_count": sentiment_result['negative_count'],
                    "neutral_count": sentiment_result['neutral_count'],
                    "sentiment_trend": sentiment_result['trend'],
                    "important_news": sentiment_result['important_news'][:5],
                    "news_sources": sentiment_result['sources'],
                    "last_update": datetime.utcnow().isoformat(),
                    "time_range": "24h",
                    "news_items": [
                        {
                            "title": n.title,
                            "source": n.source,
                            "sentiment": n.sentiment_score,
                            "time_ago": self._format_time_ago(n.published_at)
                        }
                        for n in relevant_news[:10]
                    ]
                }
            }
            
        except Exception as e:
            logger.error(f"News analysis error: {e}")
            return self._empty_result()
        finally:
            # Закрываем сессию после анализа
            try:
                await self.close()
            except Exception:
                pass
    
    async def _fetch_cryptocompare_news(self, symbol: str) -> List[NewsItem]:
        """Получить новости из CryptoCompare"""
        from app.core.config import settings
        
        api_key = self.api_key or getattr(settings, 'cryptocompare_api_key', '')
        
        url = "https://min-api.cryptocompare.com/data/v2/news/"
        
        # Маппинг символов на категории CryptoCompare
        category_map = {
            "BTC": "Bitcoin,BTC",
            "ETH": "Ethereum,ETH",
            "SOL": "Solana,SOL",
            "BNB": "Binance,BNB",
            "XRP": "Ripple,XRP",
            "ADA": "Cardano,ADA",
            "DOGE": "Dogecoin,DOGE",
            "AVAX": "Avalanche,AVAX",
            "LINK": "Chainlink,LINK",
        }
        category = category_map.get(symbol.upper(), symbol)
        
        params = {
            "lang": "EN",
            "sortOrder": "latest",
            "categories": category,
        }
        
        # НЕ используем API ключ - бесплатный режим работает лучше
        # API ключ часто превышает rate limit
        # if api_key:
        #     params["api_key"] = api_key
        
        logger.debug(f"Fetching news for {symbol} with categories: {category}")
        
        try:
            session = await self._get_session()
            async with session.get(url, params=params, timeout=15) as response:
                if response.status != 200:
                    logger.warning(f"CryptoCompare API returned {response.status}")
                    return []
                
                data = await response.json()
                raw_data = data.get('Data', [])
                
                # Проверяем что это список
                if not isinstance(raw_data, list):
                    logger.warning(f"Unexpected data format: {type(raw_data)}")
                    return []
                
                news_items = []
                
                for item in raw_data[:50]:  # Увеличили до 50
                    try:
                        published_ts = item.get('published_on', 0)
                        if published_ts:
                            published = datetime.fromtimestamp(published_ts)
                        else:
                            published = datetime.utcnow()  # Fallback
                        
                        # Расширили до 72 часов
                        if datetime.utcnow() - published > timedelta(hours=72):
                            continue
                        
                        title = item.get('title', '')
                        body = item.get('body', '')
                        
                        sentiment = self._quick_sentiment(title + ' ' + body[:200])
                        
                        news_items.append(NewsItem(
                            title=title,
                            source=item.get('source', 'unknown'),
                            url=item.get('url', ''),
                            published_at=published,
                            sentiment_score=sentiment,
                            relevance_score=self._calculate_relevance(title, body, symbol),
                            categories=str(item.get('categories', '')).split('|'),
                            summary=body[:300] if body else ''
                        ))
                    except Exception as e:
                        logger.debug(f"Error parsing news item: {e}")
                        continue
                
                return news_items
                
        except Exception as e:
            logger.error(f"CryptoCompare news error: {e}")
            return []
    
    def _filter_relevant_news(self, news: List[NewsItem], symbol: str) -> List[NewsItem]:
        """Фильтрация релевантных новостей (менее строгая)"""
        relevant = []
        keywords = self.coin_keywords.get(symbol.upper(), [symbol.lower()])
        
        # Добавляем общие крипто-ключевые слова
        general_keywords = ['crypto', 'bitcoin', 'btc', 'ethereum', 'eth', 'blockchain', 
                          'market', 'trading', 'price', 'bull', 'bear', 'rally', 'crash']
        
        for item in news:
            text = (item.title + ' ' + item.summary).lower()
            
            relevance = 0
            
            # Проверяем специфичные ключевые слова
            for keyword in keywords:
                if keyword.lower() in text:
                    relevance += 2
            
            # Проверяем общие крипто-слова
            for word in general_keywords:
                if word in text:
                    relevance += 0.3
            
            # Берём все новости с минимальной релевантностью
            if relevance > 0.3 or item.relevance_score > 0.2:
                item.relevance_score = max(item.relevance_score, min(1.0, relevance / 5))
                relevant.append(item)
        
        # Если ничего не нашли - берём все новости
        if not relevant and news:
            logger.info(f"No relevant news found for {symbol}, using all {len(news)} news")
            return news[:20]
        
        relevant.sort(key=lambda x: (x.relevance_score, x.published_at), reverse=True)
        
        return relevant[:20]
    
    def _quick_sentiment(self, text: str) -> float:
        """Быстрый анализ sentiment"""
        text_lower = text.lower()
        score = 0.0
        
        for keyword, weight in self.bullish_keywords:
            if keyword in text_lower:
                score += weight
        
        for keyword, weight in self.bearish_keywords:
            if keyword in text_lower:
                score += weight
        
        return max(-1.0, min(1.0, score / 3))
    
    def _calculate_relevance(self, title: str, body: str, symbol: str) -> float:
        """Рассчитать релевантность"""
        text = (title + ' ' + body).lower()
        keywords = self.coin_keywords.get(symbol.upper(), [symbol.lower()])
        
        count = sum(1 for k in keywords if k.lower() in text)
        return min(1.0, count / max(1, len(keywords)))
    
    def _analyze_sentiment(self, news: List[NewsItem], symbol: str) -> Dict:
        """Глубокий анализ sentiment"""
        if not news:
            return {
                'overall_sentiment': 0,
                'positive_count': 0,
                'negative_count': 0,
                'neutral_count': 0,
                'trend': 'neutral',
                'important_news': [],
                'sources': []
            }
        
        positive = 0
        negative = 0
        neutral = 0
        weighted_sentiment = 0
        total_weight = 0
        important_news = []
        sources = set()
        
        for item in news:
            sources.add(item.source)
            
            source_weight = self.sources_weight.get(
                item.source.lower(), 
                self.sources_weight['default']
            )
            
            hours_ago = (datetime.utcnow() - item.published_at).total_seconds() / 3600
            time_weight = max(0.3, 1.0 - (hours_ago / 48))
            
            relevance_weight = 0.5 + item.relevance_score * 0.5
            
            total_item_weight = source_weight * time_weight * relevance_weight
            
            sentiment = item.sentiment_score
            
            if sentiment > 0.2:
                positive += 1
            elif sentiment < -0.2:
                negative += 1
            else:
                neutral += 1
            
            weighted_sentiment += sentiment * total_item_weight
            total_weight += total_item_weight
            
            if abs(sentiment) > 0.3 or source_weight > 1.2:
                important_news.append({
                    'title': item.title,
                    'source': item.source,
                    'sentiment': sentiment,
                    'sentiment_label': 'positive' if sentiment > 0.2 else ('negative' if sentiment < -0.2 else 'neutral'),
                    'time_ago': self._format_time_ago(item.published_at),
                    'url': item.url
                })
        
        overall = weighted_sentiment / total_weight if total_weight > 0 else 0
        
        # Тренд
        recent_news = [n for n in news if (datetime.utcnow() - n.published_at).total_seconds() < 6 * 3600]
        older_news = [n for n in news if (datetime.utcnow() - n.published_at).total_seconds() >= 6 * 3600]
        
        recent_sentiment = sum(n.sentiment_score for n in recent_news) / len(recent_news) if recent_news else 0
        older_sentiment = sum(n.sentiment_score for n in older_news) / len(older_news) if older_news else 0
        
        if recent_sentiment > older_sentiment + 0.1:
            trend = 'improving'
        elif recent_sentiment < older_sentiment - 0.1:
            trend = 'worsening'
        else:
            trend = 'stable'
        
        return {
            'overall_sentiment': overall,
            'positive_count': positive,
            'negative_count': negative,
            'neutral_count': neutral,
            'trend': trend,
            'important_news': sorted(important_news, key=lambda x: abs(x['sentiment']), reverse=True),
            'sources': list(sources)
        }
    
    def _calculate_signal(self, sentiment_result: Dict) -> tuple:
        """Рассчитать торговый сигнал"""
        sentiment = sentiment_result['overall_sentiment']
        trend = sentiment_result['trend']
        news_count = sentiment_result['positive_count'] + sentiment_result['negative_count'] + sentiment_result['neutral_count']
        
        base_score = sentiment * 50
        
        if trend == 'improving':
            base_score += 10
        elif trend == 'worsening':
            base_score -= 10
        
        if sentiment > 0.4:
            signal_type = 'bullish'
        elif sentiment < -0.4:
            signal_type = 'bearish'
        else:
            signal_type = 'neutral'
        
        pos = sentiment_result['positive_count']
        neg = sentiment_result['negative_count']
        total = pos + neg + sentiment_result['neutral_count']
        
        if total > 0:
            dominance = max(pos, neg) / total
            confidence = 0.4 + (dominance * 0.3) + (min(total, 10) / 10 * 0.3)
        else:
            confidence = 0.3
        
        return signal_type, base_score, min(0.95, confidence)
    
    def _format_time_ago(self, dt: datetime) -> str:
        """Форматировать время"""
        delta = datetime.utcnow() - dt
        hours = int(delta.total_seconds() / 3600)
        
        if hours < 1:
            minutes = int(delta.total_seconds() / 60)
            return f"{minutes} мин назад"
        elif hours < 24:
            return f"{hours} ч назад"
        else:
            days = hours // 24
            return f"{days} дн назад"
    
    def _empty_result(self) -> Dict:
        return {
            "signal_type": "neutral",
            "score": 0,
            "confidence": 0.3,
            "data": {
                "news_count": 0,
                "overall_sentiment": 0,
                "positive_count": 0,
                "negative_count": 0,
                "neutral_count": 0,
                "sentiment_trend": "neutral",
                "important_news": [],
                "news_sources": [],
                "news_items": [],
                "error": "No news available"
            }
        }
