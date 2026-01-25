"""
Hold Strategy - АДАПТИРОВАННАЯ ВЕРСИЯ
Работает с реальными данными, использует RSI как proxy для Fear & Greed
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from app.trading.strategies.base import (
    BaseStrategy, StrategyConfig, StrategySignal,
    SignalDirection, SignalStrength
)

logger = logging.getLogger(__name__)


class HoldStrategy(BaseStrategy):
    """
    Стратегия долгосрочного холда - АДАПТИРОВАННАЯ
    
    Изменения:
    - Fear & Greed берётся из sentiment или вычисляется по RSI
    - Добавлены fallback для всех данных
    - Смягчены условия для генерации сигналов
    - Используем Weekly RSI (RSI на D1 как proxy)
    """
    
    def __init__(self):
        config = StrategyConfig(
            primary_timeframes=["D"],
            confirmation_timeframes=["W"],
            
            primary_indicators=["ema", "rsi", "fear_greed", "drawdown"],
            confirmation_indicators=["trend", "whale"],
            
            min_score_threshold=40,
            min_confidence_threshold=0.60,
            
            default_risk_percent=3.0,
            max_risk_percent=5.0,
            default_rr_ratio=3.0,
            
            stop_loss_atr_multiplier=3.0,
            take_profit_atr_multiplier=9.0,
            use_trailing_stop=True,
            trailing_stop_percent=5.0,
            
            check_higher_timeframe_trend=False,  # Для холда не критично
            check_volume=False,
            check_volatility=False,
            avoid_news_events=False,
            news_blackout_hours=0
        )
        
        super().__init__(config)
        self.name = "HoldStrategy"
        self.description = "Long-term accumulation strategy"
    
    async def analyze(
        self,
        symbol: str,
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        whale_data: Dict,
        macro_data: Dict
    ) -> Optional[StrategySignal]:
        """Анализ для долгосрочного холда"""
        
        logger.debug(f"[Hold] Analyzing {symbol}")
        
        # Для холда минимальные фильтры
        # Только критические макро-события останавливают
        macro_info = macro_data.get("data", {})
        if macro_info.get("should_stop_trading") and macro_info.get("critical_event_hours", 999) <= 2:
            logger.debug(f"[Hold] {symbol} critical macro event")
            return None
        
        # Получаем данные
        tech_data = technical_data.get("data", {})
        current_price = market_data.get("price", tech_data.get("current_price", 0))
        
        if not current_price:
            return None
        
        # ============ ИНДИКАТОРЫ ============
        
        # EMA
        ema_50 = tech_data.get("ema_50", tech_data.get("ema_medium", current_price))
        ema_200 = tech_data.get("ema_200", tech_data.get("ema_long", current_price))
        
        # Позиция относительно SMA200
        price_vs_ema200 = ((current_price - ema_200) / ema_200 * 100) if ema_200 else 0
        
        # Golden/Death Cross
        golden_cross = ema_50 > ema_200
        death_cross = ema_50 < ema_200
        
        # RSI (используем как Weekly proxy)
        rsi = tech_data.get("rsi_14", tech_data.get("rsi", 50))
        
        # Fear & Greed - пробуем несколько источников
        fear_greed = self._get_fear_greed(technical_data, news_data, macro_data, rsi)
        
        # ATH и Drawdown
        ath = market_data.get("ath", current_price * 1.3)  # Fallback 30% выше
        drawdown = ((ath - current_price) / ath * 100) if ath > current_price else 0
        
        # Whale activity
        whale_info = whale_data.get("data", {})
        whale_sentiment = whale_info.get("whale_sentiment", "")
        funding = whale_info.get("funding_rate", {})
        if isinstance(funding, dict):
            funding_rate = funding.get("current", 0)
        else:
            funding_rate = 0
        
        # Trend
        trend = tech_data.get("trend_daily", tech_data.get("trend", "neutral"))
        
        # Macro sentiment
        macro_sentiment = macro_info.get("sentiment", "neutral")
        
        # ============ ЛОГИКА СИГНАЛОВ ============
        
        long_score = 0
        short_score = 0
        long_reasons = []
        short_reasons = []
        
        # ====== LONG (ACCUMULATION) ======
        
        # 1. Fear & Greed
        if fear_greed <= 20:
            long_score += 35
            long_reasons.append(f"EXTREME FEAR ({fear_greed}) - идеальный вход!")
        elif fear_greed <= 30:
            long_score += 28
            long_reasons.append(f"Fear ({fear_greed}) - хорошо для накопления")
        elif fear_greed <= 40:
            long_score += 18
            long_reasons.append(f"Moderate Fear ({fear_greed})")
        elif fear_greed <= 50:
            long_score += 8
        
        # 2. Позиция относительно EMA200
        if price_vs_ema200 < -15:
            long_score += 30
            long_reasons.append(f"Цена {price_vs_ema200:.0f}% ниже EMA200 - deep value!")
        elif price_vs_ema200 < -5:
            long_score += 22
            long_reasons.append(f"Цена {price_vs_ema200:.0f}% ниже EMA200")
        elif price_vs_ema200 < 5:
            long_score += 12
            long_reasons.append("Цена около EMA200")
        
        # 3. Drawdown от ATH
        if drawdown >= 50:
            long_score += 30
            long_reasons.append(f"Коррекция {drawdown:.0f}% от ATH - major opportunity!")
        elif drawdown >= 35:
            long_score += 22
            long_reasons.append(f"Коррекция {drawdown:.0f}% от ATH")
        elif drawdown >= 20:
            long_score += 15
            long_reasons.append(f"Коррекция {drawdown:.0f}% от ATH")
        elif drawdown >= 10:
            long_score += 8
        
        # 4. RSI
        if rsi < 30:
            long_score += 20
            long_reasons.append(f"RSI перепродан ({rsi:.0f})")
        elif rsi < 40:
            long_score += 12
            long_reasons.append(f"RSI низкий ({rsi:.0f})")
        elif rsi < 50:
            long_score += 5
        
        # 5. Golden Cross
        if golden_cross:
            long_score += 12
            long_reasons.append("Golden Cross активен")
        
        # 6. Whale accumulation
        if "накопл" in whale_sentiment.lower() or "accum" in whale_sentiment.lower():
            long_score += 15
            long_reasons.append("Киты накапливают")
        
        # 7. Funding negative (шорты переполнены)
        if funding_rate < -0.0002:
            long_score += 12
            long_reasons.append(f"Negative funding ({funding_rate*100:.3f}%)")
        
        # ====== SHORT (DISTRIBUTION) ======
        
        # 1. Fear & Greed
        if fear_greed >= 80:
            short_score += 35
            short_reasons.append(f"EXTREME GREED ({fear_greed}) - фиксируй прибыль!")
        elif fear_greed >= 70:
            short_score += 25
            short_reasons.append(f"Greed ({fear_greed}) - осторожность")
        elif fear_greed >= 60:
            short_score += 15
            short_reasons.append(f"Moderate Greed ({fear_greed})")
        
        # 2. Сильно выше EMA200
        if price_vs_ema200 > 40:
            short_score += 28
            short_reasons.append(f"Цена {price_vs_ema200:.0f}% выше EMA200 - extended!")
        elif price_vs_ema200 > 25:
            short_score += 20
            short_reasons.append(f"Цена {price_vs_ema200:.0f}% выше EMA200")
        elif price_vs_ema200 > 15:
            short_score += 12
        
        # 3. RSI высокий
        if rsi > 75:
            short_score += 20
            short_reasons.append(f"RSI перекуплен ({rsi:.0f})")
        elif rsi > 65:
            short_score += 12
            short_reasons.append(f"RSI высокий ({rsi:.0f})")
        
        # 4. Death Cross
        if death_cross:
            short_score += 15
            short_reasons.append("Death Cross активен")
        
        # 5. Whale distribution
        if "распред" in whale_sentiment.lower() or "distrib" in whale_sentiment.lower():
            short_score += 15
            short_reasons.append("Киты распределяют")
        
        # 6. High positive funding
        if funding_rate > 0.0004:
            short_score += 12
            short_reasons.append(f"High funding ({funding_rate*100:.3f}%)")
        
        logger.debug(f"[Hold] {symbol} scores: LONG={long_score}, SHORT={short_score}, F&G={fear_greed}")
        
        # ============ ОПРЕДЕЛЯЕМ НАПРАВЛЕНИЕ ============
        
        if long_score > short_score and long_score >= self.config.min_score_threshold:
            direction = SignalDirection.LONG
            final_score = long_score
            reasons = long_reasons
        elif short_score > long_score and short_score >= self.config.min_score_threshold:
            direction = SignalDirection.SHORT  # = "Фиксируй прибыль"
            final_score = -short_score
            reasons = short_reasons
        else:
            return None
        
        # ============ SL/TP ============
        
        atr = tech_data.get("atr", current_price * 0.03)
        
        if direction == SignalDirection.LONG:
            # Широкий стоп для холда
            stop_loss = max(
                ema_200 * 0.88,  # 12% под EMA200
                current_price * 0.82  # Или 18% от входа
            )
            take_profit = current_price * 1.5  # +50%
        else:
            stop_loss = current_price * 1.15  # +15%
            take_profit = current_price * 0.75  # -25%
        
        rr = self.calculate_risk_reward(current_price, stop_loss, take_profit)
        
        # Сила
        abs_score = abs(final_score)
        if abs_score >= 85:
            strength = SignalStrength.STRONG
        elif abs_score >= 60:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK
        
        confidence = min(0.85, 0.50 + (abs_score / 180))
        
        logger.info(f"[Hold] {symbol} SIGNAL: {direction.value}, score={final_score}, F&G={fear_greed}")
        
        return StrategySignal(
            direction=direction,
            strength=strength,
            score=final_score,
            confidence=confidence,
            entry_price=current_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            take_profit_levels=[
                (current_price * 1.2, 25),   # +20%
                (current_price * 1.35, 25),  # +35%
                (take_profit, 50)            # +50%
            ],
            strategy_name=self.name,
            timeframe="1d",
            reasoning=" | ".join(reasons[:5]),
            indicators_used=["Fear & Greed", "EMA200", "RSI", "Drawdown", "Whale Activity"],
            risk_percent=self.config.default_risk_percent,
            risk_reward_ratio=rr,
            valid_until=datetime.utcnow() + timedelta(days=7),
            invalidation_price=ema_200 * 0.85 if direction == SignalDirection.LONG else None
        )
    
    def _get_fear_greed(self, technical_data: Dict, news_data: Dict, macro_data: Dict, rsi: float) -> float:
        """Получить Fear & Greed Index из разных источников"""
        
        # 1. Из sentiment данных
        sentiment = technical_data.get("sentiment", {})
        if isinstance(sentiment, dict):
            fg = sentiment.get("fear_greed_value", sentiment.get("value"))
            if fg is not None:
                return float(fg)
        
        # 2. Из news данных
        news_info = news_data.get("data", {})
        fg = news_info.get("fear_greed")
        if fg is not None:
            return float(fg)
        
        # 3. Из macro данных
        macro_info = macro_data.get("data", {})
        fg = macro_info.get("fear_greed_crypto", macro_info.get("fear_greed"))
        if fg is not None:
            return float(fg)
        
        # 4. Fallback: вычисляем по RSI
        # RSI 20 = Fear 20, RSI 50 = Fear 50, RSI 80 = Fear 80
        # Инвертируем: низкий RSI = Fear, высокий RSI = Greed
        return float(rsi)
    
    def get_required_indicators(self) -> List[str]:
        return ["ema_50", "ema_200", "rsi_14", "atr"]
    
    def get_required_timeframes(self) -> List[str]:
        return ["D"]
