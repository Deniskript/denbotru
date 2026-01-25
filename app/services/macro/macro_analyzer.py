"""
Macro Economic Analyzer
Анализ макро-экономических факторов и их влияния на крипто
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class MacroSentiment(Enum):
    RISK_ON = "risk_on"          # Благоприятно для крипты
    NEUTRAL = "neutral"          # Нейтрально
    RISK_OFF = "risk_off"        # Негативно для крипты
    EXTREME_FEAR = "extreme_fear" # Кризис


class EventImportance(Enum):
    CRITICAL = "critical"  # FOMC, CPI - не торговать
    HIGH = "high"          # NFP, GDP - осторожность
    MEDIUM = "medium"      # PMI, Retail - учесть
    LOW = "low"            # Мелкие данные


@dataclass
class MacroEvent:
    """Макро-экономическое событие"""
    name: str
    datetime: datetime
    importance: EventImportance
    country: str
    actual: Optional[float] = None
    forecast: Optional[float] = None
    previous: Optional[float] = None
    impact_on_crypto: str = ""  # bullish, bearish, neutral


@dataclass
class MarketCorrelation:
    """Корреляция с традиционными рынками"""
    symbol: str
    name: str
    price: float
    change_24h: float
    change_7d: float
    trend: str  # up, down, sideways
    correlation_with_btc: float
    signal: str  # bullish, bearish, neutral


@dataclass
class MacroAnalysisResult:
    """Результат макро-анализа"""
    sentiment: MacroSentiment
    score_modifier: int  # -30 to +30
    confidence: float
    
    # Данные
    upcoming_events: List[MacroEvent] = field(default_factory=list)
    critical_event_hours: Optional[int] = None
    
    correlations: Dict[str, MarketCorrelation] = field(default_factory=dict)
    
    dxy_trend: str = "unknown"
    spx_trend: str = "unknown"
    vix_level: float = 20.0
    fear_greed_traditional: int = 50
    
    # Рекомендации
    should_reduce_risk: bool = False
    should_stop_trading: bool = False
    avoid_new_positions: bool = False
    
    reasoning: str = ""


class MacroAnalyzer:
    """
    Анализатор макро-экономических факторов
    """
    
    # Критические события (не торговать за 4 часа до и 2 часа после)
    CRITICAL_EVENTS = [
        "FOMC", "Federal Funds Rate", "Fed Interest Rate",
        "CPI", "Consumer Price Index", "Inflation Rate",
        "Non-Farm Payrolls", "NFP", "Nonfarm Payrolls",
        "GDP", "Gross Domestic Product",
        "Jackson Hole", "Fed Chair Powell"
    ]
    
    # Важные события (осторожность)
    HIGH_EVENTS = [
        "PPI", "Producer Price Index",
        "Retail Sales", "Unemployment Rate",
        "Initial Jobless Claims", "PMI",
        "ISM Manufacturing", "ISM Services"
    ]
    
    # Пороги для VIX
    VIX_THRESHOLDS = {
        "low": 15,       # Низкая волатильность - risk on
        "normal": 20,    # Норма
        "elevated": 25,  # Повышенная осторожность
        "high": 30,      # Risk off
        "extreme": 40    # Паника
    }
    
    def __init__(self):
        self._cache = {}
        self._cache_ttl = 300  # 5 минут
    
    async def analyze(self) -> MacroAnalysisResult:
        """
        Полный макро-анализ
        """
        logger.info("Starting macro analysis...")
        
        try:
            # Параллельно получаем все данные
            tasks = [
                self._get_upcoming_events(),
                self._get_market_correlations(),
                self._get_vix_level(),
                self._get_traditional_fear_greed(),
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            events = results[0] if not isinstance(results[0], Exception) else []
            correlations = results[1] if not isinstance(results[1], Exception) else {}
            vix = results[2] if not isinstance(results[2], Exception) else 20.0
            fear_greed = results[3] if not isinstance(results[3], Exception) else 50
            
            # Анализируем события
            critical_event = self._find_critical_event(events)
            hours_to_critical = None
            if critical_event:
                delta = critical_event.datetime - datetime.utcnow()
                hours_to_critical = max(0, int(delta.total_seconds() / 3600))
            
            # Анализируем корреляции
            dxy_data = correlations.get("DXY")
            spx_data = correlations.get("SPX")
            
            dxy_trend = dxy_data.trend if isinstance(dxy_data, MarketCorrelation) else "unknown"
            spx_trend = spx_data.trend if isinstance(spx_data, MarketCorrelation) else "unknown"
            
            # Определяем общий sentiment
            sentiment, score_modifier = self._calculate_sentiment(
                vix=vix,
                dxy_trend=dxy_trend,
                spx_trend=spx_trend,
                fear_greed=fear_greed,
                critical_event_hours=hours_to_critical
            )
            
            # Рекомендации
            should_stop = hours_to_critical is not None and hours_to_critical <= 4
            should_reduce = sentiment in [MacroSentiment.RISK_OFF, MacroSentiment.EXTREME_FEAR]
            avoid_new = hours_to_critical is not None and hours_to_critical <= 12
            
            # Reasoning
            reasoning = self._generate_reasoning(
                sentiment, vix, dxy_trend, spx_trend, 
                fear_greed, critical_event, hours_to_critical
            )
            
            result = MacroAnalysisResult(
                sentiment=sentiment,
                score_modifier=score_modifier,
                confidence=0.7,
                upcoming_events=events[:10],
                critical_event_hours=hours_to_critical,
                correlations=correlations,
                dxy_trend=dxy_trend,
                spx_trend=spx_trend,
                vix_level=vix,
                fear_greed_traditional=fear_greed,
                should_reduce_risk=should_reduce,
                should_stop_trading=should_stop,
                avoid_new_positions=avoid_new,
                reasoning=reasoning
            )
            
            logger.info(f"Macro analysis complete: {sentiment.value}, modifier={score_modifier}")
            
            return result
            
        except Exception as e:
            logger.error(f"Macro analysis error: {e}")
            return self._default_result()
    
    async def _get_upcoming_events(self) -> List[MacroEvent]:
        """Получить предстоящие экономические события"""
        try:
            from app.services.macro.calendar import economic_calendar
            events = await economic_calendar.get_upcoming_events(days=7)
            
            # Классифицируем важность
            result = []
            for event in events:
                importance = self._classify_event_importance(event.name)
                result.append(MacroEvent(
                    name=event.name,
                    datetime=event.datetime,
                    importance=importance,
                    country=event.country
                ))
            
            return result
        except Exception as e:
            logger.error(f"Get upcoming events error: {e}")
            return []
    
    async def _get_market_correlations(self) -> Dict[str, MarketCorrelation]:
        """Получить данные корреляций"""
        try:
            from app.services.macro.market_correlations import market_data
            
            symbols = {
                "DXY": "US Dollar Index",
                "SPX": "S&P 500",
                "VIX": "Volatility Index",
                "GOLD": "Gold",
                "US10Y": "10Y Treasury Yield"
            }
            
            correlations = {}
            
            for symbol, name in symbols.items():
                try:
                    data = await market_data.get_asset_data(symbol)
                    if data:
                        correlations[symbol] = MarketCorrelation(
                            symbol=symbol,
                            name=name,
                            price=data.get("price", 0),
                            change_24h=data.get("change_24h", 0),
                            change_7d=data.get("change_7d", 0),
                            trend=data.get("trend", "sideways"),
                            correlation_with_btc=data.get("btc_correlation", 0),
                            signal=data.get("signal", "neutral")
                        )
                except Exception as e:
                    logger.debug(f"Correlation {symbol} error: {e}")
            
            return correlations
        except Exception as e:
            logger.error(f"Get market correlations error: {e}")
            return {}
    
    async def _get_vix_level(self) -> float:
        """Получить уровень VIX"""
        try:
            from app.services.macro.market_correlations import market_data
            data = await market_data.get_asset_data("VIX")
            return data.get("price", 20.0) if data else 20.0
        except:
            return 20.0
    
    async def _get_traditional_fear_greed(self) -> int:
        """Fear & Greed для традиционных рынков (CNN)"""
        try:
            import aiohttp
            
            url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        return int(data.get("fear_and_greed", {}).get("score", 50))
            
            return 50
            
        except Exception as e:
            logger.debug(f"CNN Fear & Greed error: {e}")
            return 50
    
    def _classify_event_importance(self, event_name: str) -> EventImportance:
        """Классифицировать важность события"""
        name_lower = event_name.lower()
        
        for critical in self.CRITICAL_EVENTS:
            if critical.lower() in name_lower:
                return EventImportance.CRITICAL
        
        for high in self.HIGH_EVENTS:
            if high.lower() in name_lower:
                return EventImportance.HIGH
        
        return EventImportance.MEDIUM
    
    def _find_critical_event(self, events: List[MacroEvent]) -> Optional[MacroEvent]:
        """Найти ближайшее критическое событие"""
        now = datetime.utcnow()
        
        for event in events:
            if event.importance == EventImportance.CRITICAL:
                if event.datetime > now:
                    return event
        
        return None
    
    def _calculate_sentiment(
        self,
        vix: float,
        dxy_trend: str,
        spx_trend: str,
        fear_greed: int,
        critical_event_hours: Optional[int]
    ) -> tuple:
        """Рассчитать макро-sentiment и модификатор"""
        
        score = 0
        
        # VIX анализ
        if vix < self.VIX_THRESHOLDS["low"]:
            score += 15  # Low volatility = risk on
        elif vix < self.VIX_THRESHOLDS["normal"]:
            score += 5
        elif vix < self.VIX_THRESHOLDS["elevated"]:
            score -= 5
        elif vix < self.VIX_THRESHOLDS["high"]:
            score -= 15
        else:  # extreme
            score -= 30
        
        # DXY (доллар) - обратная корреляция
        if dxy_trend == "down":
            score += 10  # Слабый доллар = хорошо для крипты
        elif dxy_trend == "up":
            score -= 10
        
        # SPX - прямая корреляция
        if spx_trend == "up":
            score += 10
        elif spx_trend == "down":
            score -= 10
        
        # Fear & Greed traditional
        if fear_greed >= 70:  # Greed
            score += 5
        elif fear_greed <= 30:  # Fear
            score -= 10
        
        # Критическое событие скоро
        if critical_event_hours is not None:
            if critical_event_hours <= 4:
                score -= 20  # Очень близко
            elif critical_event_hours <= 12:
                score -= 10
            elif critical_event_hours <= 24:
                score -= 5
        
        # Определяем sentiment
        if score >= 15:
            sentiment = MacroSentiment.RISK_ON
        elif score >= -10:
            sentiment = MacroSentiment.NEUTRAL
        elif score >= -25:
            sentiment = MacroSentiment.RISK_OFF
        else:
            sentiment = MacroSentiment.EXTREME_FEAR
        
        # Ограничиваем модификатор
        score_modifier = max(-30, min(30, score))
        
        return sentiment, score_modifier
    
    def _generate_reasoning(
        self,
        sentiment: MacroSentiment,
        vix: float,
        dxy_trend: str,
        spx_trend: str,
        fear_greed: int,
        critical_event: Optional[MacroEvent],
        hours_to_critical: Optional[int]
    ) -> str:
        """Сгенерировать объяснение"""
        
        parts = []
        
        # VIX
        if vix >= self.VIX_THRESHOLDS["high"]:
            parts.append(f"⚠️ VIX высокий ({vix:.1f}) - рынки в страхе")
        elif vix <= self.VIX_THRESHOLDS["low"]:
            parts.append(f"✅ VIX низкий ({vix:.1f}) - рынки спокойны")
        
        # DXY
        if dxy_trend == "up":
            parts.append("📈 Доллар укрепляется - давление на крипту")
        elif dxy_trend == "down":
            parts.append("📉 Доллар слабеет - позитив для крипты")
        
        # SPX
        if spx_trend == "down":
            parts.append("📉 S&P 500 падает - risk-off настроения")
        elif spx_trend == "up":
            parts.append("📈 S&P 500 растёт - risk-on настроения")
        
        # Fear & Greed
        if fear_greed <= 25:
            parts.append(f"😱 Традиционные рынки в страхе ({fear_greed})")
        elif fear_greed >= 75:
            parts.append(f"🤑 Традиционные рынки в жадности ({fear_greed})")
        
        # Критическое событие
        if critical_event and hours_to_critical is not None:
            parts.append(f"🚨 {critical_event.name} через {hours_to_critical}ч - высокая волатильность")
        
        # Итог
        sentiment_desc = {
            MacroSentiment.RISK_ON: "🟢 Макро благоприятное для крипты",
            MacroSentiment.NEUTRAL: "🟡 Макро нейтральное",
            MacroSentiment.RISK_OFF: "🔴 Макро негативное для крипты",
            MacroSentiment.EXTREME_FEAR: "⛔ Экстремальный страх на рынках"
        }
        
        parts.insert(0, sentiment_desc.get(sentiment, ""))
        
        return "\n".join(parts)
    
    def _default_result(self) -> MacroAnalysisResult:
        """Результат по умолчанию при ошибке"""
        return MacroAnalysisResult(
            sentiment=MacroSentiment.NEUTRAL,
            score_modifier=0,
            confidence=0.3,
            reasoning="Недостаточно данных для макро-анализа"
        )


# Глобальный instance
macro_analyzer = MacroAnalyzer()
