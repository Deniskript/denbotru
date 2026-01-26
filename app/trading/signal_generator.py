"""
Signal Generator - УЛУЧШЕННАЯ ВЕРСИЯ С ДИНАМИЧЕСКИМИ ФИЛЬТРАМИ
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field

from app.core.config import settings
from app.modules import (
    TechnicalModule, MarketDataModule, NewsModule,
    SentimentModule, WhaleModule, Aggregator
)
from app.services.ai.openrouter import openrouter_analyzer
from .models import (
    TradeSignal as LegacyTradeSignal, Direction, SignalStrength, 
    TradingMode, TriggerType
)
from .event_watchers import TriggerEvent

logger = logging.getLogger(__name__)


@dataclass
class BrainTradeSignal:
    """Торговый сигнал от Decision Brain"""
    id: str
    symbol: str
    direction: str  # LONG, SHORT (НЕ Direction.LONG!)
    score: float
    confidence: float
    
    entry_price: float
    stop_loss: float
    take_profit: float
    
    # Метаданные
    strategy_name: str
    trading_mode: str
    timeframe: str
    reasoning: str
    
    # Brain данные
    market_regime: str
    consensus_type: str
    had_conflict: bool
    strategy_votes: Dict[str, str]
    deciding_factors: List[str]
    risk_warnings: List[str]
    
    # Risk
    risk_percent: float = 1.5
    risk_reward_ratio: float = 2.0
    position_size_modifier: float = 1.0
    
    # Timestamps
    created_at: datetime = field(default_factory=datetime.utcnow)
    valid_until: Optional[datetime] = None
    
    # Для совместимости с notifier
    modules_data: Dict = field(default_factory=dict)


@dataclass
class FilterResult:
    """Результат проверки фильтров"""
    passed: bool
    reason: str
    details: Dict = field(default_factory=dict)


class SignalGenerator:
    """
    Генератор торговых сигналов - УЛУЧШЕННАЯ ВЕРСИЯ
    
    Особенности:
    - Динамический cooldown по режиму рынка
    - Динамические пороги по типу консенсуса
    - Подробное логирование
    - Защита от overtrading
    """
    
    # ==================== LEGACY THRESHOLDS ====================
    THRESHOLDS = {
        TradingMode.SCALPING: {
            "min_score": 25,
            "min_confidence": 0.4,
            "stop_loss_percent": 1.0,
            "take_profit_multiplier": 1.5,
            "expiry_minutes": 30
        },
        TradingMode.SWING: {
            "min_score": 35,
            "min_confidence": 0.45,
            "stop_loss_percent": 2.0,
            "take_profit_multiplier": 2.0,
            "expiry_minutes": 240
        },
        TradingMode.POSITION: {
            "min_score": 50,
            "min_confidence": 0.5,
            "stop_loss_percent": 3.0,
            "take_profit_multiplier": 2.5,
            "expiry_minutes": 1440
        },
        TradingMode.HOLD: {
            "min_score": 60,
            "min_confidence": 0.55,
            "stop_loss_percent": 5.0,
            "take_profit_multiplier": 3.0,
            "expiry_minutes": 10080
        }
    }
    
    URGENT_THRESHOLD_REDUCTION = 10
    
    # ==================== COOLDOWN НАСТРОЙКИ ====================
    
    COOLDOWN_BY_REGIME = {
        "strong_uptrend": 180,      # 3 минуты
        "uptrend": 240,             # 4 минуты
        "weak_uptrend": 300,        # 5 минут
        "strong_downtrend": 180,
        "downtrend": 240,
        "weak_downtrend": 300,
        "ranging": 600,             # 10 минут
        "choppy": 900,              # 15 минут
        "high_volatility": 600,
        "low_volatility": 300,
        "manipulation": 1800,       # 30 минут
        "breakout_up": 120,         # 2 минуты
        "breakout_down": 120,
        "uncertain": 600,
    }
    
    DEFAULT_COOLDOWN = 300
    
    # ==================== DYNAMIC FILTER НАСТРОЙКИ ====================
    
    # Пороги по типу консенсуса - ОПТИМИЗИРОВАННЫЕ
    THRESHOLDS_BY_CONSENSUS = {
        # 4-5 стратегий согласны - самые мягкие пороги
        "strong_consensus": {
            "min_score": 35,
            "min_confidence": 0.50,
            "min_rr": 1.3
        },
        # 3 стратегии согласны
        "moderate_consensus": {
            "min_score": 40,
            "min_confidence": 0.55,
            "min_rr": 1.5
        },
        # 2 стратегии согласны - строже
        "weak_consensus": {
            "min_score": 45,
            "min_confidence": 0.60,
            "min_rr": 1.8
        },
        # Конфликт стратегий - очень строго
        "conflict": {
            "min_score": 60,
            "min_confidence": 0.70,
            "min_rr": 2.0
        },
        # Нет консенсуса - блокировка
        "no_signal": {
            "min_score": 999,
            "min_confidence": 0.99,
            "min_rr": 999
        }
    }
    
    # Дефолтные пороги (fallback)
    DEFAULT_DYNAMIC_THRESHOLDS = {
        "min_score": 45,
        "min_confidence": 0.55,
        "min_rr": 1.5
    }
    
    # DEV MODE: Лимиты отключены на время разработки
    MAX_SIGNALS_PER_HOUR = 99999      # Без лимита
    MAX_SIGNALS_PER_SYMBOL_PER_DAY = 99999  # Без лимита
    
    def __init__(self, bybit_provider=None, cryptocompare_key: str = ""):
        self.bybit = bybit_provider
        self.cryptocompare_key = cryptocompare_key
        self.ai_analyzer = openrouter_analyzer
        self.trading_mode = "SWING"
        
        # Lazy init modules
        self._modules_initialized = False
        self.modules = {}
        self.aggregator = None
        
        # Brain instance (lazy)
        self._brain = None
        
        # Cooldown tracking
        self._last_signal_time: Dict[str, datetime] = {}
        self._last_regime: Dict[str, str] = {}
        
        # Signal counters
        self._signals_this_hour: int = 0
        self._signals_per_symbol_today: Dict[str, int] = {}
        self._hour_start: datetime = datetime.utcnow()
        self._day_start: datetime = datetime.utcnow().replace(hour=0, minute=0, second=0)
        
        # Cache
        self._last_decisions: Dict[str, Any] = {}
        
        # Filter stats
        self._filter_stats: Dict[str, int] = {
            "total_analyzed": 0,
            "passed": 0,
            "filtered_cooldown": 0,
            "filtered_score": 0,
            "filtered_confidence": 0,
            "filtered_rr": 0,
            "filtered_skip": 0,
            "filtered_max_signals": 0
        }
    
    def _init_modules(self):
        """Initialize modules lazily"""
        if self._modules_initialized:
            return
        
        if self.bybit:
            self.modules = {
                "technical": TechnicalModule(self.bybit),
                "market_data": MarketDataModule(self.bybit),
                "news": NewsModule(self.cryptocompare_key),
                "sentiment": SentimentModule(),
                "whale": WhaleModule("")
            }
            self.aggregator = Aggregator(self.modules)
        
        self._modules_initialized = True
    
    @property
    def brain(self):
        """Lazy load brain"""
        if self._brain is None:
            try:
                from app.brain.decision_brain import decision_brain
                self._brain = decision_brain
            except Exception as e:
                logger.error(f"Failed to load decision_brain: {e}")
        return self._brain
    
    # ==================== COOLDOWN ====================
    
    def _get_cooldown_seconds(self, regime: str) -> int:
        """Получить cooldown для режима рынка"""
        return self.COOLDOWN_BY_REGIME.get(regime, self.DEFAULT_COOLDOWN)
    
    def _check_cooldown(self, symbol: str) -> FilterResult:
        """Проверить cooldown для символа"""
        last_time = self._last_signal_time.get(symbol)
        
        if last_time is None:
            return FilterResult(passed=True, reason="first_signal")
        
        last_regime = self._last_regime.get(symbol, "uncertain")
        cooldown_seconds = self._get_cooldown_seconds(last_regime)
        
        elapsed = (datetime.utcnow() - last_time).total_seconds()
        
        if elapsed < cooldown_seconds:
            remaining = int(cooldown_seconds - elapsed)
            return FilterResult(
                passed=False,
                reason="cooldown",
                details={
                    "remaining_seconds": remaining,
                    "cooldown_total": cooldown_seconds,
                    "regime": last_regime
                }
            )
        
        return FilterResult(passed=True, reason="cooldown_passed")
    
    # ==================== COUNTER CHECKS ====================
    
    def _check_signal_limits(self, symbol: str) -> FilterResult:
        """Проверить лимиты на количество сигналов"""
        now = datetime.utcnow()
        
        # Reset hourly counter
        if (now - self._hour_start).total_seconds() > 3600:
            self._signals_this_hour = 0
            self._hour_start = now
        
        # Reset daily counter
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if self._day_start < today_start:
            self._signals_per_symbol_today = {}
            self._day_start = today_start
        
        # Check hourly limit
        if self._signals_this_hour >= self.MAX_SIGNALS_PER_HOUR:
            return FilterResult(
                passed=False,
                reason="max_signals_per_hour",
                details={"limit": self.MAX_SIGNALS_PER_HOUR}
            )
        
        # Check daily symbol limit
        symbol_today = self._signals_per_symbol_today.get(symbol, 0)
        if symbol_today >= self.MAX_SIGNALS_PER_SYMBOL_PER_DAY:
            return FilterResult(
                passed=False,
                reason="max_signals_per_symbol_today",
                details={"symbol": symbol, "limit": self.MAX_SIGNALS_PER_SYMBOL_PER_DAY}
            )
        
        return FilterResult(passed=True, reason="limits_ok")
    
    # ==================== QUALITY FILTERS ====================
    
    def _get_dynamic_thresholds(self, consensus_type: str) -> Dict:
        """Получить пороги для типа консенсуса"""
        return self.THRESHOLDS_BY_CONSENSUS.get(consensus_type, self.DEFAULT_DYNAMIC_THRESHOLDS)
    
    def _check_quality(self, decision, rr_ratio: float) -> FilterResult:
        """Проверить качество сигнала"""
        consensus_type = decision.consensus_type.value if hasattr(decision.consensus_type, 'value') else str(decision.consensus_type)
        thresholds = self._get_dynamic_thresholds(consensus_type)
        
        # Score check
        if abs(decision.final_score) < thresholds["min_score"]:
            return FilterResult(
                passed=False,
                reason="score_too_low",
                details={
                    "score": decision.final_score,
                    "min_required": thresholds["min_score"],
                    "consensus": consensus_type
                }
            )
        
        # Confidence check
        if decision.final_confidence < thresholds["min_confidence"]:
            return FilterResult(
                passed=False,
                reason="confidence_too_low",
                details={
                    "confidence": decision.final_confidence,
                    "min_required": thresholds["min_confidence"],
                    "consensus": consensus_type
                }
            )
        
        # R:R check
        if rr_ratio < thresholds["min_rr"]:
            return FilterResult(
                passed=False,
                reason="rr_too_low",
                details={
                    "rr_ratio": rr_ratio,
                    "min_required": thresholds["min_rr"]
                }
            )
        
        return FilterResult(passed=True, reason="quality_ok")
    
    # ==================== BRAIN SIGNAL GENERATION ====================
    
    async def generate_signal_via_brain(
        self,
        symbol: str,
        trading_mode: TradingMode = TradingMode.SWING
    ) -> Optional[BrainTradeSignal]:
        """
        Генерация сигнала через Decision Brain с улучшенными фильтрами
        """
        from app.services.activity_logger import activity_logger
        
        self._filter_stats["total_analyzed"] += 1
        
        logger.info(f"🧠 [{symbol}] Starting Brain analysis")
        activity_logger.analyzing(symbol, "DecisionBrain full analysis")
        
        # ====== FILTER 1: Cooldown ======
        cooldown_check = self._check_cooldown(symbol)
        if not cooldown_check.passed:
            self._filter_stats["filtered_cooldown"] += 1
            logger.debug(
                f"⏳ [{symbol}] Cooldown: {cooldown_check.details.get('remaining_seconds', 0)}s remaining"
            )
            return None
        
        # ====== FILTER 2: Limits ======
        limits_check = self._check_signal_limits(symbol)
        if not limits_check.passed:
            self._filter_stats["filtered_max_signals"] += 1
            logger.info(f"🚫 [{symbol}] Limit reached: {limits_check.reason}")
            return None
        
        try:
            # ====== DECISION BRAIN ======
            if not self.brain:
                logger.error("Decision Brain not available")
                return None
            
            decision = await self.brain.decide(symbol)
            
            if decision is None:
                logger.warning(f"[{symbol}] Brain returned None")
                return None
            
            self._last_decisions[symbol] = decision
            
            # Save regime for cooldown
            regime = decision.market_regime.value if hasattr(decision.market_regime, 'value') else str(decision.market_regime)
            self._last_regime[symbol] = regime
            
            # ====== FILTER 3: SKIP ======
            if decision.action == "SKIP":
                self._filter_stats["filtered_skip"] += 1
                logger.info(f"⏭️ [{symbol}] Brain SKIP: {decision.reasoning[:80]}")
                return None
            
            # ====== Calculate R:R ======
            risk = abs(decision.entry_price - decision.stop_loss)
            reward = abs(decision.take_profit - decision.entry_price)
            rr_ratio = reward / risk if risk > 0 else 0
            
            # ====== FILTER 4: Quality ======
            quality_check = self._check_quality(decision, rr_ratio)
            if not quality_check.passed:
                reason = quality_check.reason
                if "score" in reason:
                    self._filter_stats["filtered_score"] += 1
                elif "confidence" in reason:
                    self._filter_stats["filtered_confidence"] += 1
                elif "rr" in reason:
                    self._filter_stats["filtered_rr"] += 1
                
                consensus_type = decision.consensus_type.value if hasattr(decision.consensus_type, 'value') else str(decision.consensus_type)
                logger.info(
                    f"📉 [{symbol}] Filtered ({reason}): "
                    f"score={decision.final_score:.0f}, "
                    f"conf={decision.final_confidence:.2f}, "
                    f"R:R={rr_ratio:.2f}, "
                    f"consensus={consensus_type}"
                )
                return None
            
            # ====== SIGNAL PASSED ALL FILTERS ======
            
            # Mark signal generated
            self._mark_signal_generated(symbol)
            
            # Clean direction (remove Direction. prefix)
            direction = decision.action
            if hasattr(direction, 'value'):
                direction = direction.value
            direction = str(direction).replace("Direction.", "").replace("SignalDirection.", "")
            
            # Clean strategy votes
            formatted_votes = {}
            for strategy, vote in decision.strategy_votes.items():
                vote_str = str(vote)
                if hasattr(vote, 'value'):
                    vote_str = vote.value
                vote_str = vote_str.replace("Direction.", "").replace("SignalDirection.", "")
                formatted_votes[strategy] = vote_str
            
            # Get regime and consensus as strings
            market_regime = decision.market_regime.value if hasattr(decision.market_regime, 'value') else str(decision.market_regime)
            consensus_type = decision.consensus_type.value if hasattr(decision.consensus_type, 'value') else str(decision.consensus_type)
            
            # Create signal
            signal = BrainTradeSignal(
                id=f"{symbol}_{int(datetime.utcnow().timestamp())}",
                symbol=symbol,
                direction=direction,
                score=decision.final_score,
                confidence=decision.final_confidence,
                entry_price=decision.entry_price,
                stop_loss=decision.stop_loss,
                take_profit=decision.take_profit,
                strategy_name="DecisionBrain",
                trading_mode=self.trading_mode,
                timeframe="multi",
                reasoning=decision.reasoning,
                market_regime=market_regime,
                consensus_type=consensus_type,
                had_conflict=decision.had_conflict,
                strategy_votes=formatted_votes,
                deciding_factors=getattr(decision, 'deciding_factors', []),
                risk_warnings=decision.risk_warnings,
                risk_percent=decision.risk_percent,
                risk_reward_ratio=rr_ratio,
                position_size_modifier=getattr(decision, 'position_size_modifier', 1.0),
                modules_data={
                    "brain_decision": {
                        "market_regime": market_regime,
                        "consensus_type": consensus_type,
                        "strategy_votes": formatted_votes,
                        "had_conflict": decision.had_conflict,
                        "risk_warnings": decision.risk_warnings
                    }
                }
            )
            
            self._filter_stats["passed"] += 1
            
            logger.info(
                f"✅ [{symbol}] SIGNAL: {direction} | "
                f"Score: {signal.score:+.0f} | Conf: {signal.confidence:.0%} | "
                f"R:R: {rr_ratio:.2f} | Regime: {market_regime} | "
                f"Consensus: {consensus_type}"
            )
            
            # Log votes
            votes_str = " | ".join([f"{k.replace('Strategy','')}: {v}" for k, v in formatted_votes.items()])
            logger.info(f"🗳️ [{symbol}] Votes: {votes_str}")
            
            activity_logger.signal(symbol, direction, signal.score)
            
            return signal
            
        except Exception as e:
            logger.error(f"❌ [{symbol}] Brain signal error: {e}")
            import traceback
            traceback.print_exc()
            activity_logger.error(f"Brain analysis failed: {str(e)}")
            return None
    
    def _mark_signal_generated(self, symbol: str):
        """Отметить генерацию сигнала"""
        self._last_signal_time[symbol] = datetime.utcnow()
        self._signals_this_hour += 1
        self._signals_per_symbol_today[symbol] = self._signals_per_symbol_today.get(symbol, 0) + 1
    
    # ==================== LEGACY METHODS ====================
    
    async def generate_signal(
        self,
        symbol: str,
        trading_mode: TradingMode = TradingMode.SWING,
        trigger_event: Optional[TriggerEvent] = None
    ) -> Optional[LegacyTradeSignal]:
        """Legacy method - kept for compatibility"""
        self._init_modules()
        
        if not self.bybit or not self.aggregator:
            logger.warning("Modules not initialized, using Brain instead")
            brain_signal = await self.generate_signal_via_brain(symbol, trading_mode)
            return self._convert_brain_to_legacy(brain_signal) if brain_signal else None
        
        # Original implementation for legacy support
        try:
            from app.services.activity_logger import activity_logger
            
            is_urgent = trigger_event is not None
            thresholds = self.THRESHOLDS.get(trading_mode, self.THRESHOLDS[TradingMode.SWING])
            
            activity_logger.analyzing(symbol, f"Mode: {trading_mode.value}")
            
            result = await self.aggregator.analyze(symbol)
            
            if not result:
                return None
            
            total_score = result.get("total_score", 0)
            confidence = result.get("confidence", 0.5)
            
            min_score = thresholds["min_score"]
            min_confidence = thresholds["min_confidence"]
            
            if is_urgent:
                min_score = max(20, min_score - self.URGENT_THRESHOLD_REDUCTION)
            
            if abs(total_score) < min_score or confidence < min_confidence:
                return None
            
            direction = Direction.LONG if total_score > 0 else Direction.SHORT
            
            current_price = await self._get_current_price(symbol)
            if not current_price:
                return None
            
            stop_loss, take_profit = self._calculate_levels(
                current_price, direction, thresholds
            )
            
            strength = self._determine_signal_strength(abs(total_score), confidence)
            
            signal = LegacyTradeSignal(
                symbol=symbol,
                direction=direction,
                score=total_score,
                confidence=confidence,
                strength=strength,
                entry_price=current_price,
                stop_loss=stop_loss,
                take_profit=take_profit,
                risk_percent=thresholds.get("risk_percent", 1.5),
                risk_reward_ratio=abs(take_profit - current_price) / abs(current_price - stop_loss) if stop_loss else 2.0,
                trading_mode=trading_mode,
                trigger_type=TriggerType.EVENT if is_urgent else TriggerType.SCHEDULED,
                ai_reasoning=result.get("ai_analysis", {}).get("reasoning", ""),
                is_urgent=is_urgent,
                modules_data=result,
                expires_at=datetime.utcnow() + timedelta(minutes=thresholds["expiry_minutes"])
            )
            
            return signal
            
        except Exception as e:
            logger.error(f"Signal generation error for {symbol}: {e}")
            return None
    
    def _convert_brain_to_legacy(self, brain_signal: BrainTradeSignal) -> Optional[LegacyTradeSignal]:
        """Convert Brain signal to Legacy format"""
        if not brain_signal:
            return None
        
        direction = Direction.LONG if brain_signal.direction == "LONG" else Direction.SHORT
        
        if abs(brain_signal.score) >= 70:
            strength = SignalStrength.STRONG
        elif abs(brain_signal.score) >= 50:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK
        
        return LegacyTradeSignal(
            symbol=brain_signal.symbol,
            direction=direction,
            score=brain_signal.score,
            confidence=brain_signal.confidence,
            strength=strength,
            entry_price=brain_signal.entry_price,
            stop_loss=brain_signal.stop_loss,
            take_profit=brain_signal.take_profit,
            risk_percent=brain_signal.risk_percent,
            risk_reward_ratio=brain_signal.risk_reward_ratio,
            trading_mode=TradingMode.SWING,
            trigger_type=TriggerType.SCHEDULED,
            ai_reasoning=brain_signal.reasoning,
            is_urgent=False,
            modules_data=brain_signal.modules_data,
            expires_at=datetime.utcnow() + timedelta(minutes=240)
        )
    
    async def _get_current_price(self, symbol: str) -> Optional[float]:
        """Get current price"""
        try:
            if self.bybit:
                ticker = await self.bybit.get_ticker(symbol)
                if ticker:
                    return float(ticker.get("price", 0))
        except Exception as e:
            logger.error(f"Price fetch error for {symbol}: {e}")
        return None
    
    def _calculate_levels(
        self,
        current_price: float,
        direction: Direction,
        thresholds: Dict
    ) -> Tuple[float, float]:
        """Calculate SL/TP levels"""
        sl_percent = thresholds["stop_loss_percent"] / 100
        tp_multiplier = thresholds["take_profit_multiplier"]
        
        if direction == Direction.LONG:
            stop_loss = current_price * (1 - sl_percent)
            take_profit = current_price * (1 + sl_percent * tp_multiplier)
        else:
            stop_loss = current_price * (1 + sl_percent)
            take_profit = current_price * (1 - sl_percent * tp_multiplier)
        
        return stop_loss, take_profit
    
    def _determine_signal_strength(self, score: float, confidence: float) -> SignalStrength:
        """Determine signal strength"""
        combined = (score / 100) * 0.6 + confidence * 0.4
        
        if combined >= 0.7:
            return SignalStrength.STRONG
        elif combined >= 0.5:
            return SignalStrength.MODERATE
        else:
            return SignalStrength.WEAK
    
    # ==================== UTILITY METHODS ====================
    
    def get_filter_stats(self) -> Dict:
        """Получить статистику фильтрации"""
        return self._filter_stats.copy()
    
    def reset_filter_stats(self):
        """Сбросить статистику"""
        for key in self._filter_stats:
            self._filter_stats[key] = 0
    
    def get_cooldown_status(self, symbol: str) -> Dict:
        """Получить статус cooldown"""
        last_time = self._last_signal_time.get(symbol)
        last_regime = self._last_regime.get(symbol, "uncertain")
        cooldown_seconds = self._get_cooldown_seconds(last_regime)
        
        if last_time is None:
            return {
                "can_generate": True,
                "cooldown_seconds": cooldown_seconds,
                "remaining_seconds": 0,
                "regime": last_regime
            }
        
        elapsed = (datetime.utcnow() - last_time).total_seconds()
        remaining = max(0, cooldown_seconds - elapsed)
        
        return {
            "can_generate": remaining == 0,
            "cooldown_seconds": cooldown_seconds,
            "remaining_seconds": int(remaining),
            "regime": last_regime,
            "last_signal": last_time.isoformat()
        }
    
    async def generate_signals_batch(
        self,
        symbols: List[str],
        delay_between: float = 2.0
    ) -> List[BrainTradeSignal]:
        """Генерация сигналов для нескольких символов"""
        signals = []
        
        for symbol in symbols:
            signal = await self.generate_signal_via_brain(symbol)
            if signal:
                signals.append(signal)
            
            if delay_between > 0:
                await asyncio.sleep(delay_between)
        
        logger.info(
            f"📊 Batch complete: {len(signals)}/{len(symbols)} signals | "
            f"Stats: {self.get_filter_stats()}"
        )
        
        return signals


# Global instance
signal_generator = SignalGenerator()


def get_brain_signal_generator() -> Optional[SignalGenerator]:
    """Get signal generator"""
    global signal_generator
    return signal_generator


def init_brain_signal_generator(bybit_provider, cryptocompare_key: str):
    """Initialize signal generator"""
    global signal_generator
    signal_generator = SignalGenerator(bybit_provider, cryptocompare_key)
    logger.info("🧠 Signal Generator initialized")
    return signal_generator
