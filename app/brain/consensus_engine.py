"""
Consensus Engine
Голосование стратегий и достижение консенсуса
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

from app.trading.strategies import (
    StrategySignal,
    SignalDirection,
    SignalStrength
)
from app.brain.market_regime import MarketRegime, RegimeAnalysis

logger = logging.getLogger(__name__)


class ConsensusType(Enum):
    STRONG_CONSENSUS = "strong_consensus"      # 4-5 из 5 согласны
    MODERATE_CONSENSUS = "moderate_consensus"  # 3 из 5 согласны
    WEAK_CONSENSUS = "weak_consensus"          # 2+ из 5, но не явный
    CONFLICT = "conflict"                       # Равное разделение
    NO_SIGNAL = "no_signal"                    # Все NEUTRAL


@dataclass
class StrategyVote:
    """Голос одной стратегии"""
    strategy_name: str
    direction: SignalDirection
    score: float
    confidence: float
    weight: float  # Адаптивный вес
    reasoning: str
    
    # Дополнительно
    entry_price: float = 0
    stop_loss: float = 0
    take_profit: float = 0


@dataclass 
class ConsensusResult:
    """Результат голосования"""
    consensus_type: ConsensusType
    direction: SignalDirection  # Финальное направление
    
    # Агрегированные значения
    combined_score: float
    combined_confidence: float
    
    # Голоса
    votes: List[StrategyVote]
    votes_long: int
    votes_short: int
    votes_neutral: int
    
    # Победившая группа
    winning_votes: List[StrategyVote]
    losing_votes: List[StrategyVote]
    
    # Конфликт
    has_conflict: bool
    conflict_severity: float  # 0-1, насколько сильный конфликт
    
    # SL/TP (усреднённые или от лучшей стратегии)
    suggested_entry: float
    suggested_sl: float
    suggested_tp: float
    
    reasoning: str


class ConsensusEngine:
    """
    Движок консенсуса
    
    Собирает голоса от всех стратегий и определяет:
    1. Есть ли консенсус
    2. Какое направление победило
    3. Насколько серьёзный конфликт (если есть)
    """
    
    # Базовые веса стратегий - ОПТИМИЗИРОВАННЫЕ
    # Swing - надёжная основная стратегия
    # SmartMoney - ICT концепции, высокое качество
    # Divergence - дивергенции, средняя надёжность
    # Scalping - быстрая, более шумная
    # Hold - долгосрочная, редко релевантна для краткосрочных сигналов
    BASE_STRATEGY_WEIGHTS = {
        "SwingStrategy": 1.2,
        "SmartMoneyStrategy": 1.1,
        "DivergenceStrategy": 1.0,
        "ScalpingStrategy": 0.9,
        "HoldStrategy": 0.8
    }
    
    def __init__(self):
        pass
    
    async def collect_votes(
        self,
        symbol: str,
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        whale_data: Dict,
        macro_data: Dict,
        regime: RegimeAnalysis,
        strategy_performance: Dict[str, float]
    ) -> ConsensusResult:
        """Собрать голоса от всех стратегий"""
        logger.info(f"Collecting strategy votes for {symbol}")
        
        from app.trading.strategies import (
            ScalpingStrategy, SwingStrategy, HoldStrategy,
            SmartMoneyStrategy, DivergenceStrategy
        )
        
        strategies = [
            ScalpingStrategy(),
            SwingStrategy(),
            HoldStrategy(),
            SmartMoneyStrategy(),
            DivergenceStrategy()
        ]
        
        votes = []
        
        # Собираем голоса параллельно
        tasks = []
        for strategy in strategies:
            task = self._get_strategy_vote(
                strategy=strategy,
                symbol=symbol,
                market_data=market_data,
                technical_data=technical_data,
                news_data=news_data,
                whale_data=whale_data,
                macro_data=macro_data,
                regime=regime,
                performance=strategy_performance.get(strategy.name, 0.5)
            )
            tasks.append(task)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for i, result in enumerate(results):
            strategy_name = strategies[i].name if i < len(strategies) else f"Strategy_{i}"
            if isinstance(result, StrategyVote):
                votes.append(result)
                logger.info(f"  {strategy_name}: {result.direction.value} (score={result.score:.0f})")
            elif isinstance(result, Exception):
                logger.error(f"  {strategy_name} error: {result}")
            else:
                logger.warning(f"  {strategy_name} returned None")
        
        if not votes:
            return self._no_votes_result()
        
        # Анализируем голоса
        consensus_result = self._analyze_votes(votes, regime)
        
        logger.info(f"Consensus: {consensus_result.consensus_type.value}, "
                   f"Direction: {consensus_result.direction.value}, "
                   f"LONG: {consensus_result.votes_long}, "
                   f"SHORT: {consensus_result.votes_short}")
        
        return consensus_result
    
    async def _get_strategy_vote(
        self,
        strategy,
        symbol: str,
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        whale_data: Dict,
        macro_data: Dict,
        regime: RegimeAnalysis,
        performance: float
    ) -> Optional[StrategyVote]:
        """Получить голос от одной стратегии"""
        
        try:
            # Логируем входные данные
            price = market_data.get("price", 0)
            tech_score = technical_data.get("data", {}).get("score", 0) if isinstance(technical_data.get("data"), dict) else 0
            logger.debug(f"{strategy.name}: price={price}, tech_score={tech_score}")
            
            signal = await strategy.analyze(
                symbol=symbol,
                market_data=market_data,
                technical_data=technical_data,
                news_data=news_data,
                whale_data=whale_data,
                macro_data=macro_data
            )
            
            if signal is None:
                logger.debug(f"{strategy.name} returned None for {symbol}")
                direction = SignalDirection.NEUTRAL
                score = 0
                confidence = 0.5
                reasoning = "No signal from strategy"
                weight = self._calculate_weight(strategy.name, regime, performance)
                
                # Отправляем обновление голоса для промежуточных статусов
                await self._broadcast_vote(symbol, strategy.name, direction.value, score)
                
                return StrategyVote(
                    strategy_name=strategy.name,
                    direction=direction,
                    score=score,
                    confidence=confidence,
                    weight=weight,
                    reasoning=reasoning
                )
            
            weight = self._calculate_weight(strategy.name, regime, performance)
            
            # Корректируем вес по режиму рынка
            if strategy.name in regime.avoid_strategies:
                weight *= 0.5
            elif strategy.name in regime.recommended_strategies:
                weight *= 1.3
            
            # Отправляем обновление голоса для промежуточных статусов
            await self._broadcast_vote(symbol, strategy.name, signal.direction.value, signal.score)
            
            return StrategyVote(
                strategy_name=strategy.name,
                direction=signal.direction,
                score=signal.score,
                confidence=signal.confidence,
                weight=weight,
                reasoning=signal.reasoning,
                entry_price=signal.entry_price,
                stop_loss=signal.stop_loss,
                take_profit=signal.take_profit
            )
            
        except Exception as e:
            logger.error(f"Strategy {strategy.name} vote error: {e}")
            return None
    
    async def _broadcast_vote(self, symbol: str, strategy_name: str, direction: str, score: float):
        """Разослать обновление голоса для промежуточных статусов"""
        try:
            from app.trading.notifier import get_notifier
            notifier = get_notifier()
            if notifier:
                await notifier.broadcast_vote_update(
                    symbol=symbol,
                    strategy_name=strategy_name,
                    direction=direction,
                    score=score
                )
        except Exception as e:
            logger.debug(f"Vote broadcast error: {e}")
    
    def _calculate_weight(
        self, 
        strategy_name: str, 
        regime: RegimeAnalysis,
        historical_performance: float
    ) -> float:
        """Рассчитать адаптивный вес стратегии"""
        
        base_weight = self.BASE_STRATEGY_WEIGHTS.get(strategy_name, 1.0)
        
        # Модификатор от режима рынка
        regime_boosts = {
            "ScalpingStrategy": {
                MarketRegime.RANGING: 1.3,
                MarketRegime.LOW_VOLATILITY: 1.2,
                MarketRegime.HIGH_VOLATILITY: 0.6,
                MarketRegime.STRONG_UPTREND: 0.7,
                MarketRegime.STRONG_DOWNTREND: 0.7
            },
            "SwingStrategy": {
                MarketRegime.UPTREND: 1.3,
                MarketRegime.DOWNTREND: 1.3,
                MarketRegime.STRONG_UPTREND: 1.2,
                MarketRegime.STRONG_DOWNTREND: 1.2,
                MarketRegime.RANGING: 0.6,
                MarketRegime.CHOPPY: 0.5
            },
            "HoldStrategy": {
                MarketRegime.STRONG_UPTREND: 1.4,
                MarketRegime.STRONG_DOWNTREND: 1.4,
                MarketRegime.RANGING: 0.4,
                MarketRegime.CHOPPY: 0.3
            },
            "SmartMoneyStrategy": {
                MarketRegime.MANIPULATION: 1.5,
                MarketRegime.BREAKOUT_UP: 1.3,
                MarketRegime.BREAKOUT_DOWN: 1.3,
                MarketRegime.HIGH_VOLATILITY: 1.2
            },
            "DivergenceStrategy": {
                MarketRegime.RANGING: 1.4,
                MarketRegime.WEAK_UPTREND: 1.3,
                MarketRegime.WEAK_DOWNTREND: 1.3,
                MarketRegime.STRONG_UPTREND: 0.7,
                MarketRegime.STRONG_DOWNTREND: 0.7
            }
        }
        
        regime_modifier = 1.0
        if strategy_name in regime_boosts:
            regime_modifier = regime_boosts[strategy_name].get(
                regime.primary_regime, 1.0
            )
        
        # Модификатор от исторической точности
        performance_modifier = 0.6 + (historical_performance * 0.8)
        
        final_weight = base_weight * regime_modifier * performance_modifier
        
        return max(0.3, min(2.0, final_weight))
    
    def _analyze_votes(
        self, 
        votes: List[StrategyVote],
        regime: RegimeAnalysis
    ) -> ConsensusResult:
        """Анализировать голоса и определить консенсус"""
        
        long_votes = [v for v in votes if v.direction == SignalDirection.LONG]
        short_votes = [v for v in votes if v.direction == SignalDirection.SHORT]
        neutral_votes = [v for v in votes if v.direction == SignalDirection.NEUTRAL]
        
        # Взвешенные суммы
        weighted_long = sum(v.score * v.weight * v.confidence for v in long_votes)
        weighted_short = sum(abs(v.score) * v.weight * v.confidence for v in short_votes)
        
        # Определяем консенсус
        consensus_type, direction, winning, losing = self._determine_consensus(
            long_votes, short_votes, neutral_votes,
            weighted_long, weighted_short
        )
        
        # Рассчитываем combined score и confidence
        if direction == SignalDirection.LONG and long_votes:
            combined_score = weighted_long / sum(v.weight for v in long_votes)
            combined_confidence = sum(v.confidence * v.weight for v in long_votes) / sum(v.weight for v in long_votes)
        elif direction == SignalDirection.SHORT and short_votes:
            combined_score = -weighted_short / sum(v.weight for v in short_votes)
            combined_confidence = sum(v.confidence * v.weight for v in short_votes) / sum(v.weight for v in short_votes)
        else:
            combined_score = 0
            combined_confidence = 0.5
        
        # Конфликт
        has_conflict = consensus_type == ConsensusType.CONFLICT
        conflict_severity = self._calculate_conflict_severity(
            len(long_votes), len(short_votes), weighted_long, weighted_short
        )
        
        # SL/TP от лучшей стратегии
        entry, sl, tp = self._calculate_levels(winning, direction)
        
        # Reasoning
        reasoning = self._generate_consensus_reasoning(
            consensus_type, direction, votes, regime
        )
        
        return ConsensusResult(
            consensus_type=consensus_type,
            direction=direction,
            combined_score=combined_score,
            combined_confidence=combined_confidence,
            votes=votes,
            votes_long=len(long_votes),
            votes_short=len(short_votes),
            votes_neutral=len(neutral_votes),
            winning_votes=winning,
            losing_votes=losing,
            has_conflict=has_conflict,
            conflict_severity=conflict_severity,
            suggested_entry=entry,
            suggested_sl=sl,
            suggested_tp=tp,
            reasoning=reasoning
        )
    
    def _determine_consensus(
        self,
        long_votes: List[StrategyVote],
        short_votes: List[StrategyVote],
        neutral_votes: List[StrategyVote],
        weighted_long: float,
        weighted_short: float
    ) -> Tuple[ConsensusType, SignalDirection, List[StrategyVote], List[StrategyVote]]:
        """Определить тип консенсуса"""
        
        n_long = len(long_votes)
        n_short = len(short_votes)
        n_neutral = len(neutral_votes)
        total = n_long + n_short + n_neutral
        
        if total == 0:
            return ConsensusType.NO_SIGNAL, SignalDirection.NEUTRAL, [], []
        
        if n_long == 0 and n_short == 0:
            return ConsensusType.NO_SIGNAL, SignalDirection.NEUTRAL, neutral_votes, []
        
        # Сильный консенсус: 4-5 из 5
        if n_long >= 4:
            return ConsensusType.STRONG_CONSENSUS, SignalDirection.LONG, long_votes, short_votes
        if n_short >= 4:
            return ConsensusType.STRONG_CONSENSUS, SignalDirection.SHORT, short_votes, long_votes
        
        # Умеренный консенсус: 3 из 5
        if n_long >= 3 and n_short <= 1:
            return ConsensusType.MODERATE_CONSENSUS, SignalDirection.LONG, long_votes, short_votes
        if n_short >= 3 and n_long <= 1:
            return ConsensusType.MODERATE_CONSENSUS, SignalDirection.SHORT, short_votes, long_votes
        
        # Конфликт: 2 vs 2
        if abs(n_long - n_short) <= 1 and n_long >= 2 and n_short >= 2:
            if weighted_long > weighted_short * 1.3:
                return ConsensusType.CONFLICT, SignalDirection.LONG, long_votes, short_votes
            elif weighted_short > weighted_long * 1.3:
                return ConsensusType.CONFLICT, SignalDirection.SHORT, short_votes, long_votes
            else:
                return ConsensusType.CONFLICT, SignalDirection.NEUTRAL, [], long_votes + short_votes
        
        # Слабый консенсус
        if n_long > n_short:
            return ConsensusType.WEAK_CONSENSUS, SignalDirection.LONG, long_votes, short_votes
        elif n_short > n_long:
            return ConsensusType.WEAK_CONSENSUS, SignalDirection.SHORT, short_votes, long_votes
        
        return ConsensusType.NO_SIGNAL, SignalDirection.NEUTRAL, neutral_votes, []
    
    def _calculate_conflict_severity(
        self,
        n_long: int,
        n_short: int,
        weighted_long: float,
        weighted_short: float
    ) -> float:
        """Рассчитать серьёзность конфликта (0-1)"""
        
        if n_long == 0 or n_short == 0:
            return 0.0
        
        vote_ratio = min(n_long, n_short) / max(n_long, n_short)
        
        if weighted_long == 0 and weighted_short == 0:
            weight_ratio = 1.0
        else:
            weight_ratio = min(weighted_long, weighted_short) / max(weighted_long, weighted_short, 0.001)
        
        severity = (vote_ratio + weight_ratio) / 2
        
        return severity
    
    def _calculate_levels(
        self,
        winning_votes: List[StrategyVote],
        direction: SignalDirection
    ) -> Tuple[float, float, float]:
        """Рассчитать SL/TP уровни"""
        
        if not winning_votes:
            return 0, 0, 0
        
        best_vote = max(winning_votes, key=lambda v: v.weight * v.confidence)
        
        return best_vote.entry_price, best_vote.stop_loss, best_vote.take_profit
    
    def _generate_consensus_reasoning(
        self,
        consensus_type: ConsensusType,
        direction: SignalDirection,
        votes: List[StrategyVote],
        regime: RegimeAnalysis
    ) -> str:
        """Сгенерировать объяснение консенсуса"""
        
        parts = []
        
        consensus_desc = {
            ConsensusType.STRONG_CONSENSUS: "🟢 СИЛЬНЫЙ КОНСЕНСУС",
            ConsensusType.MODERATE_CONSENSUS: "🟡 УМЕРЕННЫЙ КОНСЕНСУС",
            ConsensusType.WEAK_CONSENSUS: "🟠 СЛАБЫЙ КОНСЕНСУС",
            ConsensusType.CONFLICT: "🔴 КОНФЛИКТ СТРАТЕГИЙ",
            ConsensusType.NO_SIGNAL: "⚪ НЕТ СИГНАЛА"
        }
        parts.append(consensus_desc.get(consensus_type, ""))
        
        if direction == SignalDirection.LONG:
            parts.append("➡️ Направление: LONG")
        elif direction == SignalDirection.SHORT:
            parts.append("➡️ Направление: SHORT")
        else:
            parts.append("➡️ Направление: NEUTRAL")
        
        long_names = [v.strategy_name.replace("Strategy", "") for v in votes if v.direction == SignalDirection.LONG]
        short_names = [v.strategy_name.replace("Strategy", "") for v in votes if v.direction == SignalDirection.SHORT]
        
        if long_names:
            parts.append(f"📈 LONG: {', '.join(long_names)}")
        if short_names:
            parts.append(f"📉 SHORT: {', '.join(short_names)}")
        
        parts.append(f"📊 Режим рынка: {regime.primary_regime.value}")
        
        return "\n".join(parts)
    
    def _no_votes_result(self) -> ConsensusResult:
        """Результат без голосов"""
        return ConsensusResult(
            consensus_type=ConsensusType.NO_SIGNAL,
            direction=SignalDirection.NEUTRAL,
            combined_score=0,
            combined_confidence=0,
            votes=[],
            votes_long=0,
            votes_short=0,
            votes_neutral=0,
            winning_votes=[],
            losing_votes=[],
            has_conflict=False,
            conflict_severity=0,
            suggested_entry=0,
            suggested_sl=0,
            suggested_tp=0,
            reasoning="No strategy votes collected"
        )


# Глобальный instance
consensus_engine = ConsensusEngine()
