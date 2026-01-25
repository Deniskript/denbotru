"""
Divergence Strategy - АДАПТИРОВАННАЯ ВЕРСИЯ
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


class DivergenceStrategy(BaseStrategy):
    """
    Стратегия дивергенций - АДАПТИРОВАННАЯ
    
    Изменения:
    - Использует price_trend_short из tech_data
    - Использует rsi_14_prev, macd_histogram_prev
    - obv_trend как string
    - Добавлены fallback вычисления
    - Упрощённая логика для надёжности
    """
    
    def __init__(self):
        config = StrategyConfig(
            primary_timeframes=["60", "240"],
            confirmation_timeframes=["D"],
            
            primary_indicators=["rsi", "macd", "obv", "volume"],
            confirmation_indicators=["trend", "whale"],
            
            min_score_threshold=35,
            min_confidence_threshold=0.55,
            
            default_risk_percent=1.5,
            max_risk_percent=2.5,
            default_rr_ratio=2.0,
            
            stop_loss_atr_multiplier=1.5,
            take_profit_atr_multiplier=3.5,
            use_trailing_stop=True,
            trailing_stop_percent=1.5,
            
            check_higher_timeframe_trend=True,
            check_volume=True,
            check_volatility=True,
            avoid_news_events=True,
            news_blackout_hours=4
        )
        
        super().__init__(config)
        self.name = "DivergenceStrategy"
        self.description = "Multi-indicator divergence detection"
    
    async def analyze(
        self,
        symbol: str,
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        whale_data: Dict,
        macro_data: Dict
    ) -> Optional[StrategySignal]:
        """Анализ дивергенций"""
        
        logger.debug(f"[Divergence] Analyzing {symbol}")
        
        # Базовые фильтры
        passed, reason = self._check_filters(market_data, technical_data, news_data, macro_data)
        if not passed:
            logger.debug(f"[Divergence] {symbol} filter failed: {reason}")
            return None
        
        # Получаем данные
        tech_data = technical_data.get("data", {})
        current_price = market_data.get("price", tech_data.get("current_price", 0))
        
        if not current_price:
            return None
        
        # ============ ИНДИКАТОРЫ ============
        
        # RSI
        rsi = tech_data.get("rsi_14", tech_data.get("rsi", 50))
        rsi_prev = tech_data.get("rsi_14_prev", rsi)
        
        # MACD
        macd_hist = tech_data.get("macd_histogram", 0)
        macd_hist_prev = tech_data.get("macd_histogram_prev", macd_hist)
        
        # OBV trend
        obv_trend = tech_data.get("obv_trend", "neutral")
        if isinstance(obv_trend, dict):
            obv_trend = "up" if obv_trend.get("slope", 0) > 0 else "down" if obv_trend.get("slope", 0) < 0 else "neutral"
        
        # Price trend
        price_trend = tech_data.get("price_trend_short", "neutral")
        
        # Если price_trend не определён, вычисляем по EMA
        if price_trend == "neutral":
            ema_9 = tech_data.get("ema_9", current_price)
            ema_21 = tech_data.get("ema_21", current_price)
            if ema_9 > ema_21 * 1.005:
                price_trend = "up"
            elif ema_9 < ema_21 * 0.995:
                price_trend = "down"
        
        # Volume
        volume_ratio = tech_data.get("volume_ratio", 1.0)
        
        # MFI (Money Flow Index)
        mfi = tech_data.get("mfi", 50)
        
        # ATR
        atr = tech_data.get("atr", current_price * 0.02)
        
        # Swing levels
        swing_high = tech_data.get("swing_high", current_price * 1.03)
        swing_low = tech_data.get("swing_low", current_price * 0.97)
        
        # Whale данные
        whale_info = whale_data.get("data", {})
        funding_rate = whale_info.get("funding_rate", {})
        if isinstance(funding_rate, dict):
            funding = funding_rate.get("current", 0)
        else:
            funding = 0
        
        # Overall trend
        trend = tech_data.get("trend", "neutral")
        
        # ============ ПОИСК ДИВЕРГЕНЦИЙ ============
        
        bullish_signals = []
        bearish_signals = []
        
        # ------ RSI DIVERGENCE ------
        
        # Bullish: цена падает, RSI растёт (в зоне перепроданности)
        if price_trend == "down" and rsi > rsi_prev and rsi < 45:
            strength = 25 if rsi < 30 else 18
            bullish_signals.append({
                "name": "RSI Bullish Divergence",
                "strength": strength,
                "desc": f"Цена ↓, RSI ↑ ({rsi_prev:.0f}→{rsi:.0f})"
            })
        
        # Bearish: цена растёт, RSI падает (в зоне перекупленности)
        if price_trend == "up" and rsi < rsi_prev and rsi > 55:
            strength = 25 if rsi > 70 else 18
            bearish_signals.append({
                "name": "RSI Bearish Divergence",
                "strength": strength,
                "desc": f"Цена ↑, RSI ↓ ({rsi_prev:.0f}→{rsi:.0f})"
            })
        
        # ------ MACD DIVERGENCE ------
        
        # Bullish: цена падает, MACD histogram растёт
        if price_trend == "down" and macd_hist > macd_hist_prev and macd_hist < 0:
            bullish_signals.append({
                "name": "MACD Bullish Divergence",
                "strength": 20,
                "desc": "Цена ↓, MACD histogram ↑"
            })
        
        # Bearish: цена растёт, MACD histogram падает
        if price_trend == "up" and macd_hist < macd_hist_prev and macd_hist > 0:
            bearish_signals.append({
                "name": "MACD Bearish Divergence",
                "strength": 20,
                "desc": "Цена ↑, MACD histogram ↓"
            })
        
        # ------ OBV DIVERGENCE ------
        
        # Bullish: цена падает, OBV растёт (накопление)
        if price_trend == "down" and obv_trend == "up":
            bullish_signals.append({
                "name": "OBV Bullish Divergence",
                "strength": 22,
                "desc": "Цена ↓, OBV ↑ (накопление)"
            })
        
        # Bearish: цена растёт, OBV падает (распределение)
        if price_trend == "up" and obv_trend == "down":
            bearish_signals.append({
                "name": "OBV Bearish Divergence",
                "strength": 22,
                "desc": "Цена ↑, OBV ↓ (распределение)"
            })
        
        # ------ MFI DIVERGENCE ------
        
        # Bullish: цена падает, MFI в зоне перепроданности но не падает
        if price_trend == "down" and mfi < 30:
            bullish_signals.append({
                "name": "MFI Oversold",
                "strength": 15,
                "desc": f"MFI перепродан ({mfi:.0f})"
            })
        
        # Bearish: цена растёт, MFI в зоне перекупленности
        if price_trend == "up" and mfi > 70:
            bearish_signals.append({
                "name": "MFI Overbought",
                "strength": 15,
                "desc": f"MFI перекуплен ({mfi:.0f})"
            })
        
        # ------ FUNDING RATE DIVERGENCE ------
        
        # Bullish: цена падает, но шорты платят (negative funding)
        if price_trend == "down" and funding < -0.0002:
            bullish_signals.append({
                "name": "Funding Bullish",
                "strength": 18,
                "desc": f"Шорты переполнены (funding {funding*100:.3f}%)"
            })
        
        # Bearish: цена растёт, но лонги платят много (high positive funding)
        if price_trend == "up" and funding > 0.0003:
            bearish_signals.append({
                "name": "Funding Bearish",
                "strength": 18,
                "desc": f"Лонги переполнены (funding {funding*100:.3f}%)"
            })
        
        # ============ ПОДСЧЁТ SCORE ============
        
        bullish_score = sum(s["strength"] for s in bullish_signals)
        bearish_score = sum(s["strength"] for s in bearish_signals)
        
        # Бонус за множественные дивергенции
        if len(bullish_signals) >= 3:
            bullish_score += 20
        elif len(bullish_signals) >= 2:
            bullish_score += 10
        
        if len(bearish_signals) >= 3:
            bearish_score += 20
        elif len(bearish_signals) >= 2:
            bearish_score += 10
        
        # Бонус за соответствие с трендом (для hidden divergence)
        if bullish_score > 0 and trend == "bullish":
            bullish_score += 10  # Hidden bullish в аптренде
        if bearish_score > 0 and trend == "bearish":
            bearish_score += 10  # Hidden bearish в даунтренде
        
        logger.debug(f"[Divergence] {symbol} scores: BULL={bullish_score}({len(bullish_signals)}), BEAR={bearish_score}({len(bearish_signals)})")
        
        # ============ ОПРЕДЕЛЯЕМ НАПРАВЛЕНИЕ ============
        
        if bullish_score > bearish_score and bullish_score >= self.config.min_score_threshold:
            direction = SignalDirection.LONG
            final_score = bullish_score
            reasons = [s["desc"] for s in bullish_signals]
            divergence_count = len(bullish_signals)
        elif bearish_score > bullish_score and bearish_score >= self.config.min_score_threshold:
            direction = SignalDirection.SHORT
            final_score = -bearish_score
            reasons = [s["desc"] for s in bearish_signals]
            divergence_count = len(bearish_signals)
        else:
            return None
        
        # ============ SL/TP ============
        
        if direction == SignalDirection.LONG:
            stop_loss = min(swing_low * 0.998, current_price - atr * self.config.stop_loss_atr_multiplier)
            take_profit = current_price + atr * self.config.take_profit_atr_multiplier
        else:
            stop_loss = max(swing_high * 1.002, current_price + atr * self.config.stop_loss_atr_multiplier)
            take_profit = current_price - atr * self.config.take_profit_atr_multiplier
        
        rr = self.calculate_risk_reward(current_price, stop_loss, take_profit)
        if rr < 1.5:
            logger.debug(f"[Divergence] {symbol} RR too low: {rr:.2f}")
            return None
        
        # Сила
        abs_score = abs(final_score)
        if abs_score >= 70:
            strength = SignalStrength.STRONG
        elif abs_score >= 50:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK
        
        # Confidence базируется на количестве дивергенций
        confidence = min(0.85, 0.45 + (divergence_count * 0.12) + (abs_score / 200))
        
        logger.info(f"[Divergence] {symbol} SIGNAL: {direction.value}, score={final_score}, divs={divergence_count}")
        
        return StrategySignal(
            direction=direction,
            strength=strength,
            score=final_score,
            confidence=confidence,
            entry_price=current_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            take_profit_levels=[
                (current_price + (take_profit - current_price) * 0.4, 40),
                (current_price + (take_profit - current_price) * 0.7, 30),
                (take_profit, 30)
            ],
            strategy_name=self.name,
            timeframe="1h/4h",
            reasoning=" | ".join(reasons[:5]),
            indicators_used=["RSI", "MACD", "OBV", "MFI", "Funding"],
            risk_percent=self.config.default_risk_percent,
            risk_reward_ratio=rr,
            valid_until=datetime.utcnow() + timedelta(hours=8),
            invalidation_price=stop_loss
        )
    
    def get_required_indicators(self) -> List[str]:
        return ["rsi_14", "rsi_14_prev", "macd_histogram", "macd_histogram_prev", "obv_trend", "mfi", "atr"]
    
    def get_required_timeframes(self) -> List[str]:
        return ["60", "240", "D"]
