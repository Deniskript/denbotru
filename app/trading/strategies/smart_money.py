"""
Smart Money Strategy - АДАПТИРОВАННАЯ ВЕРСИЯ
Работает с реальными данными без специфичных ICT индикаторов
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from app.trading.strategies.base import (
    BaseStrategy, StrategyConfig, StrategySignal,
    SignalDirection, SignalStrength
)

logger = logging.getLogger(__name__)


class SmartMoneyStrategy(BaseStrategy):
    """
    Smart Money Concepts Strategy - АДАПТИРОВАННАЯ
    
    Изменения:
    - Order Blocks = Support/Resistance уровни
    - FVG = Большие свечи с гэпом (определяем по ATR)
    - Liquidity = Swing High/Low
    - HTF Bias = EMA structure + Daily trend
    - Kill Zones = Оптимальное время входа
    
    Принцип сохранён: торгуем КАК маркет-мейкеры
    """
    
    # Kill Zones (UTC)
    LONDON_OPEN = (7, 10)
    NY_OPEN = (13, 16)
    LONDON_CLOSE = (15, 17)
    
    def __init__(self):
        config = StrategyConfig(
            primary_timeframes=["15", "60"],
            confirmation_timeframes=["240", "D"],
            
            primary_indicators=["ema", "support_resistance", "swing_levels", "volume"],
            confirmation_indicators=["trend", "atr"],
            
            min_score_threshold=35,
            min_confidence_threshold=0.55,
            
            default_risk_percent=1.5,
            max_risk_percent=2.0,
            default_rr_ratio=2.5,
            
            stop_loss_atr_multiplier=1.2,
            take_profit_atr_multiplier=3.0,
            use_trailing_stop=True,
            trailing_stop_percent=1.0,
            
            check_higher_timeframe_trend=True,
            check_volume=True,
            check_volatility=True,
            avoid_news_events=True,
            news_blackout_hours=4
        )
        
        super().__init__(config)
        self.name = "SmartMoneyStrategy"
        self.description = "SMC-inspired strategy with S/R as Order Blocks"
    
    async def analyze(
        self,
        symbol: str,
        market_data: Dict,
        technical_data: Dict,
        news_data: Dict,
        whale_data: Dict,
        macro_data: Dict
    ) -> Optional[StrategySignal]:
        """Анализ по SMC концепциям"""
        
        logger.debug(f"[SMC] Analyzing {symbol}")
        
        # Базовые фильтры
        passed, reason = self._check_filters(market_data, technical_data, news_data, macro_data)
        if not passed:
            logger.debug(f"[SMC] {symbol} filter failed: {reason}")
            return None
        
        # Получаем данные
        tech_data = technical_data.get("data", {})
        current_price = market_data.get("price", tech_data.get("current_price", 0))
        
        if not current_price:
            return None
        
        # ============ SMC ДАННЫЕ ============
        
        # 1. HTF Bias (Higher Timeframe Bias)
        htf_bias = self._determine_htf_bias(tech_data)
        
        # 2. Order Blocks (используем S/R)
        order_blocks = self._get_order_blocks(tech_data, current_price)
        
        # 3. Premium/Discount Zone
        zone = self._get_premium_discount(tech_data, current_price)
        
        # 4. Liquidity Targets (Swing High/Low)
        liquidity = self._get_liquidity_targets(tech_data, current_price)
        
        # 5. Kill Zone (оптимальное время)
        kill_zone = self._check_kill_zone()
        
        # 6. Market Structure
        structure = self._analyze_structure(tech_data)
        
        # Индикаторы
        ema_9 = tech_data.get("ema_9", current_price)
        ema_21 = tech_data.get("ema_21", current_price)
        ema_50 = tech_data.get("ema_50", current_price)
        ema_200 = tech_data.get("ema_200", tech_data.get("ema_long", current_price))
        
        rsi = tech_data.get("rsi_14", tech_data.get("rsi", 50))
        volume_ratio = tech_data.get("volume_ratio", 1.0)
        atr = tech_data.get("atr", current_price * 0.02)
        
        # ============ ЛОГИКА СИГНАЛОВ ============
        
        long_score = 0
        short_score = 0
        long_reasons = []
        short_reasons = []
        
        entry_zone = None
        
        # ====== LONG CONDITIONS ======
        
        if htf_bias == "bullish":
            long_score += 20
            long_reasons.append("HTF Bias: Bullish")
            
            # Premium/Discount
            if zone == "discount":
                long_score += 25
                long_reasons.append("Price in Discount Zone (below 50%)")
            elif zone == "equilibrium":
                long_score += 10
            
            # Order Block (Support)
            bullish_ob = [ob for ob in order_blocks if ob["type"] == "bullish"]
            if bullish_ob:
                closest_ob = min(bullish_ob, key=lambda x: abs(x["price"] - current_price))
                distance_percent = abs(current_price - closest_ob["price"]) / current_price * 100
                
                if distance_percent < 1.5:  # Цена близко к OB
                    long_score += 25
                    entry_zone = closest_ob
                    long_reasons.append(f"Near Bullish OB at ${closest_ob['price']:.0f}")
                elif distance_percent < 3:
                    long_score += 15
                    long_reasons.append(f"Bullish OB below at ${closest_ob['price']:.0f}")
            
            # Structure (BOS/ChoCH)
            if structure["event"] == "bos_up":
                long_score += 18
                long_reasons.append("Break of Structure UP")
            elif structure["event"] == "choch_up":
                long_score += 25
                long_reasons.append("Change of Character to Bullish!")
            
            # RSI подтверждение (не перекуплен)
            if rsi < 60:
                long_score += 10
            elif rsi > 70:
                long_score -= 15
                long_reasons.append("⚠️ RSI overbought")
            
            # Volume подтверждение
            if volume_ratio > 1.2:
                long_score += 8
                long_reasons.append(f"Volume {volume_ratio:.1f}x")
            
            # Kill Zone бонус
            if kill_zone["is_optimal"]:
                long_score += 12
                long_reasons.append(f"Kill Zone: {kill_zone['session']}")
            
            # EMA structure
            if ema_9 > ema_21 > ema_50:
                long_score += 12
                long_reasons.append("EMA bullish alignment")
        
        # ====== SHORT CONDITIONS ======
        
        if htf_bias == "bearish":
            short_score += 20
            short_reasons.append("HTF Bias: Bearish")
            
            # Premium/Discount
            if zone == "premium":
                short_score += 25
                short_reasons.append("Price in Premium Zone (above 50%)")
            elif zone == "equilibrium":
                short_score += 10
            
            # Order Block (Resistance)
            bearish_ob = [ob for ob in order_blocks if ob["type"] == "bearish"]
            if bearish_ob:
                closest_ob = min(bearish_ob, key=lambda x: abs(x["price"] - current_price))
                distance_percent = abs(current_price - closest_ob["price"]) / current_price * 100
                
                if distance_percent < 1.5:
                    short_score += 25
                    entry_zone = closest_ob
                    short_reasons.append(f"Near Bearish OB at ${closest_ob['price']:.0f}")
                elif distance_percent < 3:
                    short_score += 15
                    short_reasons.append(f"Bearish OB above at ${closest_ob['price']:.0f}")
            
            # Structure
            if structure["event"] == "bos_down":
                short_score += 18
                short_reasons.append("Break of Structure DOWN")
            elif structure["event"] == "choch_down":
                short_score += 25
                short_reasons.append("Change of Character to Bearish!")
            
            # RSI подтверждение (не перепродан)
            if rsi > 40:
                short_score += 10
            elif rsi < 30:
                short_score -= 15
                short_reasons.append("⚠️ RSI oversold")
            
            # Volume
            if volume_ratio > 1.2:
                short_score += 8
                short_reasons.append(f"Volume {volume_ratio:.1f}x")
            
            # Kill Zone
            if kill_zone["is_optimal"]:
                short_score += 12
                short_reasons.append(f"Kill Zone: {kill_zone['session']}")
            
            # EMA structure
            if ema_9 < ema_21 < ema_50:
                short_score += 12
                short_reasons.append("EMA bearish alignment")
        
        logger.debug(f"[SMC] {symbol} scores: LONG={long_score}, SHORT={short_score}, HTF={htf_bias}")
        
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
        
        swing_high = tech_data.get("swing_high", current_price * 1.03)
        swing_low = tech_data.get("swing_low", current_price * 0.97)
        
        if direction == SignalDirection.LONG:
            # SL под Order Block или Swing Low
            if entry_zone:
                stop_loss = entry_zone["price"] * 0.995
            else:
                stop_loss = swing_low * 0.998
            
            # TP на Liquidity (Swing High) или ATR-based
            if liquidity.get("buy_side"):
                take_profit = liquidity["buy_side"][0]
            else:
                take_profit = current_price + atr * self.config.take_profit_atr_multiplier
        else:
            if entry_zone:
                stop_loss = entry_zone["price"] * 1.005
            else:
                stop_loss = swing_high * 1.002
            
            if liquidity.get("sell_side"):
                take_profit = liquidity["sell_side"][0]
            else:
                take_profit = current_price - atr * self.config.take_profit_atr_multiplier
        
        rr = self.calculate_risk_reward(current_price, stop_loss, take_profit)
        if rr < 1.8:
            logger.debug(f"[SMC] {symbol} RR too low: {rr:.2f}")
            return None
        
        # Сила
        abs_score = abs(final_score)
        if abs_score >= 75:
            strength = SignalStrength.STRONG
        elif abs_score >= 55:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK
        
        confidence = min(0.85, 0.45 + (abs_score / 160))
        
        logger.info(f"[SMC] {symbol} SIGNAL: {direction.value}, score={final_score}")
        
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
            timeframe="15m/1h",
            reasoning=" | ".join(reasons[:5]),
            indicators_used=["Order Blocks (S/R)", "Premium/Discount", "Structure", "Kill Zones"],
            risk_percent=self.config.default_risk_percent,
            risk_reward_ratio=rr,
            valid_until=datetime.utcnow() + timedelta(hours=4),
            invalidation_price=stop_loss
        )
    
    def _determine_htf_bias(self, tech_data: Dict) -> str:
        """Определить Higher Timeframe Bias"""
        trend_daily = tech_data.get("trend_daily", "neutral")
        trend_4h = tech_data.get("trend_4h", "neutral")
        trend_1h = tech_data.get("trend_1h", tech_data.get("trend", "neutral"))
        
        # Daily имеет приоритет
        if trend_daily == "bullish":
            if trend_4h != "bearish":
                return "bullish"
        elif trend_daily == "bearish":
            if trend_4h != "bullish":
                return "bearish"
        
        # Fallback на EMA200
        current_price = tech_data.get("current_price", 0)
        ema_200 = tech_data.get("ema_200", tech_data.get("ema_long", current_price))
        
        if current_price and ema_200:
            if current_price > ema_200 * 1.02:
                return "bullish"
            elif current_price < ema_200 * 0.98:
                return "bearish"
        
        return "neutral"
    
    def _get_order_blocks(self, tech_data: Dict, current_price: float) -> List[Dict]:
        """Получить Order Blocks (S/R уровни)"""
        order_blocks = []
        
        # Используем Support как Bullish OB
        supports = tech_data.get("support_levels", [])
        for level in supports[:3]:
            if level < current_price:
                order_blocks.append({
                    "type": "bullish",
                    "price": level,
                    "strength": 70
                })
        
        # Используем Resistance как Bearish OB
        resistances = tech_data.get("resistance_levels", [])
        for level in resistances[:3]:
            if level > current_price:
                order_blocks.append({
                    "type": "bearish",
                    "price": level,
                    "strength": 70
                })
        
        # Добавляем EMA200 как ключевой уровень
        ema_200 = tech_data.get("ema_200", 0)
        if ema_200:
            if ema_200 < current_price:
                order_blocks.append({"type": "bullish", "price": ema_200, "strength": 80})
            else:
                order_blocks.append({"type": "bearish", "price": ema_200, "strength": 80})
        
        return order_blocks
    
    def _get_premium_discount(self, tech_data: Dict, current_price: float) -> str:
        """Определить Premium/Discount zone"""
        swing_high = tech_data.get("swing_high", current_price * 1.05)
        swing_low = tech_data.get("swing_low", current_price * 0.95)
        
        if swing_high == swing_low:
            return "equilibrium"
        
        range_size = swing_high - swing_low
        equilibrium = swing_low + range_size * 0.5
        
        if current_price < equilibrium - range_size * 0.1:
            return "discount"
        elif current_price > equilibrium + range_size * 0.1:
            return "premium"
        else:
            return "equilibrium"
    
    def _get_liquidity_targets(self, tech_data: Dict, current_price: float) -> Dict:
        """Получить Liquidity Targets"""
        swing_high = tech_data.get("swing_high", current_price * 1.03)
        swing_low = tech_data.get("swing_low", current_price * 0.97)
        
        # Resistance levels как buy-side liquidity
        resistances = tech_data.get("resistance_levels", [])
        buy_side = [r for r in resistances if r > current_price]
        if swing_high > current_price and swing_high not in buy_side:
            buy_side.append(swing_high)
        buy_side = sorted(buy_side)[:3]
        
        # Support levels как sell-side liquidity
        supports = tech_data.get("support_levels", [])
        sell_side = [s for s in supports if s < current_price]
        if swing_low < current_price and swing_low not in sell_side:
            sell_side.append(swing_low)
        sell_side = sorted(sell_side, reverse=True)[:3]
        
        return {
            "buy_side": buy_side,
            "sell_side": sell_side
        }
    
    def _check_kill_zone(self) -> Dict:
        """Проверить Kill Zone"""
        hour = datetime.utcnow().hour
        
        is_london = self.LONDON_OPEN[0] <= hour < self.LONDON_OPEN[1]
        is_ny = self.NY_OPEN[0] <= hour < self.NY_OPEN[1]
        is_overlap = self.LONDON_CLOSE[0] <= hour < self.LONDON_CLOSE[1]
        
        is_optimal = is_london or is_ny or is_overlap
        
        if is_overlap:
            session = "London/NY Overlap"
        elif is_ny:
            session = "NY Open"
        elif is_london:
            session = "London Open"
        elif 0 <= hour < 8:
            session = "Asian"
        else:
            session = "Off-hours"
        
        return {
            "is_optimal": is_optimal,
            "session": session,
            "hour": hour
        }
    
    def _analyze_structure(self, tech_data: Dict) -> Dict:
        """Анализ структуры рынка"""
        trend = tech_data.get("trend", "neutral")
        price_trend = tech_data.get("price_trend_short", "neutral")
        
        ema_9 = tech_data.get("ema_9", 0)
        ema_21 = tech_data.get("ema_21", 0)
        ema_50 = tech_data.get("ema_50", 0)
        
        event = "none"
        
        # BOS (Break of Structure)
        if ema_9 > ema_21 and price_trend == "up":
            event = "bos_up"
        elif ema_9 < ema_21 and price_trend == "down":
            event = "bos_down"
        
        # ChoCH (Change of Character) - смена тренда
        if trend == "bearish" and ema_9 > ema_21 and price_trend == "up":
            event = "choch_up"
        elif trend == "bullish" and ema_9 < ema_21 and price_trend == "down":
            event = "choch_down"
        
        return {
            "trend": trend,
            "event": event
        }
    
    def get_required_indicators(self) -> List[str]:
        return ["ema_9", "ema_21", "ema_50", "ema_200", "rsi_14", "atr", "support_levels", "resistance_levels", "swing_high", "swing_low"]
    
    def get_required_timeframes(self) -> List[str]:
        return ["15", "60", "240", "D"]
