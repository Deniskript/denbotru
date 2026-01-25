"""
AI Conflict Resolver
Разрешение конфликтов между стратегиями через AI
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

from app.brain.consensus_engine import ConsensusResult, ConsensusType, StrategyVote
from app.brain.market_regime import RegimeAnalysis, MarketRegime

logger = logging.getLogger(__name__)


@dataclass
class ConflictResolution:
    """Результат разрешения конфликта"""
    resolved_direction: str  # LONG, SHORT, SKIP
    confidence: float
    reasoning: str
    
    # Факторы решения
    deciding_factors: List[str]
    risk_warnings: List[str]
    
    # Модификаторы
    position_size_modifier: float  # 0.5x, 1x, 1.5x
    confidence_modifier: float
    
    # Для отладки
    ai_raw_response: str


class ConflictResolver:
    """
    Разрешитель конфликтов через AI
    
    Когда стратегии не согласны, AI анализирует:
    1. Текущий контекст рынка
    2. Историческую производительность
    3. Силу аргументов каждой стороны
    4. Память об ошибках
    """
    
    RESOLUTION_PROMPT = """Ты - эксперт-трейдер, разрешающий конфликт между торговыми стратегиями.

## СИТУАЦИЯ

Символ: {symbol}
Текущая цена: ${current_price:,.2f}
Режим рынка: {regime} (confidence: {regime_confidence:.0%})

## КОНФЛИКТ СТРАТЕГИЙ

Голоса ЗА LONG:
{long_votes}

Голоса ЗА SHORT:
{short_votes}

## КОНТЕКСТ

Технический анализ:
- Тренд: {trend}
- RSI: {rsi}
- MACD: {macd_signal}
- EMA alignment: {ema_alignment}

Whale Activity:
- Funding Rate: {funding}%
- Long/Short Ratio: {ls_ratio}
- Whale Sentiment: {whale_sentiment}

Макро:
- Fear & Greed: {fear_greed}
- VIX: {vix}
- Macro Sentiment: {macro_sentiment}

Манипуляции:
- Риск: {manipulation_risk}
- Обнаружено: {manipulation_signals}

## ПАМЯТЬ БОТА

Историческая точность стратегий:
{strategy_performance}

Последние 10 сделок: {recent_performance}

Частые ошибки:
{common_mistakes}

## ЗАДАЧА

Разреши конфликт и прими решение:
1. LONG - если аргументы за покупку сильнее
2. SHORT - если аргументы за продажу сильнее  
3. SKIP - если риск слишком высок или аргументы равны

Учитывай:
- В {regime} режиме лучше работают: {recommended_strategies}
- Избегать: {avoid_strategies}
- {memory_warning}

## ФОРМАТ ОТВЕТА (строго JSON)

