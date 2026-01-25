"""
Scalping Strategy - АДАПТИРОВАННАЯ ВЕРСИЯ
Работает с реальными данными от TechnicalModule
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from app.trading.strategies.base import (
    BaseStrategy, StrategyConfig, StrategySignal,
    SignalDirection, SignalStrength
)

logger = logging.getLogger(__name__)


class ScalpingStrategy(BaseStrategy):
    """
    Стратегия скальпинга - АДАПТИРОВАННАЯ
    
    Изменения:
    - Убрана жёсткая проверка spread (данные не всегда доступны)
    - Смягчены временные ограничения
    - Добавлены fallback значения
    - RSI работает с rsi_7 или rsi_14
    - VWAP с fallback на EMA
    """
    
    def __init__(self):
        config = StrategyConfig(
            primary_timeframes=["5", "15"],
            confirmation_timeframes=["60"],
            
            primary_indicators=["rsi", "ema", "volume", "vwap"],
            confirmation_indicators=["trend"],
            
            min_score_threshold=30,
            min_confidence_threshold=0.50,
            
            default_risk_percent=0.5,
            max_risk_percent=1.0,
            default_rr_ratio=1.5,
            
            stop_loss_atr_multiplier=1.0,
            take_profit_atr_multiplier=1.5,
            use_trailing_stop=False,
            
            check_higher_timeframe_trend=True,
            check_volume=False,  # Отключено - RSI/Stochastic достаточно
            check_volatility=True,
            avoid_news_events=True,
            news_blackout_hours=2
        )
        
        super().__init__(config)
        self.name = "ScalpingStrategy"
        self.description = "Fast scalping with RSI extremes and EMA"
    
    async def analyze(
        self,
        symbol: str,
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        whale_data: Dict,
        macro_data: Dict
    ) -> Optional[StrategySignal]:
        """Анализ для скальпинга"""
        
        logger.debug(f"[Scalping] Analyzing {symbol}")
        
        # Базовые фильтры (смягчённые)
        passed, reason = self._check_filters(market_data, technical_data, news_data, macro_data)
        if not passed:
            logger.debug(f"[Scalping] {symbol} filter failed: {reason}")
            return None
        
        # Получаем данные
        tech_data = technical_data.get("data", {})
        current_price = market_data.get("price", 0)
        
        if not current_price:
            current_price = tech_data.get("current_price", 0)
        
        if not current_price:
            logger.debug(f"[Scalping] {symbol} no price data")
            return None
        
        # ============ ИНДИКАТОРЫ С FALLBACK ============
        
        # RSI - предпочитаем быстрый (7), fallback на (14)
        rsi_fast = tech_data.get("rsi_7", tech_data.get("rsi_14", tech_data.get("rsi", 50)))
        rsi_standard = tech_data.get("rsi_14", tech_data.get("rsi", 50))
        
        # EMA
        ema_9 = tech_data.get("ema_9", tech_data.get("ema_short", current_price))
        ema_21 = tech_data.get("ema_21", tech_data.get("ema_medium", current_price))
        ema_50 = tech_data.get("ema_50", current_price)
        
        # VWAP с fallback на EMA21
        vwap = tech_data.get("vwap", ema_21)
        if not vwap or vwap == 0:
            vwap = ema_21
        
        vwap_distance = ((current_price - vwap) / vwap * 100) if vwap else 0
        
        # Volume
        volume_ratio = tech_data.get("volume_ratio", 1.0)
        
        # ATR
        atr = tech_data.get("atr", current_price * 0.015)
        atr_percent = tech_data.get("atr_percent", 1.5)
        
        # Тренд старшего ТФ
        trend_1h = tech_data.get("trend_1h", tech_data.get("trend", "neutral"))
        
        # Stochastic (дополнительно)
        stoch_k = tech_data.get("stoch_k", 50)
        stoch_d = tech_data.get("stoch_d", 50)
        
        # ============ ЛОГИКА СИГНАЛОВ ============
        
        long_score = 0
        short_score = 0
        long_reasons = []
        short_reasons = []
        
        # ====== LONG CONDITIONS ======
        
        # 1. RSI перепродан
        if rsi_fast <= 20:
            long_score += 30
            long_reasons.append(f"RSI экстремально перепродан ({rsi_fast:.0f})")
        elif rsi_fast <= 30:
            long_score += 20
            long_reasons.append(f"RSI перепродан ({rsi_fast:.0f})")
        elif rsi_fast <= 35:
            long_score += 10
            long_reasons.append(f"RSI в нижней зоне ({rsi_fast:.0f})")
        
        # 2. Цена ниже VWAP/EMA21 (зона покупки)
        if vwap_distance < -0.5:
            long_score += 20
            long_reasons.append(f"Цена ниже VWAP ({vwap_distance:.2f}%)")
        elif vwap_distance < -0.2:
            long_score += 10
            long_reasons.append(f"Цена у VWAP снизу ({vwap_distance:.2f}%)")
        
        # 3. EMA структура бычья
        if ema_9 > ema_21:
            long_score += 15
            long_reasons.append("EMA9 > EMA21 (бычий)")
            if current_price > ema_9:
                long_score += 5
                long_reasons.append("Цена выше EMA9")
        
        # 4. Stochastic перепродан
        if stoch_k < 20 and stoch_d < 20:
            long_score += 15
            long_reasons.append(f"Stochastic перепродан ({stoch_k:.0f}/{stoch_d:.0f})")
        elif stoch_k < 30:
            long_score += 8
        
        # 5. Volume подтверждение
        if volume_ratio > 1.3:
            long_score += 10
            long_reasons.append(f"Повышенный объём ({volume_ratio:.1f}x)")
        
        # 6. Тренд старшего ТФ
        if trend_1h == "bullish":
            long_score += 10
            long_reasons.append("1H тренд бычий")
        elif trend_1h == "bearish":
            long_score -= 15  # Штраф за контр-тренд
        
        # ====== SHORT CONDITIONS ======
        
        # 1. RSI перекуплен
        if rsi_fast >= 80:
            short_score += 30
            short_reasons.append(f"RSI экстремально перекуплен ({rsi_fast:.0f})")
        elif rsi_fast >= 70:
            short_score += 20
            short_reasons.append(f"RSI перекуплен ({rsi_fast:.0f})")
        elif rsi_fast >= 65:
            short_score += 10
            short_reasons.append(f"RSI в верхней зоне ({rsi_fast:.0f})")
        
        # 2. Цена выше VWAP/EMA21 (зона продажи)
        if vwap_distance > 0.5:
            short_score += 20
            short_reasons.append(f"Цена выше VWAP ({vwap_distance:.2f}%)")
        elif vwap_distance > 0.2:
            short_score += 10
            short_reasons.append(f"Цена у VWAP сверху ({vwap_distance:.2f}%)")
        
        # 3. EMA структура медвежья
        if ema_9 < ema_21:
            short_score += 15
            short_reasons.append("EMA9 < EMA21 (медвежий)")
            if current_price < ema_9:
                short_score += 5
                short_reasons.append("Цена ниже EMA9")
        
        # 4. Stochastic перекуплен
        if stoch_k > 80 and stoch_d > 80:
            short_score += 15
            short_reasons.append(f"Stochastic перекуплен ({stoch_k:.0f}/{stoch_d:.0f})")
        elif stoch_k > 70:
            short_score += 8
        
        # 5. Volume подтверждение
        if volume_ratio > 1.3:
            short_score += 10
            short_reasons.append(f"Повышенный объём ({volume_ratio:.1f}x)")
        
        # 6. Тренд старшего ТФ
        if trend_1h == "bearish":
            short_score += 10
            short_reasons.append("1H тренд медвежий")
        elif trend_1h == "bullish":
            short_score -= 15  # Штраф за контр-тренд
        
        # ============ ОПРЕДЕЛЯЕМ НАПРАВЛЕНИЕ ============
        
        logger.debug(f"[Scalping] {symbol} scores: LONG={long_score}, SHORT={short_score}")
        
        if long_score > short_score and long_score >= self.config.min_score_threshold:
            direction = SignalDirection.LONG
            final_score = long_score
            reasons = long_reasons
        elif short_score > long_score and short_score >= self.config.min_score_threshold:
            direction = SignalDirection.SHORT
            final_score = -short_score
            reasons = short_reasons
        else:
            logger.debug(f"[Scalping] {symbol} no signal - scores too low")
            return None
        
        # ============ SL/TP ============
        
        if direction == SignalDirection.LONG:
            stop_loss = current_price - (atr * self.config.stop_loss_atr_multiplier)
            take_profit = current_price + (atr * self.config.take_profit_atr_multiplier)
        else:
            stop_loss = current_price + (atr * self.config.stop_loss_atr_multiplier)
            take_profit = current_price - (atr * self.config.take_profit_atr_multiplier)
        
        # Risk/Reward
        rr = self.calculate_risk_reward(current_price, stop_loss, take_profit)
        if rr < 1.0:
            logger.debug(f"[Scalping] {symbol} RR too low: {rr:.2f}")
            return None
        
        # Сила сигнала
        abs_score = abs(final_score)
        if abs_score >= 60:
            strength = SignalStrength.STRONG
        elif abs_score >= 45:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK
        
        # Confidence
        confidence = min(0.85, 0.45 + (abs_score / 150))
        
        logger.info(f"[Scalping] {symbol} SIGNAL: {direction.value}, score={final_score}, conf={confidence:.2f}")
        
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
            timeframe="5m/15m",
            reasoning=" | ".join(reasons[:5]),
            indicators_used=["RSI", "EMA", "VWAP", "Stochastic", "Volume"],
            risk_percent=self.config.default_risk_percent,
            risk_reward_ratio=rr,
            valid_until=datetime.utcnow() + timedelta(minutes=30),
            invalidation_price=vwap if direction == SignalDirection.LONG else vwap
        )
    
    def get_required_indicators(self) -> List[str]:
        return ["rsi_7", "rsi_14", "ema_9", "ema_21", "vwap", "stoch_k", "volume_ratio", "atr"]
    
    def get_required_timeframes(self) -> List[str]:
        return ["5", "15", "60"]
