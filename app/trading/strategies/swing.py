"""
Swing Trading Strategy - ОБНОВЛЁННАЯ ВЕРСИЯ
Консистентная с другими стратегиями
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from app.trading.strategies.base import (
    BaseStrategy, StrategyConfig, StrategySignal,
    SignalDirection, SignalStrength
)

logger = logging.getLogger(__name__)


class SwingStrategy(BaseStrategy):
    """
    Стратегия свинг-трейдинга - ОБНОВЛЁННАЯ
    
    Работает на 1h/4h/D таймфреймах
    Использует EMA, MACD, RSI, Volume
    """
    
    def __init__(self):
        config = StrategyConfig(
            primary_timeframes=["60", "240"],
            confirmation_timeframes=["D"],
            
            primary_indicators=["ema", "macd", "rsi", "volume"],
            confirmation_indicators=["trend", "support_resistance"],
            
            min_score_threshold=35,
            min_confidence_threshold=0.50,
            
            default_risk_percent=1.5,
            max_risk_percent=2.5,
            default_rr_ratio=2.0,
            
            stop_loss_atr_multiplier=1.5,
            take_profit_atr_multiplier=3.5,
            use_trailing_stop=True,
            trailing_stop_percent=1.5,
            
            check_higher_timeframe_trend=True,
            check_volume=False,  # Отключено - проверяем внутри стратегии
            check_volatility=True,
            avoid_news_events=True,
            news_blackout_hours=4
        )
        
        super().__init__(config)
        self.name = "SwingStrategy"
        self.description = "Swing trading on 1h/4h with EMA, MACD, RSI"
    
    async def analyze(
        self,
        symbol: str,
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        whale_data: Dict,
        macro_data: Dict
    ) -> Optional[StrategySignal]:
        """Анализ для свинг-трейдинга"""
        
        logger.debug(f"[Swing] Analyzing {symbol}")
        
        # Базовые фильтры
        passed, reason = self._check_filters(market_data, technical_data, news_data, macro_data)
        if not passed:
            logger.debug(f"[Swing] {symbol} filter failed: {reason}")
            return None
        
        tech_data = technical_data.get("data", {})
        current_price = market_data.get("price", tech_data.get("current_price", 0))
        
        # Безопасное преобразование в float
        def safe_float(value, default=0):
            if value is None:
                return default
            try:
                return float(value)
            except (ValueError, TypeError):
                return default
        
        current_price = safe_float(current_price, 0)
        if not current_price:
            return None
        
        # ============ ИНДИКАТОРЫ ============
        
        # EMA
        ema_21 = safe_float(tech_data.get("ema_21", tech_data.get("ema_short")), current_price)
        ema_50 = safe_float(tech_data.get("ema_50", tech_data.get("ema_medium")), current_price)
        ema_200 = safe_float(tech_data.get("ema_200", tech_data.get("ema_long")), current_price)
        
        # MACD
        macd_line = safe_float(tech_data.get("macd_line"), 0)
        macd_signal = safe_float(tech_data.get("macd_signal"), 0)
        macd_histogram = safe_float(tech_data.get("macd_histogram"), 0)
        macd_hist_prev = safe_float(tech_data.get("macd_histogram_prev"), macd_histogram)
        
        # RSI
        rsi = safe_float(tech_data.get("rsi_14", tech_data.get("rsi")), 50)
        
        # Volume
        volume_ratio = safe_float(tech_data.get("volume_ratio"), 1.0)
        
        # ATR
        atr = safe_float(tech_data.get("atr"), current_price * 0.02)
        
        # Тренды
        trend = tech_data.get("trend", "neutral")
        trend_4h = tech_data.get("trend_4h", trend)
        trend_daily = tech_data.get("trend_daily", trend)
        
        # Support/Resistance (конвертируем в float)
        supports_raw = tech_data.get("support_levels", [])
        resistances_raw = tech_data.get("resistance_levels", [])
        
        supports = []
        for s in supports_raw[:3]:
            try:
                supports.append(float(s))
            except (ValueError, TypeError):
                pass
        
        resistances = []
        for r in resistances_raw[:3]:
            try:
                resistances.append(float(r))
            except (ValueError, TypeError):
                pass
        
        # ADX (сила тренда)
        adx = safe_float(tech_data.get("adx"), 25)
        
        # ============ ЛОГИКА СИГНАЛОВ ============
        
        long_score = 0
        short_score = 0
        long_reasons = []
        short_reasons = []
        
        # ====== LONG CONDITIONS ======
        
        # 1. EMA Structure (бычий порядок)
        if ema_21 > ema_50:
            long_score += 15
            long_reasons.append("EMA21 > EMA50")
            
            if ema_50 > ema_200:
                long_score += 12
                long_reasons.append("EMA50 > EMA200 (бычий тренд)")
            
            if current_price > ema_21:
                long_score += 8
                long_reasons.append("Цена выше EMA21")
        
        # 2. MACD
        if macd_line > macd_signal:
            long_score += 15
            long_reasons.append("MACD бычий crossover")
            
            # Histogram растёт
            if macd_histogram > macd_hist_prev:
                long_score += 10
                long_reasons.append("MACD momentum растёт")
        
        # 3. RSI
        if 35 <= rsi <= 55:
            long_score += 15
            long_reasons.append(f"RSI в зоне покупки ({rsi:.0f})")
        elif rsi < 35:
            long_score += 20
            long_reasons.append(f"RSI перепродан ({rsi:.0f})")
        elif rsi > 70:
            long_score -= 15
            long_reasons.append(f"⚠️ RSI перекуплен ({rsi:.0f})")
        
        # 4. Trend alignment
        if trend_daily == "bullish":
            long_score += 15
            long_reasons.append("Daily trend бычий")
        if trend_4h == "bullish":
            long_score += 10
            long_reasons.append("4H trend бычий")
        
        # 5. Volume
        if volume_ratio > 1.2:
            long_score += 8
            long_reasons.append(f"Volume {volume_ratio:.1f}x")
        
        # 6. ADX (сила тренда)
        if adx > 25:
            long_score += 8
            long_reasons.append(f"Сильный тренд (ADX={adx:.0f})")
        
        # 7. Pullback к EMA (идеальный вход)
        ema_distance = abs(current_price - ema_21) / ema_21 * 100 if ema_21 > 0 else 100
        if ema_distance < 1 and ema_21 > ema_50:
            long_score += 12
            long_reasons.append("Pullback к EMA21 (идеальный вход)")
        
        # ====== SHORT CONDITIONS ======
        
        # 1. EMA Structure (медвежий порядок)
        if ema_21 < ema_50:
            short_score += 15
            short_reasons.append("EMA21 < EMA50")
            
            if ema_50 < ema_200:
                short_score += 12
                short_reasons.append("EMA50 < EMA200 (медвежий тренд)")
            
            if current_price < ema_21:
                short_score += 8
                short_reasons.append("Цена ниже EMA21")
        
        # 2. MACD
        if macd_line < macd_signal:
            short_score += 15
            short_reasons.append("MACD медвежий crossover")
            
            if macd_histogram < macd_hist_prev:
                short_score += 10
                short_reasons.append("MACD momentum падает")
        
        # 3. RSI
        if 45 <= rsi <= 65:
            short_score += 15
            short_reasons.append(f"RSI в зоне продажи ({rsi:.0f})")
        elif rsi > 65:
            short_score += 20
            short_reasons.append(f"RSI перекуплен ({rsi:.0f})")
        elif rsi < 30:
            short_score -= 15
            short_reasons.append(f"⚠️ RSI перепродан ({rsi:.0f})")
        
        # 4. Trend alignment
        if trend_daily == "bearish":
            short_score += 15
            short_reasons.append("Daily trend медвежий")
        if trend_4h == "bearish":
            short_score += 10
            short_reasons.append("4H trend медвежий")
        
        # 5. Volume
        if volume_ratio > 1.2:
            short_score += 8
            short_reasons.append(f"Volume {volume_ratio:.1f}x")
        
        # 6. ADX
        if adx > 25:
            short_score += 8
            short_reasons.append(f"Сильный тренд (ADX={adx:.0f})")
        
        # 7. Pullback к EMA
        if ema_distance < 1 and ema_21 < ema_50:
            short_score += 12
            short_reasons.append("Pullback к EMA21 (идеальный вход)")
        
        logger.debug(f"[Swing] {symbol} scores: LONG={long_score}, SHORT={short_score}")
        
        # ============ ОПРЕДЕЛЯЕМ НАПРАВЛЕНИЕ ============
        
        if long_score > short_score and long_score >= self.config.min_score_threshold:
            direction = SignalDirection.LONG
            final_score = long_score
            reasons = long_reasons
        elif short_score > long_score and short_score >= self.config.min_score_threshold:
            direction = SignalDirection.SHORT
            final_score = -short_score
            reasons = short_reasons
        else:
            return None
        
        # ============ SL/TP ============
        
        # Защита от string значений
        swing_high = tech_data.get("swing_high", current_price * 1.03)
        swing_low = tech_data.get("swing_low", current_price * 0.97)
        try:
            swing_high = float(swing_high) if swing_high else current_price * 1.03
            swing_low = float(swing_low) if swing_low else current_price * 0.97
        except (ValueError, TypeError):
            swing_high = current_price * 1.03
            swing_low = current_price * 0.97
        
        if direction == SignalDirection.LONG:
            # SL под swing low или EMA50
            stop_loss = max(
                swing_low * 0.998,
                ema_50 * 0.99,
                current_price - atr * self.config.stop_loss_atr_multiplier
            )
            stop_loss = min(stop_loss, current_price * 0.97)  # Максимум 3%
            
            # TP на resistance или ATR-based
            if resistances:
                take_profit = min(resistances[0], current_price + atr * self.config.take_profit_atr_multiplier)
            else:
                take_profit = current_price + atr * self.config.take_profit_atr_multiplier
        else:
            stop_loss = min(
                swing_high * 1.002,
                ema_50 * 1.01,
                current_price + atr * self.config.stop_loss_atr_multiplier
            )
            stop_loss = max(stop_loss, current_price * 1.015)  # Минимум 1.5% для SHORT
            
            # Для SHORT TP должен быть НИЖЕ цены, используем min()
            if supports:
                take_profit = min(supports[-1], current_price - atr * self.config.take_profit_atr_multiplier)
            else:
                take_profit = current_price - atr * self.config.take_profit_atr_multiplier
        
        rr = self.calculate_risk_reward(current_price, stop_loss, take_profit)
        if rr < 1.5:
            logger.debug(f"[Swing] {symbol} RR too low: {rr:.2f}")
            return None
        
        # Сила сигнала
        abs_score = abs(final_score)
        if abs_score >= 70:
            strength = SignalStrength.STRONG
        elif abs_score >= 50:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK
        
        confidence = min(0.85, 0.45 + (abs_score / 150))
        
        logger.info(f"[Swing] {symbol} SIGNAL: {direction.value}, score={final_score}, conf={confidence:.2f}")
        
        return StrategySignal(
            direction=direction,
            strength=strength,
            score=final_score,
            confidence=confidence,
            entry_price=current_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            take_profit_levels=[
                (current_price + (take_profit - current_price) * 0.5, 50),
                (take_profit, 50)
            ],
            strategy_name=self.name,
            timeframe="1h/4h",
            reasoning=" | ".join(reasons[:5]),
            indicators_used=["EMA", "MACD", "RSI", "Volume", "ADX"],
            risk_percent=self.config.default_risk_percent,
            risk_reward_ratio=rr,
            valid_until=datetime.utcnow() + timedelta(hours=12),
            invalidation_price=ema_50
        )
    
    def get_required_indicators(self) -> List[str]:
        return ["ema_21", "ema_50", "ema_200", "macd_line", "macd_signal", "macd_histogram", "rsi_14", "volume_ratio", "atr", "adx"]
    
    def get_required_timeframes(self) -> List[str]:
        return ["60", "240", "D"]