{{
    "decision": "LONG" | "SHORT" | "SKIP",
    "confidence": 0.0-1.0,
    "reasoning": "Детальное объяснение решения",
    "deciding_factors": ["Фактор 1", "Фактор 2", ...],
    "risk_warnings": ["Риск 1", "Риск 2", ...],
    "position_size_modifier": 0.5 | 1.0 | 1.5,
    "confidence_modifier": 0.8-1.2
}}"""

    def __init__(self):
        self.ai_client = None
    
    async def _get_ai_client(self):
        """Получить AI клиент"""
        if not self.ai_client:
            from app.services.ai.openrouter import OpenRouterClient
            self.ai_client = OpenRouterClient()
        return self.ai_client
    
    async def resolve(
        self,
        symbol: str,
        current_price: float,
        consensus: ConsensusResult,
        regime: RegimeAnalysis,
        technical_data: Dict,
        whale_data: Dict,
        macro_data: Dict,
        manipulation_data: Dict,
        memory
    ) -> ConflictResolution:
        """Разрешить конфликт через AI"""
        logger.info(f"Resolving conflict for {symbol} via AI")
        
        try:
            # Формируем промпт
            prompt = self._build_prompt(
                symbol=symbol,
                current_price=current_price,
                consensus=consensus,
                regime=regime,
                technical_data=technical_data,
                whale_data=whale_data,
                macro_data=macro_data,
                manipulation_data=manipulation_data,
                memory=memory
            )
            
            # Запрашиваем AI
            ai_client = await self._get_ai_client()
            
            response = await ai_client.complete(
                prompt=prompt,
                max_tokens=1000,
                temperature=0.3
            )
            
            # Парсим ответ
            resolution = self._parse_response(response)
            
            logger.info(f"Conflict resolved: {resolution.resolved_direction} "
                       f"(confidence: {resolution.confidence:.2f})")
            
            return resolution
            
        except Exception as e:
            logger.error(f"Conflict resolution error: {e}")
            return self._fallback_resolution(consensus)
    
    def _build_prompt(
        self,
        symbol: str,
        current_price: float,
        consensus: ConsensusResult,
        regime: RegimeAnalysis,
        technical_data: Dict,
        whale_data: Dict,
        macro_data: Dict,
        manipulation_data: Dict,
        memory
    ) -> str:
        """Построить промпт для AI"""
        
        tech = technical_data.get("data", {})
        whale = whale_data.get("data", {})
        macro = macro_data.get("data", {})
        manip = manipulation_data.get("data", {})
        
        # Форматируем голоса
        from app.trading.strategies import SignalDirection
        long_votes = self._format_votes([v for v in consensus.votes if v.direction == SignalDirection.LONG])
        short_votes = self._format_votes([v for v in consensus.votes if v.direction == SignalDirection.SHORT])
        
        # Память
        memory_insights = memory.get_memory_insights()
        strategy_perf = "\n".join([
            f"  - {name}: {perf*100:.0f}% win rate"
            for name, perf in memory_insights["strategy_performance"].items()
        ]) or "Нет данных"
        
        recent_perf = memory_insights["recent_performance"]
        recent_str = f"Win rate: {recent_perf['win_rate']*100:.0f}%, " \
                    f"Avg PnL: {recent_perf['avg_pnl']:+.2f}%, " \
                    f"Серия: {recent_perf['streak']}"
        
        mistakes = "\n".join([
            f"  - {m['type']}: {m['description']} ({m['occurrences']} раз)"
            for m in memory_insights["common_mistakes"]
        ]) or "Нет данных"
        
        # Memory warning
        memory_warning = ""
        if recent_perf["streak"] <= -2:
            memory_warning = f"⚠️ ВНИМАНИЕ: Серия из {abs(recent_perf['streak'])} убытков подряд!"
        
        # Манипуляции
        manip_signals = ", ".join([
            s.get("type", "unknown") for s in manip.get("manipulation_signals", [])[:3]
        ]) or "Не обнаружено"
        
        # Whale data extraction
        funding = 0
        ls_ratio = 1
        if isinstance(whale.get("funding_rate"), dict):
            funding = whale["funding_rate"].get("current", 0) * 100
        elif isinstance(whale.get("funding_rate"), (int, float)):
            funding = whale["funding_rate"] * 100
        
        if isinstance(whale.get("long_short_ratio"), dict):
            ls_ratio = whale["long_short_ratio"].get("ratio", 1)
        elif isinstance(whale.get("long_short_ratio"), (int, float)):
            ls_ratio = whale["long_short_ratio"]
        
        return self.RESOLUTION_PROMPT.format(
            symbol=symbol,
            current_price=current_price,
            regime=regime.primary_regime.value,
            regime_confidence=regime.confidence,
            long_votes=long_votes or "Нет голосов",
            short_votes=short_votes or "Нет голосов",
            trend=tech.get("trend", "neutral"),
            rsi=tech.get("rsi_14", tech.get("rsi", 50)),
            macd_signal=tech.get("macd_signal", "neutral"),
            ema_alignment=self._describe_ema(tech),
            funding=funding,
            ls_ratio=ls_ratio,
            whale_sentiment=whale.get("whale_sentiment", whale.get("sentiment", "neutral")),
            fear_greed=tech.get("fear_greed_value", macro.get("fear_greed", 50)),
            vix=macro.get("vix_level", macro.get("vix", 20)),
            macro_sentiment=macro.get("sentiment", "neutral"),
            manipulation_risk=manip.get("overall_risk", "low"),
            manipulation_signals=manip_signals,
            strategy_performance=strategy_perf,
            recent_performance=recent_str,
            common_mistakes=mistakes,
            recommended_strategies=", ".join(regime.recommended_strategies) or "Все",
            avoid_strategies=", ".join(regime.avoid_strategies) or "Нет",
            memory_warning=memory_warning
        )
    
    def _format_votes(self, votes: List[StrategyVote]) -> str:
        """Форматировать голоса для промпта"""
        if not votes:
            return ""
        
        lines = []
        for v in votes:
            reasoning_short = v.reasoning[:200] if v.reasoning else "No reasoning"
            lines.append(
                f"  • {v.strategy_name}: Score {v.score:+.0f}, "
                f"Confidence {v.confidence:.0%}, Weight {v.weight:.2f}\n"
                f"    Reasoning: {reasoning_short}..."
            )
        
        return "\n".join(lines)
    
    def _describe_ema(self, tech: Dict) -> str:
        """Описать EMA alignment"""
        ema_21 = tech.get("ema_21", tech.get("ema_short", 0))
        ema_50 = tech.get("ema_50", tech.get("ema_medium", 0))
        ema_200 = tech.get("ema_200", tech.get("ema_long", 0))
        
        if not ema_21 or not ema_50 or not ema_200:
            return "Unknown"
        
        if ema_21 > ema_50 > ema_200:
            return "Bullish (21 > 50 > 200)"
        elif ema_21 < ema_50 < ema_200:
            return "Bearish (21 < 50 < 200)"
        elif ema_21 > ema_50:
            return "Mixed Bullish (21 > 50)"
        elif ema_21 < ema_50:
            return "Mixed Bearish (21 < 50)"
        return "Neutral"
    
    def _parse_response(self, response: str) -> ConflictResolution:
        """Распарсить ответ AI"""
        import json
        
        try:
            # Извлекаем JSON
            start = response.find('{')
            end = response.rfind('}') + 1
            
            if start == -1 or end == 0:
                raise ValueError("No JSON found in response")
            
            json_str = response[start:end]
            data = json.loads(json_str)
            
            return ConflictResolution(
                resolved_direction=data.get("decision", "SKIP"),
                confidence=float(data.get("confidence", 0.5)),
                reasoning=data.get("reasoning", ""),
                deciding_factors=data.get("deciding_factors", []),
                risk_warnings=data.get("risk_warnings", []),
                position_size_modifier=float(data.get("position_size_modifier", 1.0)),
                confidence_modifier=float(data.get("confidence_modifier", 1.0)),
                ai_raw_response=response
            )
            
        except Exception as e:
            logger.error(f"Failed to parse AI response: {e}")
            return ConflictResolution(
                resolved_direction="SKIP",
                confidence=0.3,
                reasoning=f"Failed to parse AI response: {e}",
                deciding_factors=[],
                risk_warnings=["AI parsing error"],
                position_size_modifier=0.5,
                confidence_modifier=0.8,
                ai_raw_response=response
            )
    
    def _fallback_resolution(self, consensus: ConsensusResult) -> ConflictResolution:
        """Fallback решение при ошибке AI"""
        
        # Если есть хоть какой-то перевес - следуем ему с низкой confidence
        if consensus.votes_long > consensus.votes_short + 1:
            direction = "LONG"
        elif consensus.votes_short > consensus.votes_long + 1:
            direction = "SHORT"
        else:
            direction = "SKIP"
        
        return ConflictResolution(
            resolved_direction=direction,
            confidence=0.4,
            reasoning="Fallback resolution due to AI error. Based on vote count.",
            deciding_factors=["Vote majority"],
            risk_warnings=["AI resolution failed", "Using simple majority vote"],
            position_size_modifier=0.5,
            confidence_modifier=0.7,
            ai_raw_response=""
        )


# Глобальный instance
conflict_resolver = ConflictResolver()
