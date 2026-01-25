"""
Market Regime Detector
Определение текущего режима/состояния рынка
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class MarketRegime(Enum):
    """Режимы рынка"""
    STRONG_UPTREND = "strong_uptrend"      # Сильный восходящий тренд
    UPTREND = "uptrend"                     # Умеренный восходящий тренд
    WEAK_UPTREND = "weak_uptrend"           # Слабый восходящий тренд
    
    STRONG_DOWNTREND = "strong_downtrend"  # Сильный нисходящий тренд
    DOWNTREND = "downtrend"                 # Умеренный нисходящий тренд
    WEAK_DOWNTREND = "weak_downtrend"       # Слабый нисходящий тренд
    
    RANGING = "ranging"                     # Боковик/консолидация
    CHOPPY = "choppy"                       # Пилообразное движение
    
    HIGH_VOLATILITY = "high_volatility"    # Высокая волатильность
    LOW_VOLATILITY = "low_volatility"       # Низкая волатильность
    
    BREAKOUT_UP = "breakout_up"            # Пробой вверх
    BREAKOUT_DOWN = "breakout_down"         # Пробой вниз
    
    MANIPULATION = "manipulation"           # Манипуляция
    UNCERTAIN = "uncertain"                 # Неопределённость


@dataclass
class RegimeAnalysis:
    """Результат анализа режима рынка"""
    primary_regime: MarketRegime
    secondary_regime: Optional[MarketRegime]
    confidence: float  # 0-1
    
    # Детали
    trend_strength: float  # 0-100, ADX-like
    volatility_percentile: float  # 0-100
    volume_profile: str  # "increasing", "decreasing", "stable"
    
    # Рекомендации для стратегий
    recommended_strategies: List[str]
    avoid_strategies: List[str]
    
    # Контекст
    timeframe_alignment: Dict[str, str]  # {"1h": "uptrend", "4h": "ranging", ...}
    key_levels: Dict[str, float]  # {"support": 64000, "resistance": 68000}
    
    reasoning: str


class MarketRegimeDetector:
    """
    Детектор режима рынка
    
    Анализирует:
    1. Тренд (EMA alignment, ADX, price structure)
    2. Волатильность (ATR, Bollinger width, VIX)
    3. Объём (OBV trend, volume profile)
    4. Структуру (HH/HL или LH/LL)
    5. Timeframe alignment
    """
    
    # Какие стратегии работают в каких режимах
    STRATEGY_REGIME_MAP = {
        MarketRegime.STRONG_UPTREND: {
            "recommended": ["SwingStrategy", "HoldStrategy", "SmartMoneyStrategy"],
            "avoid": ["ScalpingStrategy"]
        },
        MarketRegime.UPTREND: {
            "recommended": ["SwingStrategy", "SmartMoneyStrategy", "DivergenceStrategy"],
            "avoid": []
        },
        MarketRegime.WEAK_UPTREND: {
            "recommended": ["DivergenceStrategy", "SmartMoneyStrategy"],
            "avoid": ["HoldStrategy"]
        },
        MarketRegime.STRONG_DOWNTREND: {
            "recommended": ["SwingStrategy", "SmartMoneyStrategy"],
            "avoid": ["HoldStrategy", "ScalpingStrategy"]
        },
        MarketRegime.DOWNTREND: {
            "recommended": ["SwingStrategy", "SmartMoneyStrategy", "DivergenceStrategy"],
            "avoid": []
        },
        MarketRegime.WEAK_DOWNTREND: {
            "recommended": ["DivergenceStrategy", "SmartMoneyStrategy"],
            "avoid": ["HoldStrategy"]
        },
        MarketRegime.RANGING: {
            "recommended": ["DivergenceStrategy", "ScalpingStrategy"],
            "avoid": ["SwingStrategy", "HoldStrategy"]
        },
        MarketRegime.CHOPPY: {
            "recommended": [],
            "avoid": ["ScalpingStrategy", "SwingStrategy"]
        },
        MarketRegime.HIGH_VOLATILITY: {
            "recommended": ["SmartMoneyStrategy"],
            "avoid": ["ScalpingStrategy", "SwingStrategy"]
        },
        MarketRegime.LOW_VOLATILITY: {
            "recommended": ["ScalpingStrategy"],
            "avoid": ["HoldStrategy"]
        },
        MarketRegime.BREAKOUT_UP: {
            "recommended": ["SwingStrategy", "SmartMoneyStrategy"],
            "avoid": ["DivergenceStrategy"]
        },
        MarketRegime.BREAKOUT_DOWN: {
            "recommended": ["SwingStrategy", "SmartMoneyStrategy"],
            "avoid": ["DivergenceStrategy"]
        },
        MarketRegime.MANIPULATION: {
            "recommended": ["SmartMoneyStrategy"],
            "avoid": ["ScalpingStrategy", "SwingStrategy", "DivergenceStrategy"]
        },
        MarketRegime.UNCERTAIN: {
            "recommended": [],
            "avoid": ["ScalpingStrategy", "SwingStrategy", "HoldStrategy"]
        }
    }
    
    def __init__(self):
        self.data_provider = None
    
    async def detect(self, symbol: str, technical_data: Dict) -> RegimeAnalysis:
        """Определить текущий режим рынка"""
        logger.info(f"Detecting market regime for {symbol}")
        
        try:
            tech = technical_data.get("data", {})
            
            # 1. Анализ тренда
            trend_analysis = self._analyze_trend(tech)
            
            # 2. Анализ волатильности
            volatility_analysis = self._analyze_volatility(tech)
            
            # 3. Анализ структуры
            structure_analysis = self._analyze_structure(tech)
            
            # 4. Анализ объёма
            volume_analysis = self._analyze_volume(tech)
            
            # 5. Timeframe alignment
            tf_alignment = self._analyze_timeframe_alignment(tech)
            
            # 6. Определяем primary regime
            primary_regime, secondary_regime, confidence = self._determine_regime(
                trend_analysis,
                volatility_analysis,
                structure_analysis,
                volume_analysis,
                tf_alignment
            )
            
            # 7. Получаем рекомендации
            strategy_map = self.STRATEGY_REGIME_MAP.get(primary_regime, {})
            recommended = strategy_map.get("recommended", [])
            avoid = strategy_map.get("avoid", [])
            
            # 8. Ключевые уровни
            key_levels = self._extract_key_levels(tech)
            
            # 9. Генерируем reasoning
            reasoning = self._generate_reasoning(
                primary_regime, secondary_regime, 
                trend_analysis, volatility_analysis, structure_analysis
            )
            
            return RegimeAnalysis(
                primary_regime=primary_regime,
                secondary_regime=secondary_regime,
                confidence=confidence,
                trend_strength=trend_analysis["strength"],
                volatility_percentile=volatility_analysis["percentile"],
                volume_profile=volume_analysis["profile"],
                recommended_strategies=recommended,
                avoid_strategies=avoid,
                timeframe_alignment=tf_alignment,
                key_levels=key_levels,
                reasoning=reasoning
            )
            
        except Exception as e:
            logger.error(f"Market regime detection error: {e}")
            return self._default_regime()
    
    def _analyze_trend(self, tech: Dict) -> Dict:
        """Анализ тренда"""
        
        ema_21 = tech.get("ema_21", tech.get("ema_short", 0))
        ema_50 = tech.get("ema_50", tech.get("ema_medium", 0))
        ema_200 = tech.get("ema_200", tech.get("ema_long", 0))
        current_price = tech.get("current_price", tech.get("price", ema_21))
        
        # ADX (сила тренда)
        adx = tech.get("adx", 25)
        
        # Определяем направление
        if ema_21 > ema_50 > ema_200 and current_price > ema_21:
            direction = "bullish"
            alignment_score = 100
        elif ema_21 > ema_50 and current_price > ema_50:
            direction = "bullish"
            alignment_score = 70
        elif ema_21 < ema_50 < ema_200 and current_price < ema_21:
            direction = "bearish"
            alignment_score = 100
        elif ema_21 < ema_50 and current_price < ema_50:
            direction = "bearish"
            alignment_score = 70
        else:
            direction = "neutral"
            alignment_score = 30
        
        # Сила тренда
        if adx >= 40:
            strength = 90
            strength_label = "strong"
        elif adx >= 25:
            strength = 60
            strength_label = "moderate"
        elif adx >= 15:
            strength = 30
            strength_label = "weak"
        else:
            strength = 10
            strength_label = "none"
        
        return {
            "direction": direction,
            "strength": strength,
            "strength_label": strength_label,
            "adx": adx,
            "alignment_score": alignment_score
        }
    
    def _analyze_volatility(self, tech: Dict) -> Dict:
        """Анализ волатильности"""
        
        atr_percent = tech.get("atr_percent", 2)
        bb_width = tech.get("bb_width", 0)
        
        if atr_percent > 4:
            percentile = 95
            level = "extreme"
        elif atr_percent > 3:
            percentile = 80
            level = "high"
        elif atr_percent > 2:
            percentile = 60
            level = "elevated"
        elif atr_percent > 1:
            percentile = 40
            level = "normal"
        else:
            percentile = 20
            level = "low"
        
        return {
            "percentile": percentile,
            "level": level,
            "atr_percent": atr_percent,
            "bb_width": bb_width
        }
    
    def _analyze_structure(self, tech: Dict) -> Dict:
        """Анализ структуры рынка (HH/HL/LH/LL)"""
        
        swing_high = tech.get("swing_high", 0)
        swing_low = tech.get("swing_low", 0)
        prev_swing_high = tech.get("prev_swing_high", swing_high)
        prev_swing_low = tech.get("prev_swing_low", swing_low)
        
        higher_high = swing_high > prev_swing_high if prev_swing_high else False
        higher_low = swing_low > prev_swing_low if prev_swing_low else False
        lower_high = swing_high < prev_swing_high if prev_swing_high else False
        lower_low = swing_low < prev_swing_low if prev_swing_low else False
        
        if higher_high and higher_low:
            structure = "bullish"
        elif lower_high and lower_low:
            structure = "bearish"
        elif higher_high and lower_low:
            structure = "expanding"
        elif lower_high and higher_low:
            structure = "contracting"
        else:
            structure = "mixed"
        
        return {
            "structure": structure,
            "higher_high": higher_high,
            "higher_low": higher_low,
            "lower_high": lower_high,
            "lower_low": lower_low
        }
    
    def _analyze_volume(self, tech: Dict) -> Dict:
        """Анализ объёма"""
        
        volume_ratio = tech.get("volume_ratio", 1)
        obv_trend = tech.get("obv_trend", "neutral")
        
        if volume_ratio > 2:
            profile = "spike"
        elif volume_ratio > 1.3:
            profile = "increasing"
        elif volume_ratio < 0.7:
            profile = "decreasing"
        else:
            profile = "stable"
        
        return {
            "profile": profile,
            "ratio": volume_ratio,
            "obv_trend": obv_trend
        }
    
    def _analyze_timeframe_alignment(self, tech: Dict) -> Dict:
        """Анализ выравнивания таймфреймов"""
        return {
            "1h": tech.get("trend_1h", tech.get("trend", "neutral")),
            "4h": tech.get("trend_4h", "neutral"),
            "1d": tech.get("trend_daily", "neutral")
        }
    
    def _determine_regime(
        self,
        trend: Dict,
        volatility: Dict,
        structure: Dict,
        volume: Dict,
        tf_alignment: Dict
    ) -> Tuple[MarketRegime, Optional[MarketRegime], float]:
        """Определить финальный режим"""
        
        primary = MarketRegime.UNCERTAIN
        secondary = None
        confidence = 0.5
        
        trend_dir = trend["direction"]
        trend_strength = trend["strength_label"]
        vol_level = volatility["level"]
        struct = structure["structure"]
        
        # === ТРЕНДОВЫЕ РЕЖИМЫ ===
        
        if trend_dir == "bullish":
            if trend_strength == "strong":
                primary = MarketRegime.STRONG_UPTREND
                confidence = 0.85
            elif trend_strength == "moderate":
                primary = MarketRegime.UPTREND
                confidence = 0.75
            elif trend_strength == "weak":
                primary = MarketRegime.WEAK_UPTREND
                confidence = 0.6
        
        elif trend_dir == "bearish":
            if trend_strength == "strong":
                primary = MarketRegime.STRONG_DOWNTREND
                confidence = 0.85
            elif trend_strength == "moderate":
                primary = MarketRegime.DOWNTREND
                confidence = 0.75
            elif trend_strength == "weak":
                primary = MarketRegime.WEAK_DOWNTREND
                confidence = 0.6
        
        # === БОКОВЫЕ РЕЖИМЫ ===
        
        elif trend_dir == "neutral" or trend_strength == "none":
            if struct == "contracting":
                primary = MarketRegime.RANGING
                confidence = 0.7
            elif struct == "mixed":
                primary = MarketRegime.CHOPPY
                confidence = 0.6
            else:
                primary = MarketRegime.RANGING
                confidence = 0.5
        
        # === ВОЛАТИЛЬНОСТЬ КАК SECONDARY ===
        
        if vol_level == "extreme":
            secondary = MarketRegime.HIGH_VOLATILITY
            confidence *= 0.9
        elif vol_level == "high":
            secondary = MarketRegime.HIGH_VOLATILITY
        elif vol_level == "low":
            secondary = MarketRegime.LOW_VOLATILITY
        
        # === ПРОБОИ ===
        
        if struct == "expanding" and volume["profile"] == "spike":
            if trend_dir == "bullish":
                primary = MarketRegime.BREAKOUT_UP
                confidence = 0.7
            elif trend_dir == "bearish":
                primary = MarketRegime.BREAKOUT_DOWN
                confidence = 0.7
        
        # === TIMEFRAME ALIGNMENT влияет на confidence ===
        
        tf_bullish = sum(1 for v in tf_alignment.values() if v == "bullish")
        tf_bearish = sum(1 for v in tf_alignment.values() if v == "bearish")
        
        if primary in [MarketRegime.STRONG_UPTREND, MarketRegime.UPTREND]:
            if tf_bullish >= 2:
                confidence = min(0.95, confidence + 0.1)
            elif tf_bearish >= 1:
                confidence = max(0.4, confidence - 0.15)
        
        if primary in [MarketRegime.STRONG_DOWNTREND, MarketRegime.DOWNTREND]:
            if tf_bearish >= 2:
                confidence = min(0.95, confidence + 0.1)
            elif tf_bullish >= 1:
                confidence = max(0.4, confidence - 0.15)
        
        return primary, secondary, confidence
    
    def _extract_key_levels(self, tech: Dict) -> Dict[str, float]:
        """Извлечь ключевые уровни"""
        
        supports = tech.get("support_levels", [])
        resistances = tech.get("resistance_levels", [])
        
        return {
            "support_1": supports[0] if len(supports) > 0 else 0,
            "support_2": supports[1] if len(supports) > 1 else 0,
            "resistance_1": resistances[0] if len(resistances) > 0 else 0,
            "resistance_2": resistances[1] if len(resistances) > 1 else 0,
            "pivot": tech.get("pivot", 0)
        }
    
    def _generate_reasoning(
        self,
        primary: MarketRegime,
        secondary: Optional[MarketRegime],
        trend: Dict,
        volatility: Dict,
        structure: Dict
    ) -> str:
        """Генерировать объяснение режима"""
        
        parts = []
        
        regime_descriptions = {
            MarketRegime.STRONG_UPTREND: "🟢 СИЛЬНЫЙ ВОСХОДЯЩИЙ ТРЕНД - все EMA выровнены вверх, ADX высокий",
            MarketRegime.UPTREND: "🟢 Восходящий тренд - EMA указывают вверх",
            MarketRegime.WEAK_UPTREND: "🟡 Слабый восходящий тренд - направление вверх, но сила слабая",
            MarketRegime.STRONG_DOWNTREND: "🔴 СИЛЬНЫЙ НИСХОДЯЩИЙ ТРЕНД - все EMA выровнены вниз",
            MarketRegime.DOWNTREND: "🔴 Нисходящий тренд - EMA указывают вниз",
            MarketRegime.WEAK_DOWNTREND: "🟡 Слабый нисходящий тренд",
            MarketRegime.RANGING: "📊 БОКОВИК - цена в диапазоне, тренд отсутствует",
            MarketRegime.CHOPPY: "⚡ ПИЛА - хаотичное движение, сложно торговать",
            MarketRegime.HIGH_VOLATILITY: "🌪️ ВЫСОКАЯ ВОЛАТИЛЬНОСТЬ - широкие движения",
            MarketRegime.LOW_VOLATILITY: "😴 НИЗКАЯ ВОЛАТИЛЬНОСТЬ - узкий диапазон",
            MarketRegime.BREAKOUT_UP: "🚀 ПРОБОЙ ВВЕРХ - выход из консолидации",
            MarketRegime.BREAKOUT_DOWN: "📉 ПРОБОЙ ВНИЗ - выход из консолидации",
            MarketRegime.MANIPULATION: "⚠️ МАНИПУЛЯЦИЯ - подозрительная активность",
            MarketRegime.UNCERTAIN: "❓ НЕОПРЕДЕЛЁННОСТЬ - нет чёткого режима"
        }
        
        parts.append(regime_descriptions.get(primary, str(primary)))
        parts.append(f"Сила тренда: ADX = {trend['adx']:.0f} ({trend['strength_label']})")
        parts.append(f"Волатильность: {volatility['atr_percent']:.1f}% ATR ({volatility['level']})")
        parts.append(f"Структура: {structure['structure']}")
        
        if secondary:
            parts.append(f"Вторичный режим: {secondary.value}")
        
        return "\n".join(parts)
    
    def _default_regime(self) -> RegimeAnalysis:
        """Режим по умолчанию при ошибке"""
        return RegimeAnalysis(
            primary_regime=MarketRegime.UNCERTAIN,
            secondary_regime=None,
            confidence=0.3,
            trend_strength=25,
            volatility_percentile=50,
            volume_profile="stable",
            recommended_strategies=[],
            avoid_strategies=["ScalpingStrategy"],
            timeframe_alignment={},
            key_levels={},
            reasoning="Недостаточно данных для определения режима"
        )


# Глобальный instance
market_regime_detector = MarketRegimeDetector()
