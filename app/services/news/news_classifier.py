"""
AI News Classifier
Классификация новостей по важности и влиянию на рынок
"""

import asyncio
import logging
import json
import re
from typing import Dict, List, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class NewsImpact(Enum):
    CRITICAL = "critical"    # Стоп торговле
    HIGH = "high"            # Пересмотр позиций
    MEDIUM = "medium"        # Учесть в анализе
    LOW = "low"              # Информационно


class NewsSentiment(Enum):
    VERY_BULLISH = "very_bullish"
    BULLISH = "bullish"
    NEUTRAL = "neutral"
    BEARISH = "bearish"
    VERY_BEARISH = "very_bearish"


class NewsCategory(Enum):
    REGULATION = "regulation"
    HACK_EXPLOIT = "hack_exploit"
    ETF = "etf"
    INSTITUTIONAL = "institutional"
    MACRO = "macro"
    PARTNERSHIP = "partnership"
    TECHNICAL = "technical"
    EXCHANGE = "exchange"
    WHALE = "whale"
    GENERAL = "general"


@dataclass
class ClassifiedNews:
    """Классифицированная новость"""
    original_text: str
    source: str
    timestamp: str
    
    # Классификация
    impact: NewsImpact
    sentiment: NewsSentiment
    category: NewsCategory
    
    # Scores
    impact_score: float  # 0-100
    sentiment_score: float  # -1.0 to 1.0
    confidence: float  # 0-1
    
    # Извлечённые данные
    mentioned_coins: List[str]
    key_entities: List[str]
    summary: str
    
    # Рекомендация
    trading_action: str  # "stop", "reduce_risk", "factor_in", "ignore"


