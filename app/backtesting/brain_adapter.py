"""
Brain Adapter - адаптер для подключения Decision Brain к историческим данным

Импортирует РЕАЛЬНЫЙ код бота, но подставляет исторические данные.
НЕ ИЗМЕНЯЕТ существующий код бота!
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum

from .data_mocker import HistoricalDataProvider, MockedModuleData, BacktestDataProvider

logger = logging.getLogger(__name__)


@dataclass
class BrainSignal:
    """Сигнал от полноценного мозга бота"""
    direction: str          # LONG / SHORT / NEUTRAL
    score: float            # -100 to +100
    confidence: float       # 0 to 1
    entry_price: float
    stop_loss: float
    take_profit: float
    
    # Детали для анализа
    market_regime: str = ""
    consensus_type: str = ""
    strategies_voted: Dict[str, str] = field(default_factory=dict)
    technical_score: float = 0.0
    reasons: List[str] = field(default_factory=list)
    
    # Расширенные данные
    indicators: Dict[str, float] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "direction": self.direction,
            "score": self.score,
            "confidence": self.confidence,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "market_regime": self.market_regime,
            "consensus_type": self.consensus_type,
            "strategies_voted": self.strategies_voted,
            "technical_score": self.technical_score,
            "reasons": self.reasons,
            "indicators": self.indicators
        }


class BrainAdapter:
    """
    Адаптер для запуска реальной логики бота на исторических данных.
    
    Использует:
    - TechnicalModule для технического анализа
    - MarketRegimeDetector для определения режима рынка
    - ConsensusEngine для голосования стратегий
    - 5 торговых стратегий
    
    ЖЁСТКИЕ ФИЛЬТРЫ для предотвращения овертрейдинга:
    - Минимум 3 из 5 стратегий должны согласиться
    - Cooldown между сделками (минимум N свечей)
    - Фильтр по режиму рынка (не торгуем в опасных режимах)
    - Фильтр по волатильности (ATR)
    - Фильтр подтверждения тренда (EMA200)
    """
    
    def __init__(
        self, 
        data_provider: HistoricalDataProvider,
        symbol: str,
        min_score: int = 30,
        min_consensus_votes: int = 3,
        min_confidence: float = 0.4,
        cooldown_candles: int = 4,
        sl_atr_multiplier: float = 1.5,
        tp_atr_multiplier: float = 3.0,
        use_real_modules: bool = True,
        # Скальпинг параметры (процентные SL/TP)
        scalping_mode: bool = False,
        sl_percent: float = 0.75,
        tp_percent: float = 1.5,
        min_atr_percent: float = 0.1,
        max_atr_percent: float = 2.0
    ):
        """
        Args:
            data_provider: Провайдер исторических данных
            symbol: Символ для торговли
            min_score: Минимальный score для сигнала (по умолчанию 30)
            min_consensus_votes: Минимум голосов для консенсуса (по умолчанию 3)
            min_confidence: Минимальная уверенность (по умолчанию 0.4)
            cooldown_candles: Минимум свечей между сделками (по умолчанию 4)
            sl_atr_multiplier: Множитель ATR для Stop Loss (по умолчанию 1.5)
            tp_atr_multiplier: Множитель ATR для Take Profit (по умолчанию 3.0)
            use_real_modules: Использовать реальные модули или fallback
            scalping_mode: Режим скальпинга (процентные SL/TP вместо ATR)
            sl_percent: Stop Loss в процентах для скальпинга (по умолчанию 0.75%)
            tp_percent: Take Profit в процентах для скальпинга (по умолчанию 1.5%)
            min_atr_percent: Минимальная волатильность ATR% (по умолчанию 0.1%)
            max_atr_percent: Максимальная волатильность ATR% (по умолчанию 2.0%)
        """
        self.data_provider = data_provider
        self.symbol = symbol.upper()
        self.min_score = min_score
        self.min_consensus_votes = min_consensus_votes
        self.min_confidence = min_confidence
        self.cooldown_candles = cooldown_candles
        self.sl_atr_multiplier = sl_atr_multiplier
        self.tp_atr_multiplier = tp_atr_multiplier
        self.use_real_modules = use_real_modules
        
        # Скальпинг параметры
        self.scalping_mode = scalping_mode
        self.sl_percent = sl_percent
        self.tp_percent = tp_percent
        self.min_atr_percent = min_atr_percent
        self.max_atr_percent = max_atr_percent
        
        # Трекинг для cooldown
        self.last_signal_index = -100
        
        # Опасные режимы рынка
        # По результатам бэктестов:
        # - ranging: +10% PnL ✅
        # - uptrend: +22% PnL ✅
        # - downtrend: +0.85% PnL ✅
        # - strong_uptrend: -34% PnL ❌ (покупаем на вершинах!)
        # - strong_downtrend: -42% PnL ❌ (продаём на дне!)
        self.forbidden_regimes = [
            "choppy",           # Пилообразный рынок - убыточно
            "manipulation",     # Манипуляции - опасно
            "high_volatility",  # Слишком волатильно
            "strong_uptrend",   # -34% PnL! Покупаем на вершинах
            "strong_downtrend"  # -42% PnL! Продаём на дне
            # Торгуем только: uptrend, downtrend, ranging
        ]
        
        # Инициализируем компоненты
        self._technical_module = None
        self._regime_detector = None
        self._consensus_engine = None
        self._strategies = None
        
        # Мокнутые данные
        self._mocked_data = MockedModuleData()
        
        # Расширенная статистика
        self.stats = {
            "total_analyses": 0,
            "signals_generated": 0,
            "module_errors": 0,
            "fallback_used": 0,
            # Статистика фильтров
            "filtered_by_cooldown": 0,
            "filtered_by_regime": 0,
            "filtered_by_consensus": 0,
            "filtered_by_score": 0,
            "filtered_by_trend": 0,
            "filtered_by_volatility": 0,
            "filtered_by_confidence": 0
        }
        
        logger.info(
            f"BrainAdapter initialized for {symbol} | "
            f"min_score={min_score}, min_consensus={min_consensus_votes}, "
            f"cooldown={cooldown_candles}, use_real={use_real_modules}"
        )
    
    async def _init_modules(self):
        """Ленивая инициализация модулей"""
        if self._technical_module is not None:
            return
        
        if self.use_real_modules:
            try:
                # Импортируем РЕАЛЬНЫЕ модули бота
                from app.modules.technical import TechnicalModule
                from app.brain.market_regime import MarketRegimeDetector
                from app.brain.consensus_engine import ConsensusEngine
                
                # Технический модуль с нашим провайдером данных
                self._technical_module = TechnicalModule(data_provider=self.data_provider)
                self._regime_detector = MarketRegimeDetector()
                self._consensus_engine = ConsensusEngine()
                
                logger.info("✅ Real modules loaded successfully")
                
            except ImportError as e:
                logger.warning(f"⚠️ Could not import real modules: {e}. Using fallback.")
                self.use_real_modules = False
        
        if not self.use_real_modules:
            self._technical_module = None
            self._regime_detector = None
            self._consensus_engine = None
    
    async def _init_strategies(self):
        """Ленивая инициализация стратегий"""
        if self._strategies is not None:
            return
        
        if self.use_real_modules:
            try:
                from app.trading.strategies.scalping import ScalpingStrategy
                from app.trading.strategies.swing import SwingStrategy
                from app.trading.strategies.hold import HoldStrategy
                from app.trading.strategies.smart_money import SmartMoneyStrategy
                from app.trading.strategies.divergence import DivergenceStrategy
                
                self._strategies = [
                    ScalpingStrategy(),
                    SwingStrategy(),
                    HoldStrategy(),
                    SmartMoneyStrategy(),
                    DivergenceStrategy()
                ]
                
                logger.info(f"✅ {len(self._strategies)} strategies loaded")
                
            except ImportError as e:
                logger.warning(f"⚠️ Could not import strategies: {e}")
                self._strategies = []
        else:
            self._strategies = []
    
    async def analyze(self, timestamp: Optional[datetime] = None, current_index: int = 0) -> Optional[BrainSignal]:
        """
        Полный анализ как в реальном боте с ЖЁСТКИМИ ФИЛЬТРАМИ.
        
        Фильтры:
        1. Cooldown между сделками
        2. Режим рынка (не торгуем в опасных)
        3. Консенсус стратегий (минимум N голосов)
        4. Технический score (минимальный порог)
        5. Подтверждение тренда (EMA200)
        6. Волатильность (ATR в пределах нормы)
        
        Args:
            timestamp: Временная метка для логирования
            current_index: Текущий индекс свечи (для cooldown)
            
        Returns:
            BrainSignal или None если нет сигнала
        """
        self.stats["total_analyses"] += 1
        reasons = []
        
        # ═══════════════════════════════════════════════════════════════════
        # ФИЛЬТР 1: Cooldown между сделками
        # ═══════════════════════════════════════════════════════════════════
        if current_index > 0 and current_index - self.last_signal_index < self.cooldown_candles:
            self.stats["filtered_by_cooldown"] += 1
            return None
        
        await self._init_modules()
        await self._init_strategies()
        
        # Получаем исторические данные
        ohlcv = self.data_provider.get_ohlcv(self.symbol, self.data_provider.interval, limit=200)
        
        if not ohlcv["closes"] or len(ohlcv["closes"]) < 50:
            reasons.append("❌ Недостаточно данных")
            return None
        
        current_price = ohlcv["closes"][-1]
        closes = ohlcv["closes"]
        highs = ohlcv["highs"]
        lows = ohlcv["lows"]
        
        # Предварительные расчёты
        atr = self._calc_atr(highs, lows, closes)
        atr_percent = (atr / current_price) * 100 if current_price > 0 else 0
        ema_50 = self._calc_ema(closes, 50)
        ema_200 = self._calc_ema(closes, 200) if len(closes) >= 200 else ema_50
        adx = self._calc_adx(highs, lows, closes, 14)
        
        # ═══════════════════════════════════════════════════════════════════
        # ФИЛЬТР 2: Режим рынка
        # ═══════════════════════════════════════════════════════════════════
        market_regime = self._detect_regime_strict(ohlcv, adx, atr_percent)
        
        if market_regime in self.forbidden_regimes:
            self.stats["filtered_by_regime"] += 1
            reasons.append(f"❌ Опасный режим: {market_regime}")
            return None
        
        reasons.append(f"✅ Режим: {market_regime}")
        
        # ═══════════════════════════════════════════════════════════════════
        # ФИЛЬТР 3: Волатильность (ATR)
        # ═══════════════════════════════════════════════════════════════════
        if atr_percent > self.max_atr_percent:
            self.stats["filtered_by_volatility"] += 1
            reasons.append(f"❌ Высокая волатильность: ATR={atr_percent:.1f}% > {self.max_atr_percent}%")
            return None
        
        if atr_percent < self.min_atr_percent:
            self.stats["filtered_by_volatility"] += 1
            reasons.append(f"❌ Низкая волатильность: ATR={atr_percent:.1f}% < {self.min_atr_percent}%")
            return None
        
        reasons.append(f"✅ ATR: {atr_percent:.2f}%")
        
        # Технический анализ
        tech_result = await self._run_technical_analysis(ohlcv)
        technical_score = tech_result.get("score", 0)
        tech_data = tech_result.get("data", {})
        
        # Голосование стратегий
        strategy_votes, consensus_type, consensus_direction = await self._collect_strategy_votes(
            ohlcv, current_price, tech_result, market_regime
        )
        
        # Подсчёт голосов
        long_votes = sum(1 for v in strategy_votes.values() if v == "LONG")
        short_votes = sum(1 for v in strategy_votes.values() if v == "SHORT")
        
        # ═══════════════════════════════════════════════════════════════════
        # ФИЛЬТР 4: Консенсус стратегий
        # ═══════════════════════════════════════════════════════════════════
        if long_votes >= self.min_consensus_votes:
            final_direction = "LONG"
            consensus_strength = long_votes / 5
        elif short_votes >= self.min_consensus_votes:
            final_direction = "SHORT"
            consensus_strength = short_votes / 5
        else:
            self.stats["filtered_by_consensus"] += 1
            reasons.append(f"❌ Слабый консенсус: LONG={long_votes}, SHORT={short_votes}, нужно {self.min_consensus_votes}")
            return None
        
        direction_votes = long_votes if final_direction == "LONG" else short_votes
        reasons.append(f"✅ Консенсус {direction_votes}/5 стратегий для {final_direction}")
        
        # ═══════════════════════════════════════════════════════════════════
        # ФИЛЬТР 5: Технический score
        # ═══════════════════════════════════════════════════════════════════
        if final_direction == "LONG" and technical_score < self.min_score:
            self.stats["filtered_by_score"] += 1
            reasons.append(f"❌ Score слишком низкий для LONG: {technical_score:.0f} < {self.min_score}")
            return None
        
        if final_direction == "SHORT" and technical_score > -self.min_score:
            self.stats["filtered_by_score"] += 1
            reasons.append(f"❌ Score слишком высокий для SHORT: {technical_score:.0f} > -{self.min_score}")
            return None
        
        reasons.append(f"✅ Score: {technical_score:.0f}")
        
        # ═══════════════════════════════════════════════════════════════════
        # ФИЛЬТР 6: Подтверждение тренда (EMA200)
        # ═══════════════════════════════════════════════════════════════════
        trend_confirmed = True
        
        if final_direction == "LONG" and current_price < ema_200:
            # LONG против глобального тренда - нужно больше подтверждений
            if direction_votes < 4:
                self.stats["filtered_by_trend"] += 1
                reasons.append(f"❌ LONG против тренда (цена < EMA200) без сильного консенсуса (нужно 4 голоса, есть {direction_votes})")
                return None
            reasons.append(f"⚠️ LONG против тренда, но сильный консенсус ({direction_votes}/5)")
            trend_confirmed = False
        
        if final_direction == "SHORT" and current_price > ema_200:
            # SHORT против глобального тренда - нужно больше подтверждений
            if direction_votes < 4:
                self.stats["filtered_by_trend"] += 1
                reasons.append(f"❌ SHORT против тренда (цена > EMA200) без сильного консенсуса (нужно 4 голоса, есть {direction_votes})")
                return None
            reasons.append(f"⚠️ SHORT против тренда, но сильный консенсус ({direction_votes}/5)")
            trend_confirmed = False
        
        if trend_confirmed:
            reasons.append(f"✅ Тренд подтверждён (EMA200)")
        
        # ═══════════════════════════════════════════════════════════════════
        # ВСЕ ФИЛЬТРЫ ПРОЙДЕНЫ - ГЕНЕРИРУЕМ СИГНАЛ
        # ═══════════════════════════════════════════════════════════════════
        
        # Расчёт SL/TP
        if self.scalping_mode:
            # Скальпинг режим - процентные SL/TP
            if final_direction == "LONG":
                stop_loss = current_price * (1 - self.sl_percent / 100)
                take_profit = current_price * (1 + self.tp_percent / 100)
            else:
                stop_loss = current_price * (1 + self.sl_percent / 100)
                take_profit = current_price * (1 - self.tp_percent / 100)
            reasons.append(f"SL/TP: {self.sl_percent}% / {self.tp_percent}% (скальпинг)")
        else:
            # Стандартный режим - ATR-based SL/TP
            if final_direction == "LONG":
                stop_loss = current_price - (atr * self.sl_atr_multiplier)
                take_profit = current_price + (atr * self.tp_atr_multiplier)
            else:
                stop_loss = current_price + (atr * self.sl_atr_multiplier)
                take_profit = current_price - (atr * self.tp_atr_multiplier)
        
        # Рассчитываем confidence
        confidence = consensus_strength * min(abs(technical_score) / 100, 1.0)
        
        # ═══════════════════════════════════════════════════════════════════
        # ФИЛЬТР 7: Минимальная confidence
        # ═══════════════════════════════════════════════════════════════════
        if confidence < self.min_confidence:
            self.stats["filtered_by_confidence"] += 1
            reasons.append(f"❌ Низкая уверенность: {confidence:.2f} < {self.min_confidence}")
            return None
        
        # Обновляем cooldown
        if current_index > 0:
            self.last_signal_index = current_index
        
        self.stats["signals_generated"] += 1
        
        # Добавляем vote details
        vote_summary = {k: v for k, v in strategy_votes.items() if v != "NEUTRAL"}
        reasons.append(f"Голоса: {vote_summary}")
        
        return BrainSignal(
            direction=final_direction,
            score=technical_score,
            confidence=confidence,
            entry_price=current_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            market_regime=market_regime,
            consensus_type=f"strong_{direction_votes}_of_5",
            strategies_voted=strategy_votes,
            technical_score=technical_score,
            reasons=reasons,
            indicators={
                "rsi": tech_data.get("rsi_14", tech_data.get("rsi", 50)),
                "ema_21": tech_data.get("ema_21", tech_data.get("ema_short", current_price)),
                "ema_50": ema_50,
                "ema_200": ema_200,
                "atr": atr,
                "atr_percent": atr_percent,
                "adx": adx
            }
        )
    
    async def _run_technical_analysis(self, ohlcv: Dict) -> Dict[str, Any]:
        """
        Запустить технический анализ
        
        Args:
            ohlcv: OHLCV данные
            
        Returns:
            Dict с результатами анализа
        """
        if self._technical_module is not None:
            try:
                # Пробуем использовать реальный TechnicalModule
                result = await self._technical_module.deep_analyze(self.symbol, trading_mode="SWING")
                
                # Конвертируем в стандартный формат
                if result and isinstance(result, dict):
                    return {
                        "score": result.get("score", 0),
                        "confidence": result.get("confidence", 0.5),
                        "signal_type": result.get("signal_type", "neutral"),
                        "data": result.get("data", {})
                    }
                    
            except Exception as e:
                self.stats["module_errors"] += 1
                logger.debug(f"TechnicalModule error: {e}")
        
        # Fallback анализ
        self.stats["fallback_used"] += 1
        return self._fallback_technical(ohlcv)
    
    def _fallback_technical(self, ohlcv: Dict) -> Dict[str, Any]:
        """
        Fallback технический анализ если реальный модуль недоступен
        
        Args:
            ohlcv: OHLCV данные
            
        Returns:
            Dict с базовым техническим анализом
        """
        closes = ohlcv["closes"]
        highs = ohlcv["highs"]
        lows = ohlcv["lows"]
        volumes = ohlcv["volumes"]
        
        if len(closes) < 50:
            return {"score": 0, "confidence": 0.3, "data": {}}
        
        current_price = closes[-1]
        
        # RSI
        rsi = self._calc_rsi(closes, 14)
        
        # EMAs
        ema_9 = self._calc_ema(closes, 9)
        ema_21 = self._calc_ema(closes, 21)
        ema_50 = self._calc_ema(closes, 50)
        ema_200 = self._calc_ema(closes, 200) if len(closes) >= 200 else ema_50
        
        # MACD
        macd_line, macd_signal, macd_hist = self._calc_macd(closes)
        
        # ATR
        atr = self._calc_atr(highs, lows, closes)
        atr_percent = (atr / current_price) * 100 if current_price else 0
        
        # ADX (упрощённый)
        adx = self._calc_adx(highs, lows, closes)
        
        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = self._calc_bollinger(closes)
        
        # Swing High/Low
        swing_high, swing_low = self._find_swing_points(highs, lows)
        
        # Рассчитываем score
        score = 0
        
        # RSI
        if rsi < 25:
            score += 30
        elif rsi < 35:
            score += 20
        elif rsi < 45:
            score += 10
        elif rsi > 75:
            score -= 30
        elif rsi > 65:
            score -= 20
        elif rsi > 55:
            score -= 10
        
        # EMA тренд
        if ema_9 > ema_21 > ema_50:
            score += 25
        elif ema_9 > ema_21:
            score += 15
        elif ema_9 < ema_21 < ema_50:
            score -= 25
        elif ema_9 < ema_21:
            score -= 15
        
        # Цена относительно EMAs
        if current_price > ema_21:
            score += 10
        else:
            score -= 10
        
        if current_price > ema_200:
            score += 5
        else:
            score -= 5
        
        # MACD
        if macd_hist > 0:
            score += 10 if macd_line > macd_signal else 5
        else:
            score -= 10 if macd_line < macd_signal else 5
        
        # Bollinger
        if current_price < bb_lower:
            score += 15  # Перепроданность
        elif current_price > bb_upper:
            score -= 15  # Перекупленность
        
        # Momentum
        if len(closes) > 10:
            momentum = (current_price - closes[-10]) / closes[-10] * 100
            if momentum > 3:
                score += 10
            elif momentum < -3:
                score -= 10
        
        # Volume
        if len(volumes) > 20:
            avg_volume = sum(volumes[-20:]) / 20
            current_volume = volumes[-1]
            volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1
            
            if volume_ratio > 1.5 and score > 0:
                score = int(score * 1.1)  # Усиливаем бычий сигнал
            elif volume_ratio > 1.5 and score < 0:
                score = int(score * 1.1)  # Усиливаем медвежий сигнал
        
        # Ограничиваем score
        score = max(-100, min(100, score))
        
        # Confidence
        confidence = 0.5
        if rsi < 20 or rsi > 80:
            confidence = 0.75
        elif rsi < 30 or rsi > 70:
            confidence = 0.65
        elif abs(score) > 60:
            confidence = 0.7
        
        signal_type = "bullish" if score > 0 else "bearish" if score < 0 else "neutral"
        
        return {
            "score": score,
            "confidence": confidence,
            "signal_type": signal_type,
            "data": {
                "current_price": current_price,
                "price": current_price,
                "rsi_14": rsi,
                "rsi": rsi,
                "ema_9": ema_9,
                "ema_21": ema_21,
                "ema_short": ema_21,
                "ema_50": ema_50,
                "ema_medium": ema_50,
                "ema_200": ema_200,
                "ema_long": ema_200,
                "macd_line": macd_line,
                "macd_signal": macd_signal,
                "macd_histogram": macd_hist,
                "atr": atr,
                "atr_percent": atr_percent,
                "adx": adx,
                "bb_upper": bb_upper,
                "bb_middle": bb_middle,
                "bb_lower": bb_lower,
                "swing_high": swing_high,
                "swing_low": swing_low,
                "trend": "bullish" if score > 20 else "bearish" if score < -20 else "neutral",
                "score": score
            }
        }
    
    async def _detect_market_regime(self, tech_result: Dict) -> str:
        """
        Определить режим рынка
        
        Args:
            tech_result: Результат технического анализа
            
        Returns:
            Строка с названием режима
        """
        if self._regime_detector is not None:
            try:
                regime = await self._regime_detector.detect(self.symbol, tech_result)
                if regime and hasattr(regime, 'primary_regime'):
                    regime_value = regime.primary_regime
                    if hasattr(regime_value, 'value'):
                        return regime_value.value
                    return str(regime_value)
            except Exception as e:
                logger.debug(f"MarketRegimeDetector error: {e}")
        
        # Fallback определение режима
        tech_data = tech_result.get("data", {})
        score = tech_result.get("score", 0)
        adx = tech_data.get("adx", 25)
        atr_percent = tech_data.get("atr_percent", 2)
        
        if adx > 40:
            if score > 30:
                return "strong_uptrend"
            elif score < -30:
                return "strong_downtrend"
        elif adx > 25:
            if score > 15:
                return "uptrend"
            elif score < -15:
                return "downtrend"
        
        if atr_percent > 4:
            return "high_volatility"
        elif atr_percent < 1:
            return "low_volatility"
        
        if adx < 20:
            return "ranging"
        
        return "uncertain"
    
    def _detect_regime_strict(self, ohlcv: Dict, adx: float, atr_percent: float) -> str:
        """
        Определение режима рынка с ЖЁСТКИМИ критериями.
        Используется для фильтрации опасных условий.
        
        Args:
            ohlcv: OHLCV данные
            adx: Значение ADX
            atr_percent: ATR в процентах от цены
            
        Returns:
            Строка с названием режима
        """
        closes = ohlcv["closes"]
        highs = ohlcv["highs"]
        lows = ohlcv["lows"]
        
        if len(closes) < 50:
            return "uncertain"
        
        # EMA для направления
        ema_20 = self._calc_ema(closes, 20)
        ema_50 = self._calc_ema(closes, 50)
        
        # Проверка на высокую волатильность
        if atr_percent > 4.5:
            return "high_volatility"
        
        # Проверка на choppy рынок (много разворотов)
        if adx < 20:
            # Считаем количество разворотов за последние 20 свечей
            recent_highs = highs[-20:]
            recent_lows = lows[-20:]
            reversals = 0
            
            for i in range(2, len(recent_highs)):
                # Swing high: предыдущий high выше соседних
                if recent_highs[i-1] > recent_highs[i-2] and recent_highs[i-1] > recent_highs[i]:
                    reversals += 1
                # Swing low: предыдущий low ниже соседних
                if recent_lows[i-1] < recent_lows[i-2] and recent_lows[i-1] < recent_lows[i]:
                    reversals += 1
            
            if reversals > 8:  # Много разворотов = choppy
                return "choppy"
            
            return "ranging"
        
        # Проверка на тренд
        if adx > 30:
            if ema_20 > ema_50:
                return "strong_uptrend"
            else:
                return "strong_downtrend"
        elif adx > 22:
            if ema_20 > ema_50:
                return "uptrend"
            else:
                return "downtrend"
        
        return "uncertain"
    
    async def _collect_strategy_votes(
        self, 
        ohlcv: Dict, 
        current_price: float,
        tech_result: Dict,
        market_regime: str
    ) -> Tuple[Dict[str, str], str, str]:
        """
        Собрать голоса от стратегий
        
        Args:
            ohlcv: OHLCV данные
            current_price: Текущая цена
            tech_result: Результат технического анализа
            market_regime: Режим рынка
            
        Returns:
            Tuple[strategy_votes, consensus_type, consensus_direction]
        """
        strategy_votes = {}
        
        if self._strategies:
            # Подготавливаем данные для стратегий
            market_data = self.data_provider.get_market_data(self.symbol)
            news_data = self._mocked_data.get_neutral_news()
            whale_data = self._mocked_data.get_neutral_whale()
            macro_data = self._mocked_data.get_neutral_macro()
            
            for strategy in self._strategies:
                try:
                    signal = await strategy.analyze(
                        symbol=self.symbol,
                        market_data=market_data,
                        technical_data=tech_result,
                        news_data=news_data,
                        whale_data=whale_data,
                        macro_data=macro_data
                    )
                    
                    if signal is not None:
                        direction = signal.direction
                        if hasattr(direction, 'value'):
                            direction = direction.value
                        strategy_votes[strategy.name] = str(direction)
                    else:
                        strategy_votes[strategy.name] = "NEUTRAL"
                        
                except Exception as e:
                    logger.debug(f"Strategy {strategy.name} error: {e}")
                    strategy_votes[strategy.name] = "NEUTRAL"
        
        # Если нет стратегий - используем улучшенный fallback с OHLCV данными
        if not strategy_votes:
            strategy_votes = self._improved_strategy_votes(ohlcv, current_price, tech_result)
        
        # Определяем консенсус
        long_votes = sum(1 for v in strategy_votes.values() if v == "LONG")
        short_votes = sum(1 for v in strategy_votes.values() if v == "SHORT")
        total_votes = len(strategy_votes)
        
        if long_votes >= 4:
            consensus_type = "strong_consensus"
            consensus_direction = "LONG"
        elif short_votes >= 4:
            consensus_type = "strong_consensus"
            consensus_direction = "SHORT"
        elif long_votes >= 3 and short_votes <= 1:
            consensus_type = "moderate_consensus"
            consensus_direction = "LONG"
        elif short_votes >= 3 and long_votes <= 1:
            consensus_type = "moderate_consensus"
            consensus_direction = "SHORT"
        elif long_votes >= 2 and short_votes >= 2:
            consensus_type = "conflict"
            consensus_direction = "NEUTRAL"
        elif long_votes > short_votes:
            consensus_type = "weak_consensus"
            consensus_direction = "LONG"
        elif short_votes > long_votes:
            consensus_type = "weak_consensus"
            consensus_direction = "SHORT"
        else:
            consensus_type = "no_signal"
            consensus_direction = "NEUTRAL"
        
        return strategy_votes, consensus_type, consensus_direction
    
    def _improved_strategy_votes(self, ohlcv: Dict, current_price: float, tech_result: Dict) -> Dict[str, str]:
        """
        УМНЫЕ СТРАТЕГИИ с учётом режима рынка
        
        Ключевой принцип:
        - В UPTREND: покупаем на откатах к EMA, не на вершинах!
        - В DOWNTREND: продаём на отскоках к EMA, не на дне!
        - В RANGING: торгуем от границ диапазона
        
        Args:
            ohlcv: OHLCV данные
            current_price: Текущая цена
            tech_result: Результат технического анализа
            
        Returns:
            Dict с голосами стратегий
        """
        closes = ohlcv["closes"]
        highs = ohlcv["highs"]
        lows = ohlcv["lows"]
        volumes = ohlcv["volumes"]
        
        # Рассчитываем показатели для определения режима
        atr = self._calc_atr(highs, lows, closes)
        atr_percent = (atr / closes[-1]) * 100 if closes[-1] > 0 else 0
        adx = self._calc_adx(highs, lows, closes, 14)
        
        # Определяем режим рынка
        regime = self._detect_regime_strict(ohlcv, adx, atr_percent)
        
        votes = {}
        
        # ═══════════════════════════════════════════════════════════════════
        # АДАПТИВНАЯ ЛОГИКА ВХОДА ПО РЕЖИМУ
        # ═══════════════════════════════════════════════════════════════════
        
        if regime in ["uptrend", "strong_uptrend"]:
            # В бычьем тренде - ТОЛЬКО покупки на откатах!
            votes["TrendEntry"] = self._entry_in_uptrend(closes, highs, lows, current_price)
            votes["Scalping"] = self._scalping_for_trend(closes, highs, lows, volumes, current_price, "LONG")
            votes["SmartMoney"] = self._smart_money_strategy(closes, highs, lows, volumes, current_price)
            votes["TrendFollowing"] = self._trend_following_strategy(closes, current_price)
            # В uptrend НЕ шортим - либо LONG, либо NEUTRAL
            swing_vote = self._swing_strategy(closes, highs, lows, volumes, current_price)
            votes["Swing"] = swing_vote if swing_vote == "LONG" else "NEUTRAL"
            
        elif regime in ["downtrend", "strong_downtrend"]:
            # В медвежьем тренде - ТОЛЬКО продажи на отскоках!
            votes["TrendEntry"] = self._entry_in_downtrend(closes, highs, lows, current_price)
            votes["Scalping"] = self._scalping_for_trend(closes, highs, lows, volumes, current_price, "SHORT")
            votes["SmartMoney"] = self._smart_money_strategy(closes, highs, lows, volumes, current_price)
            votes["TrendFollowing"] = self._trend_following_strategy(closes, current_price)
            # В downtrend НЕ лонгуем - либо SHORT, либо NEUTRAL
            swing_vote = self._swing_strategy(closes, highs, lows, volumes, current_price)
            votes["Swing"] = swing_vote if swing_vote == "SHORT" else "NEUTRAL"
            
        else:  # ranging, weak_uptrend, weak_downtrend
            # В боковике - торгуем от границ
            votes["RangeEntry"] = self._entry_in_ranging(closes, highs, lows, current_price)
            votes["Scalping"] = self._scalping_strategy(closes, highs, lows, volumes, current_price)
            votes["SmartMoney"] = self._smart_money_strategy(closes, highs, lows, volumes, current_price)
            votes["Divergence"] = self._divergence_strategy(closes, highs, lows, current_price)
            votes["Swing"] = "NEUTRAL"  # В боковике свинг не работает
        
        return votes
    
    # ═══════════════════════════════════════════════════════════════════════
    # НОВЫЕ МЕТОДЫ УМНОГО ВХОДА
    # ═══════════════════════════════════════════════════════════════════════
    
    def _entry_in_uptrend(self, closes: List[float], highs: List[float], 
                          lows: List[float], price: float) -> str:
        """
        Вход в БЫЧЬЕМ тренде - на ОТКАТЕ к EMA!
        
        НЕ покупаем на вершинах!
        Ждём откат к EMA21 или EMA50, затем покупаем на отскоке.
        """
        if len(closes) < 50:
            return "NEUTRAL"
        
        ema_21 = self._calc_ema(closes, 21)
        ema_50 = self._calc_ema(closes, 50)
        rsi = self._calc_rsi(closes, 14)
        
        # Подтверждаем uptrend (EMA21 > EMA50)
        if not (ema_21 > ema_50):
            return "NEUTRAL"
        
        # ═══════════════════════════════════════════════════════════════════
        # УСЛОВИЯ ВХОДА НА ОТКАТЕ
        # ═══════════════════════════════════════════════════════════════════
        
        # 1. Цена откатила к EMA21 (±1%)
        pullback_to_ema21 = ema_21 * 0.99 <= price <= ema_21 * 1.01
        
        # 2. Или цена откатила к EMA50 (±1.5%)
        pullback_to_ema50 = ema_50 * 0.985 <= price <= ema_50 * 1.015
        
        # 3. RSI НЕ перекуплен (не выше 60)
        rsi_not_overbought = rsi <= 60
        
        # 4. RSI показывает готовность к росту (выше 35)
        rsi_ready = rsi >= 35
        
        # 5. Текущая свеча зелёная (отскок начался)
        bounce_started = closes[-1] > closes[-2] if len(closes) >= 2 else False
        
        # 6. Цена не слишком далеко от EMA21 (не выше 3%)
        not_too_high = price <= ema_21 * 1.03
        
        # ВХОД: Откат + RSI ok + отскок начался
        signals = 0
        if pullback_to_ema21:
            signals += 2  # Откат к EMA21 - сильный сигнал
        if pullback_to_ema50:
            signals += 2  # Откат к EMA50 - сильный сигнал
        if rsi_not_overbought:
            signals += 1
        if rsi_ready:
            signals += 1
        if bounce_started:
            signals += 1
        if not_too_high:
            signals += 1
        
        # Порог снижен до 3 для большего количества сигналов
        if signals >= 3:
            return "LONG"
        
        return "NEUTRAL"
    
    def _entry_in_downtrend(self, closes: List[float], highs: List[float],
                            lows: List[float], price: float) -> str:
        """
        Вход в МЕДВЕЖЬЕМ тренде - на ОТСКОКЕ к EMA!
        
        НЕ продаём на дне!
        Ждём отскок к EMA21 или EMA50, затем продаём на отбое.
        """
        if len(closes) < 50:
            return "NEUTRAL"
        
        ema_21 = self._calc_ema(closes, 21)
        ema_50 = self._calc_ema(closes, 50)
        rsi = self._calc_rsi(closes, 14)
        
        # Подтверждаем downtrend (EMA21 < EMA50)
        if not (ema_21 < ema_50):
            return "NEUTRAL"
        
        # ═══════════════════════════════════════════════════════════════════
        # УСЛОВИЯ ВХОДА НА ОТСКОКЕ
        # ═══════════════════════════════════════════════════════════════════
        
        # 1. Цена отскочила к EMA21 (±1%)
        bounce_to_ema21 = ema_21 * 0.99 <= price <= ema_21 * 1.01
        
        # 2. Или цена отскочила к EMA50 (±1.5%)
        bounce_to_ema50 = ema_50 * 0.985 <= price <= ema_50 * 1.015
        
        # 3. RSI НЕ перепродан (не ниже 40)
        rsi_not_oversold = rsi >= 40
        
        # 4. RSI показывает готовность к падению (ниже 65)
        rsi_ready = rsi <= 65
        
        # 5. Текущая свеча красная (отбой начался)
        rejection_started = closes[-1] < closes[-2] if len(closes) >= 2 else False
        
        # 6. Цена не слишком далеко от EMA21 (не ниже 3%)
        not_too_low = price >= ema_21 * 0.97
        
        # ВХОД: Отскок + RSI ok + отбой начался
        signals = 0
        if bounce_to_ema21:
            signals += 2
        if bounce_to_ema50:
            signals += 2
        if rsi_not_oversold:
            signals += 1
        if rsi_ready:
            signals += 1
        if rejection_started:
            signals += 1
        if not_too_low:
            signals += 1
        
        # Порог снижен до 3 для большего количества сигналов
        if signals >= 3:
            return "SHORT"
        
        return "NEUTRAL"
    
    def _entry_in_ranging(self, closes: List[float], highs: List[float],
                          lows: List[float], price: float) -> str:
        """
        Вход в БОКОВИКЕ - от границ диапазона!
        
        Покупаем у поддержки (support), продаём у сопротивления (resistance).
        """
        if len(closes) < 30:
            return "NEUTRAL"
        
        # Определяем границы диапазона за последние 30 свечей
        resistance = max(highs[-30:])
        support = min(lows[-30:])
        range_size = resistance - support
        
        if range_size == 0:
            return "NEUTRAL"
        
        # Зоны входа - 20% от границ
        buy_zone = support + range_size * 0.20  # Нижние 20%
        sell_zone = resistance - range_size * 0.20  # Верхние 20%
        
        rsi = self._calc_rsi(closes, 14)
        
        # LONG: у нижней границы + RSI перепродан
        if price <= buy_zone:
            if rsi <= 40:
                return "LONG"
            # Или отскок начался
            if closes[-1] > closes[-2]:
                return "LONG"
        
        # SHORT: у верхней границы + RSI перекуплен
        if price >= sell_zone:
            if rsi >= 60:
                return "SHORT"
            # Или отбой начался
            if closes[-1] < closes[-2]:
                return "SHORT"
        
        return "NEUTRAL"
    
    def _scalping_for_trend(self, closes: List[float], highs: List[float],
                            lows: List[float], volumes: List[float], 
                            price: float, trend_direction: str) -> str:
        """
        Скальпинг адаптированный под тренд.
        В uptrend - ищем только LONG сигналы на откатах.
        В downtrend - ищем только SHORT сигналы на отскоках.
        """
        if len(closes) < 30:
            return "NEUTRAL"
        
        rsi_7 = self._calc_rsi(closes, 7)
        rsi_14 = self._calc_rsi(closes, 14)
        
        ema_9 = self._calc_ema(closes, 9)
        ema_21 = self._calc_ema(closes, 21)
        
        bb_upper, bb_middle, bb_lower = self._calc_bollinger(closes, 20, 2.0)
        
        if trend_direction == "LONG":
            # В uptrend - ищем перепроданность для входа в лонг
            signals = 0
            if rsi_7 <= 40:  # RSI упал (не нужно супер перепроданность)
                signals += 1
            if rsi_14 <= 50:
                signals += 1
            if price <= bb_middle:  # Цена у середины или ниже
                signals += 1
            if ema_9 > ema_21:  # Тренд всё ещё бычий
                signals += 1
            if closes[-1] > closes[-2]:  # Отскок начался
                signals += 1
            
            if signals >= 3:
                return "LONG"
                
        elif trend_direction == "SHORT":
            # В downtrend - ищем перекупленность для входа в шорт
            signals = 0
            if rsi_7 >= 60:  # RSI вырос
                signals += 1
            if rsi_14 >= 50:
                signals += 1
            if price >= bb_middle:
                signals += 1
            if ema_9 < ema_21:  # Тренд всё ещё медвежий
                signals += 1
            if closes[-1] < closes[-2]:  # Отбой начался
                signals += 1
            
            if signals >= 3:
                return "SHORT"
        
        return "NEUTRAL"
    
    def _scalping_strategy(self, closes: List[float], highs: List[float], 
                           lows: List[float], volumes: List[float], price: float) -> str:
        """
        Scalping - быстрые сделки на перепроданности/перекупленности
        Использует RSI, Bollinger Bands и EMA
        """
        if len(closes) < 30:
            return "NEUTRAL"
        
        rsi_7 = self._calc_rsi(closes, 7)  # Короткий RSI для скальпинга
        rsi_14 = self._calc_rsi(closes, 14)
        
        ema_9 = self._calc_ema(closes, 9)
        ema_21 = self._calc_ema(closes, 21)
        
        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = self._calc_bollinger(closes, 20, 2.0)
        
        # Условия LONG
        long_signals = 0
        if rsi_7 <= 35:  # Перепроданность
            long_signals += 1
        if rsi_14 <= 40:
            long_signals += 1
        if price <= bb_lower * 1.01:  # У нижней границы BB
            long_signals += 1
        if ema_9 > ema_21:  # Краткосрочный тренд вверх
            long_signals += 1
        if price > ema_21:  # Цена выше средней
            long_signals += 1
        
        # Условия SHORT
        short_signals = 0
        if rsi_7 >= 65:
            short_signals += 1
        if rsi_14 >= 60:
            short_signals += 1
        if price >= bb_upper * 0.99:
            short_signals += 1
        if ema_9 < ema_21:
            short_signals += 1
        if price < ema_21:
            short_signals += 1
        
        if long_signals >= 3:
            return "LONG"
        elif short_signals >= 3:
            return "SHORT"
        return "NEUTRAL"
    
    def _swing_strategy(self, closes: List[float], highs: List[float],
                        lows: List[float], volumes: List[float], price: float) -> str:
        """
        Swing - среднесрочные сделки по тренду
        Использует EMA, MACD, RSI и ADX
        """
        if len(closes) < 50:
            return "NEUTRAL"
        
        ema_21 = self._calc_ema(closes, 21)
        ema_50 = self._calc_ema(closes, 50)
        ema_200 = self._calc_ema(closes, 200) if len(closes) >= 200 else ema_50
        
        macd, signal, histogram = self._calc_macd(closes)
        rsi = self._calc_rsi(closes, 14)
        adx = self._calc_adx(highs, lows, closes, 14)
        
        # Сильный тренд + подтверждение
        long_signals = 0
        if price > ema_200:  # Бычий рынок
            long_signals += 1
        if ema_21 > ema_50:  # Бычий тренд
            long_signals += 1
        if histogram > 0:  # MACD бычий
            long_signals += 1
        if 35 <= rsi <= 65:  # RSI в здоровой зоне
            long_signals += 1
        if adx > 20:  # Есть тренд
            long_signals += 1
        
        short_signals = 0
        if price < ema_200:
            short_signals += 1
        if ema_21 < ema_50:
            short_signals += 1
        if histogram < 0:
            short_signals += 1
        if 35 <= rsi <= 65:
            short_signals += 1
        if adx > 20:
            short_signals += 1
        
        if long_signals >= 4:
            return "LONG"
        elif short_signals >= 4:
            return "SHORT"
        return "NEUTRAL"
    
    def _smart_money_strategy(self, closes: List[float], highs: List[float],
                              lows: List[float], volumes: List[float], price: float) -> str:
        """
        Smart Money - ищем зоны накопления/распределения
        Использует Premium/Discount zones и Volume
        """
        if len(closes) < 30:
            return "NEUTRAL"
        
        # Ищем уровни поддержки/сопротивления за последние 20 свечей
        recent_high = max(highs[-20:])
        recent_low = min(lows[-20:])
        range_size = recent_high - recent_low
        
        if range_size == 0:
            return "NEUTRAL"
        
        # Premium/Discount zones
        midpoint = (recent_high + recent_low) / 2
        discount_zone = recent_low + range_size * 0.3  # Нижние 30%
        premium_zone = recent_high - range_size * 0.3  # Верхние 30%
        
        # Объём
        avg_volume = sum(volumes[-20:]) / 20
        current_volume = volumes[-1] if volumes else 0
        volume_spike = current_volume > avg_volume * 1.3
        
        # EMA для контекста
        ema_50 = self._calc_ema(closes, 50)
        
        # LONG: цена в зоне дисконта + (тренд вверх или объём)
        if price <= discount_zone:
            if price > ema_50:
                return "LONG"
            if volume_spike:
                return "LONG"
        
        # SHORT: цена в премиум зоне + (тренд вниз или объём)
        if price >= premium_zone:
            if price < ema_50:
                return "SHORT"
            if volume_spike:
                return "SHORT"
        
        return "NEUTRAL"
    
    def _divergence_strategy(self, closes: List[float], highs: List[float],
                             lows: List[float], price: float) -> str:
        """
        Divergence - ищем расхождения цены и RSI
        """
        if len(closes) < 30:
            return "NEUTRAL"
        
        # Рассчитываем RSI за последние 20 свечей
        rsi_values = []
        for i in range(max(14, len(closes)-20), len(closes)):
            rsi_values.append(self._calc_rsi(closes[:i+1], 14))
        
        if len(rsi_values) < 10:
            return "NEUTRAL"
        
        price_values = closes[-len(rsi_values):]
        current_rsi = rsi_values[-1]
        
        # Бычья дивергенция: цена делает новый лоу, RSI - нет
        price_making_lower_low = price_values[-1] <= min(price_values[:-3])
        rsi_higher_than_previous_low = current_rsi > min(rsi_values[:-3])
        
        if price_making_lower_low and rsi_higher_than_previous_low and current_rsi < 45:
            return "LONG"
        
        # Медвежья дивергенция: цена делает новый хай, RSI - нет
        price_making_higher_high = price_values[-1] >= max(price_values[:-3])
        rsi_lower_than_previous_high = current_rsi < max(rsi_values[:-3])
        
        if price_making_higher_high and rsi_lower_than_previous_high and current_rsi > 55:
            return "SHORT"
        
        return "NEUTRAL"
    
    def _trend_following_strategy(self, closes: List[float], price: float) -> str:
        """
        Trend Following - следуем за трендом (заменяет Hold)
        Использует стек EMA для определения сильного тренда
        """
        if len(closes) < 100:
            return "NEUTRAL"
        
        ema_20 = self._calc_ema(closes, 20)
        ema_50 = self._calc_ema(closes, 50)
        ema_100 = self._calc_ema(closes, 100)
        ema_200 = self._calc_ema(closes, 200) if len(closes) >= 200 else ema_100
        
        # Все EMA выстроены бычьи (Golden Cross setup)
        if ema_20 > ema_50 > ema_100:
            if price > ema_20:  # Цена выше всех EMA
                return "LONG"
        
        # Все EMA выстроены медвежьи (Death Cross setup)
        if ema_20 < ema_50 < ema_100:
            if price < ema_20:
                return "SHORT"
        
        return "NEUTRAL"
    
    def _calc_bollinger(self, closes: List[float], period: int = 20, std_mult: float = 2.0) -> Tuple[float, float, float]:
        """Bollinger Bands"""
        if len(closes) < period:
            return closes[-1], closes[-1], closes[-1]
        
        sma = sum(closes[-period:]) / period
        variance = sum((x - sma) ** 2 for x in closes[-period:]) / period
        std = variance ** 0.5
        
        return sma + std * std_mult, sma, sma - std * std_mult
    
    # Сохраняем старый метод для обратной совместимости
    def _fallback_strategy_votes(self, tech_result: Dict) -> Dict[str, str]:
        """
        Старый fallback (deprecated) - используйте _improved_strategy_votes
        """
        score = tech_result.get("score", 0)
        tech_data = tech_result.get("data", {})
        
        rsi = tech_data.get("rsi_14", tech_data.get("rsi", 50))
        ema_21 = tech_data.get("ema_21", tech_data.get("ema_short", 0))
        ema_50 = tech_data.get("ema_50", tech_data.get("ema_medium", 0))
        
        votes = {}
        
        if rsi < 35:
            votes["Scalping"] = "LONG"
        elif rsi > 65:
            votes["Scalping"] = "SHORT"
        else:
            votes["Scalping"] = "NEUTRAL"
        
        if ema_21 > ema_50 and score > 15:
            votes["Swing"] = "LONG"
        elif ema_21 < ema_50 and score < -15:
            votes["Swing"] = "SHORT"
        else:
            votes["Swing"] = "NEUTRAL"
        
        if score > 30:
            votes["SmartMoney"] = "LONG"
        elif score < -30:
            votes["SmartMoney"] = "SHORT"
        else:
            votes["SmartMoney"] = "NEUTRAL"
        
        if score > 40:
            votes["Divergence"] = "LONG"
        elif score < -40:
            votes["Divergence"] = "SHORT"
        else:
            votes["Divergence"] = "NEUTRAL"
        
        if score > 50:
            votes["TrendFollowing"] = "LONG"
        elif score < -50:
            votes["TrendFollowing"] = "SHORT"
        else:
            votes["TrendFollowing"] = "NEUTRAL"
        
        return votes
    
    async def _determine_direction(
        self, 
        technical_score: float,
        consensus_direction: str,
        strategy_votes: Dict[str, str]
    ) -> str:
        """
        Определить финальное направление
        
        Args:
            technical_score: Технический score
            consensus_direction: Направление по консенсусу
            strategy_votes: Голоса стратегий
            
        Returns:
            LONG / SHORT / NEUTRAL
        """
        # Технический score направление
        tech_direction = "LONG" if technical_score > 0 else "SHORT" if technical_score < 0 else "NEUTRAL"
        
        # Если консенсус есть и совпадает с техническим - отлично
        if consensus_direction != "NEUTRAL" and consensus_direction == tech_direction:
            return consensus_direction
        
        # Если сильный технический сигнал
        if abs(technical_score) >= 50:
            return tech_direction
        
        # Если есть консенсус
        if consensus_direction != "NEUTRAL":
            return consensus_direction
        
        # Слабый сигнал
        if abs(technical_score) >= self.min_score:
            return tech_direction
        
        return "NEUTRAL"
    
    def _calculate_levels(
        self, 
        current_price: float, 
        direction: str, 
        atr: float,
        tech_data: Dict
    ) -> Tuple[float, float, float]:
        """
        Рассчитать Entry, SL, TP уровни
        
        Args:
            current_price: Текущая цена
            direction: Направление
            atr: ATR
            tech_data: Технические данные
            
        Returns:
            Tuple[entry, stop_loss, take_profit]
        """
        entry_price = current_price
        
        # Используем support/resistance если есть
        support = tech_data.get("swing_low", current_price - atr * 1.5)
        resistance = tech_data.get("swing_high", current_price + atr * 1.5)
        
        if direction == "LONG":
            stop_loss = max(support, current_price - atr * 1.5)
            take_profit = min(resistance, current_price + atr * 3.0)
        else:
            stop_loss = min(resistance, current_price + atr * 1.5)
            take_profit = max(support, current_price - atr * 3.0)
        
        return entry_price, stop_loss, take_profit
    
    def _calculate_confidence(
        self, 
        technical_score: float, 
        direction_votes: int,
        total_strategies: int
    ) -> float:
        """
        Рассчитать уверенность в сигнале
        
        Args:
            technical_score: Технический score
            direction_votes: Количество голосов в направлении
            total_strategies: Всего стратегий
            
        Returns:
            Confidence от 0 до 1
        """
        # Базовая уверенность от score
        score_confidence = min(abs(technical_score) / 100, 1.0)
        
        # Уверенность от голосования
        vote_confidence = direction_votes / total_strategies if total_strategies > 0 else 0.5
        
        # Комбинируем
        confidence = (score_confidence * 0.6) + (vote_confidence * 0.4)
        
        return min(max(confidence, 0.3), 0.95)
    
    # ===== Вспомогательные функции расчёта индикаторов =====
    
    def _calc_rsi(self, closes: List[float], period: int = 14) -> float:
        """Рассчитать RSI"""
        if len(closes) < period + 1:
            return 50.0
        
        deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
        gains = [d if d > 0 else 0 for d in deltas[-period:]]
        losses = [-d if d < 0 else 0 for d in deltas[-period:]]
        
        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))
    
    def _calc_ema(self, closes: List[float], period: int) -> float:
        """Рассчитать EMA"""
        if len(closes) < period:
            return closes[-1] if closes else 0
        
        multiplier = 2 / (period + 1)
        ema = sum(closes[:period]) / period
        
        for price in closes[period:]:
            ema = (price - ema) * multiplier + ema
        
        return ema
    
    def _calc_macd(self, closes: List[float]) -> Tuple[float, float, float]:
        """Рассчитать MACD"""
        if len(closes) < 26:
            return 0, 0, 0
        
        ema_12 = self._calc_ema(closes, 12)
        ema_26 = self._calc_ema(closes, 26)
        macd_line = ema_12 - ema_26
        
        # Signal line (EMA 9 от MACD line - упрощение)
        macd_signal = macd_line * 0.9
        macd_hist = macd_line - macd_signal
        
        return macd_line, macd_signal, macd_hist
    
    def _calc_atr(self, highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> float:
        """Рассчитать ATR"""
        if len(closes) < period + 1:
            return highs[-1] - lows[-1] if highs and lows else 0
        
        trs = []
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i-1]),
                abs(lows[i] - closes[i-1])
            )
            trs.append(tr)
        
        return sum(trs[-period:]) / period
    
    def _calc_adx(self, highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> float:
        """Упрощённый ADX"""
        if len(closes) < period + 1:
            return 25
        
        # Рассчитываем DM+ и DM-
        dm_plus = []
        dm_minus = []
        
        for i in range(1, len(closes)):
            up_move = highs[i] - highs[i-1]
            down_move = lows[i-1] - lows[i]
            
            if up_move > down_move and up_move > 0:
                dm_plus.append(up_move)
            else:
                dm_plus.append(0)
            
            if down_move > up_move and down_move > 0:
                dm_minus.append(down_move)
            else:
                dm_minus.append(0)
        
        # ATR
        atr = self._calc_atr(highs, lows, closes, period)
        if atr == 0:
            return 25
        
        # DI+ и DI-
        di_plus = (sum(dm_plus[-period:]) / period / atr) * 100
        di_minus = (sum(dm_minus[-period:]) / period / atr) * 100
        
        # DX и ADX
        di_sum = di_plus + di_minus
        if di_sum == 0:
            return 25
        
        dx = abs(di_plus - di_minus) / di_sum * 100
        
        return min(max(dx, 0), 100)
    
    def _calc_bollinger(self, closes: List[float], period: int = 20, std_dev: float = 2.0) -> Tuple[float, float, float]:
        """Рассчитать Bollinger Bands"""
        if len(closes) < period:
            current = closes[-1] if closes else 0
            return current * 1.02, current, current * 0.98
        
        sma = sum(closes[-period:]) / period
        variance = sum((x - sma) ** 2 for x in closes[-period:]) / period
        std = variance ** 0.5
        
        upper = sma + (std * std_dev)
        lower = sma - (std * std_dev)
        
        return upper, sma, lower
    
    def _find_swing_points(self, highs: List[float], lows: List[float], lookback: int = 5) -> Tuple[float, float]:
        """Найти Swing High и Swing Low"""
        if len(highs) < lookback * 2 or len(lows) < lookback * 2:
            return highs[-1] if highs else 0, lows[-1] if lows else 0
        
        swing_high = max(highs[-lookback*4:-lookback]) if len(highs) > lookback*4 else max(highs[-lookback:])
        swing_low = min(lows[-lookback*4:-lookback]) if len(lows) > lookback*4 else min(lows[-lookback:])
        
        return swing_high, swing_low
    
    def get_stats(self) -> Dict[str, Any]:
        """Получить статистику работы адаптера"""
        return {
            **self.stats,
            "signal_rate": self.stats["signals_generated"] / max(1, self.stats["total_analyses"]),
            "error_rate": self.stats["module_errors"] / max(1, self.stats["total_analyses"]),
            "fallback_rate": self.stats["fallback_used"] / max(1, self.stats["total_analyses"])
        }