class NewsClassifier:
    """
    AI классификатор новостей с использованием OpenRouter
    """
    
    CLASSIFICATION_PROMPT = """Ты - эксперт по анализу крипто-новостей. Проанализируй новость и классифицируй её.

НОВОСТЬ:
Источник: {source}
Время: {timestamp}
Текст: {text}

ЗАДАЧА:
1. Определи IMPACT (влияние на рынок):
   - critical: взлом, бан, арест, SEC иск, ETF отклонён - СТОП ТОРГОВЛЕ
   - high: ETF одобрен, крупные институции, важное регулирование
   - medium: партнёрства, листинги, апгрейды
   - low: мнения, прогнозы, общие новости

2. Определи SENTIMENT (настроение):
   - very_bullish: ETF одобрен, массовое принятие, рекорды
   - bullish: позитивные новости, рост adoption
   - neutral: информационные, неопределённые
   - bearish: негативные, проблемы, задержки
   - very_bearish: взломы, скамы, баны, аресты

3. Определи CATEGORY:
   - regulation, hack_exploit, etf, institutional, macro, partnership, technical, exchange, whale, general

4. Извлеки:
   - Упомянутые монеты (BTC, ETH, etc.)
   - Ключевые сущности (компании, люди)
   - Краткое summary (1 предложение)

5. Дай TRADING_ACTION:
   - stop: критическое событие, остановить торговлю
   - reduce_risk: снизить размер позиций
   - factor_in: учесть в анализе
   - ignore: не влияет на торговлю

ФОРМАТ ОТВЕТА (строго JSON):
{{
    "impact": "critical|high|medium|low",
    "sentiment": "very_bullish|bullish|neutral|bearish|very_bearish",
    "category": "regulation|hack_exploit|etf|institutional|macro|partnership|technical|exchange|whale|general",
    "impact_score": 0-100,
    "sentiment_score": -1.0 to 1.0,
    "confidence": 0.0-1.0,
    "mentioned_coins": ["BTC", "ETH"],
    "key_entities": ["SEC", "BlackRock"],
    "summary": "Краткое описание новости",
    "trading_action": "stop|reduce_risk|factor_in|ignore"
}}"""

    # Быстрая классификация по ключевым словам (до AI)
    QUICK_CLASSIFY = {
        "critical": {
            "keywords": [
                "hack", "hacked", "exploit", "stolen", "drained",
                "rug", "rugpull", "scam", "fraud",
                "arrest", "arrested", "indicted", "charged",
                "sec sues", "sec lawsuit", "sec charges",
                "banned", "ban crypto", "shutdown",
                "insolvent", "bankrupt", "bankruptcy"
            ],
            "impact_score": 90,
            "sentiment_score": -0.9,
            "trading_action": "stop"
        },
        "etf_positive": {
            "keywords": [
                "etf approved", "etf approval", "etf launches",
                "spot etf", "bitcoin etf approved"
            ],
            "impact_score": 85,
            "sentiment_score": 0.9,
            "trading_action": "factor_in"
        },
        "etf_negative": {
            "keywords": [
                "etf rejected", "etf denied", "etf delayed"
            ],
            "impact_score": 80,
            "sentiment_score": -0.7,
            "trading_action": "reduce_risk"
        },
        "institutional": {
            "keywords": [
                "blackrock", "fidelity", "grayscale",
                "microstrategy", "tesla buys", "billion dollar",
                "institutional adoption", "institutional inflow"
            ],
            "impact_score": 70,
            "sentiment_score": 0.7,
            "trading_action": "factor_in"
        }
    }

    def __init__(self):
        self.ai_client = None
    
    async def _get_ai_client(self):
        """Получить AI клиент"""
        if not self.ai_client:
            try:
                from app.services.ai.openrouter import OpenRouterClient
                self.ai_client = OpenRouterClient()
            except ImportError:
                logger.warning("OpenRouterClient not available")
                return None
        return self.ai_client
    
    def quick_classify(self, text: str) -> Optional[Dict]:
        """Быстрая классификация по ключевым словам"""
        text_lower = text.lower()
        
        for category, config in self.QUICK_CLASSIFY.items():
            for keyword in config["keywords"]:
                if keyword in text_lower:
                    return {
                        "quick_category": category,
                        "impact_score": config["impact_score"],
                        "sentiment_score": config["sentiment_score"],
                        "trading_action": config["trading_action"],
                        "matched_keyword": keyword
                    }
        
        return None
    
    async def classify(
        self, 
        text: str, 
        source: str = "unknown",
        timestamp: str = None,
        use_ai: bool = True
    ) -> ClassifiedNews:
        """Полная классификация новости"""
        
        # Сначала быстрая классификация
        quick_result = self.quick_classify(text)
        
        if quick_result and quick_result["impact_score"] >= 80:
            # Критическая новость - не ждём AI
            return ClassifiedNews(
                original_text=text,
                source=source,
                timestamp=timestamp or "",
                impact=NewsImpact.CRITICAL if quick_result["impact_score"] >= 90 else NewsImpact.HIGH,
                sentiment=self._score_to_sentiment(quick_result["sentiment_score"]),
                category=self._guess_category(quick_result["quick_category"]),
                impact_score=quick_result["impact_score"],
                sentiment_score=quick_result["sentiment_score"],
                confidence=0.9,  # Высокая уверенность для ключевых слов
                mentioned_coins=self._extract_coins(text),
                key_entities=[],
                summary=text[:200],
                trading_action=quick_result["trading_action"]
            )
        
        # AI классификация
        if use_ai:
            try:
                ai_result = await self._ai_classify(text, source, timestamp)
                if ai_result:
                    return ai_result
            except Exception as e:
                logger.error(f"AI classification failed: {e}")
        
        # Fallback на эвристики
        return self._heuristic_classify(text, source, timestamp)
    
    async def _ai_classify(
        self, 
        text: str, 
        source: str, 
        timestamp: str
    ) -> Optional[ClassifiedNews]:
        """AI классификация через OpenRouter"""
        
        ai_client = await self._get_ai_client()
        if not ai_client:
            return None
        
        prompt = self.CLASSIFICATION_PROMPT.format(
            source=source,
            timestamp=timestamp or "unknown",
            text=text[:2000]  # Ограничиваем длину
        )
        
        try:
            response = await ai_client.complete(
                prompt=prompt,
                max_tokens=500,
                temperature=0.3  # Низкая температура для консистентности
            )
            
            # Парсим JSON
            result = json.loads(response)
            
            return ClassifiedNews(
                original_text=text,
                source=source,
                timestamp=timestamp or "",
                impact=NewsImpact(result["impact"]),
                sentiment=NewsSentiment(result["sentiment"]),
                category=NewsCategory(result["category"]),
                impact_score=result["impact_score"],
                sentiment_score=result["sentiment_score"],
                confidence=result["confidence"],
                mentioned_coins=result.get("mentioned_coins", []),
                key_entities=result.get("key_entities", []),
                summary=result.get("summary", ""),
                trading_action=result["trading_action"]
            )
            
        except Exception as e:
            logger.error(f"AI classify error: {e}")
            return None
    
    def _heuristic_classify(
        self, 
        text: str, 
        source: str, 
        timestamp: str
    ) -> ClassifiedNews:
        """Эвристическая классификация"""
        
        text_lower = text.lower()
        
        # Определяем sentiment по ключевым словам
        bullish_words = ["bullish", "surge", "rally", "buy", "growth", "adoption", "approved", "launch"]
        bearish_words = ["bearish", "crash", "dump", "sell", "decline", "fear", "rejected", "concern"]
        
        bullish_count = sum(1 for w in bullish_words if w in text_lower)
        bearish_count = sum(1 for w in bearish_words if w in text_lower)
        
        if bullish_count > bearish_count + 1:
            sentiment = NewsSentiment.BULLISH
            sentiment_score = 0.5
        elif bearish_count > bullish_count + 1:
            sentiment = NewsSentiment.BEARISH
            sentiment_score = -0.5
        else:
            sentiment = NewsSentiment.NEUTRAL
            sentiment_score = 0.0
        
        return ClassifiedNews(
            original_text=text,
            source=source,
            timestamp=timestamp or "",
            impact=NewsImpact.MEDIUM,
            sentiment=sentiment,
            category=NewsCategory.GENERAL,
            impact_score=50,
            sentiment_score=sentiment_score,
            confidence=0.5,
            mentioned_coins=self._extract_coins(text),
            key_entities=[],
            summary=text[:200],
            trading_action="factor_in"
        )
    
    def _extract_coins(self, text: str) -> List[str]:
        """Извлечь монеты из текста"""
        coins = []
        patterns = [
            r'\b(BTC|Bitcoin)\b', r'\b(ETH|Ethereum)\b', r'\b(SOL|Solana)\b',
            r'\b(BNB)\b', r'\b(XRP|Ripple)\b', r'\b(DOGE|Dogecoin)\b',
            r'\b(ADA|Cardano)\b', r'\b(AVAX)\b', r'\b(LINK)\b'
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            coins.extend([m if isinstance(m, str) else m[0] for m in matches])
        return list(set([c.upper() for c in coins]))
    
    def _score_to_sentiment(self, score: float) -> NewsSentiment:
        """Конвертировать score в sentiment"""
        if score >= 0.7:
            return NewsSentiment.VERY_BULLISH
        elif score >= 0.3:
            return NewsSentiment.BULLISH
        elif score <= -0.7:
            return NewsSentiment.VERY_BEARISH
        elif score <= -0.3:
            return NewsSentiment.BEARISH
        return NewsSentiment.NEUTRAL
    
    def _guess_category(self, quick_category: str) -> NewsCategory:
        """Определить категорию"""
        mapping = {
            "critical": NewsCategory.HACK_EXPLOIT,
            "etf_positive": NewsCategory.ETF,
            "etf_negative": NewsCategory.ETF,
            "institutional": NewsCategory.INSTITUTIONAL
        }
        return mapping.get(quick_category, NewsCategory.GENERAL)


# Глобальный instance
news_classifier = NewsClassifier()
