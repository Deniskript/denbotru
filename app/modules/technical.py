"""
Technical Analysis Module - Multi-Timeframe Deep Analysis
Анализ на 6 таймфреймах с 15+ индикаторами
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import numpy as np

from .base import BaseModule, Signal, SignalType

logger = logging.getLogger(__name__)


class Timeframe(Enum):
    M1 = "1"      # 1 минута - для скальпинга
    M5 = "5"      # 5 минут
    M15 = "15"    # 15 минут
    H1 = "60"     # 1 час
    H4 = "240"    # 4 часа
    D1 = "D"      # 1 день


class SignalStrength(Enum):
    STRONG_BUY = "strong_buy"
    BUY = "buy"
    WEAK_BUY = "weak_buy"
    NEUTRAL = "neutral"
    WEAK_SELL = "weak_sell"
    SELL = "sell"
    STRONG_SELL = "strong_sell"


@dataclass
class IndicatorResult:
    name: str
    value: float
    signal: SignalStrength
    weight: float = 1.0
    description: str = ""


@dataclass
class TimeframeAnalysis:
    timeframe: Timeframe
    trend: str  # "bullish", "bearish", "neutral"
    strength: float  # 0-100
    indicators: List[IndicatorResult] = field(default_factory=list)
    support_levels: List[float] = field(default_factory=list)
    resistance_levels: List[float] = field(default_factory=list)
    patterns: List[str] = field(default_factory=list)
    extended_data: Dict = field(default_factory=dict)  # Расширенные данные для стратегий


class TechnicalModule(BaseModule):
    """
    Продвинутый технический анализ на множественных таймфреймах
    """
    
    name = "technical"
    weight = 0.30
    
    # Веса таймфреймов для разных режимов
    TIMEFRAME_WEIGHTS = {
        "SCALPING": {
            Timeframe.M1: 0.30,
            Timeframe.M5: 0.30,
            Timeframe.M15: 0.20,
            Timeframe.H1: 0.15,
            Timeframe.H4: 0.05,
            Timeframe.D1: 0.00
        },
        "SWING": {
            Timeframe.M1: 0.05,
            Timeframe.M5: 0.10,
            Timeframe.M15: 0.15,
            Timeframe.H1: 0.30,
            Timeframe.H4: 0.25,
            Timeframe.D1: 0.15
        },
        "HOLD": {
            Timeframe.M1: 0.00,
            Timeframe.M5: 0.00,
            Timeframe.M15: 0.05,
            Timeframe.H1: 0.15,
            Timeframe.H4: 0.30,
            Timeframe.D1: 0.50
        }
    }
    
    # Веса индикаторов
    INDICATOR_WEIGHTS = {
        "rsi": 1.5,
        "macd": 1.5,
        "ema_cross": 1.3,
        "bollinger": 1.2,
        "volume": 1.4,
        "atr": 0.8,
        "stochastic": 1.1,
        "adx": 1.2,
        "mfi": 1.0,
        "cci": 0.9,
        "williams_r": 0.9,
        "obv": 1.0,
        "pivot_points": 1.2
    }
    
    def __init__(self, data_provider=None):
        self.data_provider = data_provider
        self.trading_mode = "SWING"
        # Хранение предыдущих значений для дивергенций
        self._prev_values: Dict[str, Dict] = {}  # {symbol: {rsi_14: x, macd_hist: y, ...}}
    
    async def analyze(self, symbol: str, trading_mode: str = None) -> Signal:
        """
        Полный технический анализ - возвращает Signal для совместимости
        """
        if trading_mode:
            self.trading_mode = trading_mode
        
        result = await self.deep_analyze(symbol, self.trading_mode)
        
        # Конвертируем в Signal
        if result["signal_type"] == "bullish":
            signal_type = SignalType.BULLISH
        elif result["signal_type"] == "bearish":
            signal_type = SignalType.BEARISH
        else:
            signal_type = SignalType.NEUTRAL
        
        return Signal(
            source=self.name,
            symbol=symbol,
            signal_type=signal_type,
            confidence=result["confidence"],
            reason=result.get("recommendation", "HOLD"),
            data=result.get("data", {})
        )
    
    async def get_data(self, symbol: str) -> Dict[str, Any]:
        """Получить сырые данные для анализа"""
        result = await self.deep_analyze(symbol, self.trading_mode)
        return result.get("data", {})
    
    async def deep_analyze(self, symbol: str, trading_mode: str = "SWING") -> Dict:
        """
        Глубокий технический анализ на всех таймфреймах
        """
        logger.info(f"Starting deep technical analysis for {symbol}, mode={trading_mode}")
        
        # Получаем провайдер если не передан
        if not self.data_provider:
            from app.services.data_providers.bybit import BybitProvider
            self.data_provider = BybitProvider()
        
        try:
            # Анализ на каждом таймфрейме параллельно
            timeframes_to_analyze = self._get_timeframes_for_mode(trading_mode)
            
            tasks = [
                self._analyze_timeframe(symbol, tf)
                for tf in timeframes_to_analyze
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Фильтруем ошибки
            tf_analyses = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"Timeframe {timeframes_to_analyze[i].value} error: {result}")
                elif result:
                    tf_analyses.append(result)
            
            if not tf_analyses:
                return self._empty_result()
            
            # Агрегируем результаты
            final_result = self._aggregate_timeframes(tf_analyses, trading_mode)
            
            logger.info(f"Technical analysis complete: {final_result['signal_type']}, score={final_result['score']:.1f}")
            
            return final_result
            
        except Exception as e:
            logger.error(f"Technical analysis error: {e}")
            return self._empty_result()
        finally:
            # Закрываем сессию если мы её создали
            if self.data_provider and hasattr(self.data_provider, 'close'):
                try:
                    await self.data_provider.close()
                except Exception:
                    pass
    
    def _get_timeframes_for_mode(self, mode: str) -> List[Timeframe]:
        """Получить таймфреймы для режима"""
        weights = self.TIMEFRAME_WEIGHTS.get(mode, self.TIMEFRAME_WEIGHTS["SWING"])
        return [tf for tf, weight in weights.items() if weight > 0]
    
    async def _analyze_timeframe(self, symbol: str, timeframe: Timeframe) -> Optional[TimeframeAnalysis]:
        """Анализ одного таймфрейма"""
        logger.debug(f"Analyzing {symbol} on {timeframe.value}")
        
        try:
            # Получить свечи
            limit = 200 if timeframe in [Timeframe.H4, Timeframe.D1] else 100
            klines = await self.data_provider.get_klines(
                symbol=symbol,
                interval=timeframe.value,
                limit=limit
            )
            
            if not klines or len(klines) < 30:
                logger.warning(f"Not enough klines for {symbol} on {timeframe.value}: {len(klines) if klines else 0}")
                return TimeframeAnalysis(
                    timeframe=timeframe,
                    trend="neutral",
                    strength=50
                )
            
            # Преобразуем в numpy arrays
            closes = np.array([float(k.get('close', 0)) for k in klines])
            highs = np.array([float(k.get('high', 0)) for k in klines])
            lows = np.array([float(k.get('low', 0)) for k in klines])
            opens = np.array([float(k.get('open', 0)) for k in klines])
            volumes = np.array([float(k.get('volume', 0)) for k in klines])
            
            current_price = closes[-1]
            
            # Рассчитываем все индикаторы
            indicators = []
            
            # 1. RSI (несколько периодов)
            rsi_14 = self._calculate_rsi(closes, 14)
            rsi_7 = self._calculate_rsi(closes, 7)
            
            indicators.append(IndicatorResult(
                name="RSI 14",
                value=rsi_14,
                signal=self._rsi_signal(rsi_14),
                weight=self.INDICATOR_WEIGHTS["rsi"],
                description=self._rsi_description(rsi_14)
            ))
            
            indicators.append(IndicatorResult(
                name="RSI 7",
                value=rsi_7,
                signal=self._rsi_signal(rsi_7),
                weight=self.INDICATOR_WEIGHTS["rsi"] * 0.7,
                description=f"Быстрый RSI: {rsi_7:.1f}"
            ))
            
            # 2. MACD
            macd_line, signal_line, histogram = self._calculate_macd(closes)
            macd_signal = self._macd_signal(macd_line, signal_line, histogram)
            
            indicators.append(IndicatorResult(
                name="MACD",
                value=histogram,
                signal=macd_signal,
                weight=self.INDICATOR_WEIGHTS["macd"],
                description=self._macd_description(macd_line, signal_line, histogram)
            ))
            
            # 3. EMA Crossovers
            ema_9 = self._calculate_ema(closes, 9)
            ema_21 = self._calculate_ema(closes, 21)
            ema_50 = self._calculate_ema(closes, 50)
            ema_100 = self._calculate_ema(closes, 100) if len(closes) >= 100 else ema_50
            ema_200 = self._calculate_ema(closes, 200) if len(closes) >= 200 else None
            
            ema_result = self._ema_analysis(current_price, ema_9, ema_21, ema_50, ema_100, ema_200)
            
            indicators.append(IndicatorResult(
                name="EMA Analysis",
                value=ema_result['score'],
                signal=ema_result['signal'],
                weight=self.INDICATOR_WEIGHTS["ema_cross"],
                description=ema_result['description']
            ))
            
            # 4. Bollinger Bands
            bb_upper, bb_middle, bb_lower = self._calculate_bollinger(closes, 20, 2)
            bb_result = self._bollinger_analysis(current_price, bb_upper, bb_middle, bb_lower)
            
            indicators.append(IndicatorResult(
                name="Bollinger Bands",
                value=bb_result['position'],
                signal=bb_result['signal'],
                weight=self.INDICATOR_WEIGHTS["bollinger"],
                description=bb_result['description']
            ))
            
            # 5. Volume Analysis
            volume_result = self._volume_analysis(volumes, closes)
            
            indicators.append(IndicatorResult(
                name="Volume",
                value=volume_result['ratio'],
                signal=volume_result['signal'],
                weight=self.INDICATOR_WEIGHTS["volume"],
                description=volume_result['description']
            ))
            
            # 6. ATR (Volatility)
            atr = self._calculate_atr(highs, lows, closes, 14)
            atr_percent = (atr / current_price) * 100 if current_price > 0 else 0
            
            indicators.append(IndicatorResult(
                name="ATR",
                value=atr,
                signal=SignalStrength.NEUTRAL,
                weight=self.INDICATOR_WEIGHTS["atr"],
                description=f"Волатильность: {atr_percent:.2f}% ({'высокая' if atr_percent > 3 else 'нормальная' if atr_percent > 1.5 else 'низкая'})"
            ))
            
            # 7. Stochastic
            stoch_k, stoch_d = self._calculate_stochastic(highs, lows, closes, 14, 3)
            stoch_signal = self._stochastic_signal(stoch_k, stoch_d)
            
            indicators.append(IndicatorResult(
                name="Stochastic",
                value=stoch_k,
                signal=stoch_signal,
                weight=self.INDICATOR_WEIGHTS["stochastic"],
                description=self._stochastic_description(stoch_k, stoch_d)
            ))
            
            # 8. ADX
            adx = self._calculate_adx(highs, lows, closes, 14)
            
            indicators.append(IndicatorResult(
                name="ADX",
                value=adx,
                signal=SignalStrength.NEUTRAL,
                weight=self.INDICATOR_WEIGHTS["adx"],
                description=f"Сила тренда: {adx:.1f} ({'сильный' if adx > 25 else 'слабый'})"
            ))
            
            # 9. MFI
            mfi = self._calculate_mfi(highs, lows, closes, volumes, 14)
            
            indicators.append(IndicatorResult(
                name="MFI",
                value=mfi,
                signal=self._mfi_signal(mfi),
                weight=self.INDICATOR_WEIGHTS["mfi"],
                description=f"Money Flow: {mfi:.1f}"
            ))
            
            # 10. CCI
            cci = self._calculate_cci(highs, lows, closes, 20)
            
            indicators.append(IndicatorResult(
                name="CCI",
                value=cci,
                signal=self._cci_signal(cci),
                weight=self.INDICATOR_WEIGHTS["cci"],
                description=f"CCI: {cci:.1f}"
            ))
            
            # 11. Williams %R
            williams_r = self._calculate_williams_r(highs, lows, closes, 14)
            
            indicators.append(IndicatorResult(
                name="Williams %R",
                value=williams_r,
                signal=self._williams_signal(williams_r),
                weight=self.INDICATOR_WEIGHTS["williams_r"],
                description=f"Williams %R: {williams_r:.1f}"
            ))
            
            # 12. OBV
            obv_trend = self._calculate_obv_trend(closes, volumes)
            
            indicators.append(IndicatorResult(
                name="OBV",
                value=obv_trend['slope'],
                signal=obv_trend['signal'],
                weight=self.INDICATOR_WEIGHTS["obv"],
                description=obv_trend['description']
            ))
            
            # 13. Pivot Points
            pivots = self._calculate_pivot_points(highs, lows, closes)
            
            indicators.append(IndicatorResult(
                name="Pivot Points",
                value=pivots['position_score'],
                signal=pivots['signal'],
                weight=self.INDICATOR_WEIGHTS["pivot_points"],
                description=pivots['description']
            ))
            
            # Уровни поддержки/сопротивления
            support_levels = self._find_support_levels(lows, closes, current_price)
            resistance_levels = self._find_resistance_levels(highs, closes, current_price)
            
            # Свечные паттерны
            patterns = self._find_candlestick_patterns(opens, highs, lows, closes)
            
            # ============ СОХРАНЯЕМ ВСЕ ДАННЫЕ ДЛЯ СТРАТЕГИЙ ============
            
            # VWAP
            vwap = self._calculate_vwap(highs, lows, closes, volumes)
            
            # Swing High/Low (последние 20 свечей)
            swing_high = float(np.max(highs[-20:])) if len(highs) >= 20 else float(np.max(highs))
            swing_low = float(np.min(lows[-20:])) if len(lows) >= 20 else float(np.min(lows))
            
            # Price trend short (последние 5 свечей)
            if len(closes) >= 5:
                price_change_5 = (closes[-1] - closes[-5]) / closes[-5] * 100
                if price_change_5 > 1:
                    price_trend_short = "up"
                elif price_change_5 < -1:
                    price_trend_short = "down"
                else:
                    price_trend_short = "neutral"
            else:
                price_trend_short = "neutral"
            
            # OBV trend как string
            obv_result = self._calculate_obv_trend(closes, volumes)
            if obv_result['slope'] > 0.1:
                obv_trend_str = "up"
            elif obv_result['slope'] < -0.1:
                obv_trend_str = "down"
            else:
                obv_trend_str = "neutral"
            
            # Получаем предыдущие значения для этого символа
            prev = self._prev_values.get(symbol, {})
            
            # Сохраняем текущие как предыдущие для следующего вызова
            self._prev_values[symbol] = {
                "rsi_14": rsi_14,
                "rsi_7": rsi_7,
                "macd_histogram": histogram,
                "obv_slope": obv_result['slope'],
                "price": current_price
            }
            
            # Предыдущие значения (или текущие если первый вызов)
            rsi_14_prev = prev.get("rsi_14", rsi_14)
            rsi_7_prev = prev.get("rsi_7", rsi_7)
            macd_histogram_prev = prev.get("macd_histogram", histogram)
            
            # Формируем расширенные данные для TimeframeAnalysis
            extended_data = {
                # Цена
                "current_price": current_price,
                "price_trend_short": price_trend_short,
                "swing_high": swing_high,
                "swing_low": swing_low,
                
                # VWAP
                "vwap": vwap,
                "vwap_distance_percent": ((current_price - vwap) / vwap * 100) if vwap else 0,
                
                # RSI
                "rsi_14": rsi_14,
                "rsi_14_prev": rsi_14_prev,
                "rsi_7": rsi_7,
                "rsi_7_prev": rsi_7_prev,
                
                # MACD
                "macd_line": macd_line,
                "macd_signal": signal_line,
                "macd_histogram": histogram,
                "macd_histogram_prev": macd_histogram_prev,
                
                # EMA (все отдельно)
                "ema_9": ema_9,
                "ema_21": ema_21,
                "ema_50": ema_50,
                "ema_100": ema_100,
                "ema_200": ema_200 if ema_200 else ema_100,
                
                # Bollinger
                "bb_upper": bb_upper,
                "bb_middle": bb_middle,
                "bb_lower": bb_lower,
                
                # Volume
                "volume_ratio": volume_result['ratio'],
                "volume_signal": volume_result['signal'].value,
                
                # ATR
                "atr": atr,
                "atr_percent": atr_percent,
                
                # Stochastic
                "stoch_k": stoch_k,
                "stoch_d": stoch_d,
                
                # ADX
                "adx": adx,
                
                # MFI
                "mfi": mfi,
                
                # OBV
                "obv_trend": obv_trend_str,  # STRING для стратегий
                "obv_slope": obv_result['slope'],
                
                # Pivot Points
                "pivot": pivots.get('pivot', 0),
                "pivot_r1": pivots.get('r1', 0),
                "pivot_r2": pivots.get('r2', 0),
                "pivot_s1": pivots.get('s1', 0),
                "pivot_s2": pivots.get('s2', 0),
            }
            
            # Определяем тренд и силу
            trend, strength = self._determine_trend(indicators, adx)
            
            # Создаём TimeframeAnalysis с расширенными данными
            analysis = TimeframeAnalysis(
                timeframe=timeframe,
                trend=trend,
                strength=strength,
                indicators=indicators,
                support_levels=support_levels,
                resistance_levels=resistance_levels,
                patterns=patterns,
                extended_data=extended_data
            )
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing {symbol} on {timeframe.value}: {e}")
            return None
    
    # ==================== ИНДИКАТОРЫ ====================
    
    def _calculate_rsi(self, closes: np.ndarray, period: int) -> float:
        """RSI calculation"""
        if len(closes) < period + 1:
            return 50.0
        
        deltas = np.diff(closes)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return float(rsi)
    
    def _rsi_signal(self, rsi: float) -> SignalStrength:
        """RSI signal"""
        if rsi <= 20:
            return SignalStrength.STRONG_BUY
        elif rsi <= 30:
            return SignalStrength.BUY
        elif rsi <= 40:
            return SignalStrength.WEAK_BUY
        elif rsi <= 60:
            return SignalStrength.NEUTRAL
        elif rsi <= 70:
            return SignalStrength.WEAK_SELL
        elif rsi <= 80:
            return SignalStrength.SELL
        else:
            return SignalStrength.STRONG_SELL
    
    def _rsi_description(self, rsi: float) -> str:
        """RSI description"""
        if rsi <= 30:
            return f"RSI {rsi:.1f} - Перепроданность, возможен отскок"
        elif rsi >= 70:
            return f"RSI {rsi:.1f} - Перекупленность, возможна коррекция"
        else:
            return f"RSI {rsi:.1f} - Нейтральная зона"
    
    def _calculate_macd(self, closes: np.ndarray, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[float, float, float]:
        """MACD calculation"""
        if len(closes) < slow:
            return 0.0, 0.0, 0.0
        
        ema_fast = self._calculate_ema(closes, fast)
        ema_slow = self._calculate_ema(closes, slow)
        
        macd_line = ema_fast - ema_slow
        
        # Signal line
        macd_values = []
        for i in range(slow - 1, len(closes)):
            ema_f = self._calculate_ema(closes[:i+1], fast)
            ema_s = self._calculate_ema(closes[:i+1], slow)
            macd_values.append(ema_f - ema_s)
        
        if len(macd_values) >= signal:
            signal_line = self._calculate_ema(np.array(macd_values), signal)
        else:
            signal_line = macd_line
        
        histogram = macd_line - signal_line
        
        return macd_line, signal_line, histogram
    
    def _macd_signal(self, macd_line: float, signal_line: float, histogram: float) -> SignalStrength:
        """MACD signal"""
        if macd_line > signal_line and histogram > 0:
            if histogram > abs(macd_line) * 0.1:
                return SignalStrength.STRONG_BUY
            return SignalStrength.BUY
        elif macd_line < signal_line and histogram < 0:
            if abs(histogram) > abs(macd_line) * 0.1:
                return SignalStrength.STRONG_SELL
            return SignalStrength.SELL
        else:
            return SignalStrength.NEUTRAL
    
    def _macd_description(self, macd_line: float, signal_line: float, histogram: float) -> str:
        """MACD description"""
        if macd_line > signal_line:
            trend = "бычий"
        else:
            trend = "медвежий"
        
        hist_dir = "растёт" if histogram > 0 else "падает"
        return f"MACD {trend}, гистограмма {hist_dir}"
    
    def _calculate_ema(self, data: np.ndarray, period: int) -> float:
        """EMA calculation"""
        if len(data) < period:
            return float(data[-1]) if len(data) > 0 else 0.0
        
        multiplier = 2 / (period + 1)
        ema = float(data[0])
        
        for price in data[1:]:
            ema = (float(price) * multiplier) + (ema * (1 - multiplier))
        
        return ema
    
    def _ema_analysis(self, price: float, ema_9: float, ema_21: float, ema_50: float, ema_100: float, ema_200: Optional[float]) -> Dict:
        """EMA analysis"""
        score = 0
        signals = []
        
        if price > ema_9:
            score += 1
            signals.append("цена > EMA9")
        else:
            score -= 1
        
        if price > ema_21:
            score += 1
        else:
            score -= 1
        
        if price > ema_50:
            score += 2
            signals.append("цена > EMA50")
        else:
            score -= 2
        
        if ema_200:
            if price > ema_200:
                score += 2
                signals.append("выше EMA200")
            else:
                score -= 2
                signals.append("ниже EMA200")
        
        # EMA alignment
        if ema_9 > ema_21 > ema_50:
            score += 2
            signals.append("EMA бычий порядок")
        elif ema_9 < ema_21 < ema_50:
            score -= 2
            signals.append("EMA медвежий порядок")
        
        # Signal
        if score >= 5:
            signal = SignalStrength.STRONG_BUY
        elif score >= 3:
            signal = SignalStrength.BUY
        elif score >= 1:
            signal = SignalStrength.WEAK_BUY
        elif score <= -5:
            signal = SignalStrength.STRONG_SELL
        elif score <= -3:
            signal = SignalStrength.SELL
        elif score <= -1:
            signal = SignalStrength.WEAK_SELL
        else:
            signal = SignalStrength.NEUTRAL
        
        return {
            "score": score,
            "signal": signal,
            "description": ", ".join(signals[:3])
        }
    
    def _calculate_bollinger(self, closes: np.ndarray, period: int = 20, std_dev: int = 2) -> Tuple[float, float, float]:
        """Bollinger Bands"""
        if len(closes) < period:
            return float(closes[-1]), float(closes[-1]), float(closes[-1])
        
        sma = np.mean(closes[-period:])
        std = np.std(closes[-period:])
        
        upper = sma + (std * std_dev)
        lower = sma - (std * std_dev)
        
        return float(upper), float(sma), float(lower)
    
    def _bollinger_analysis(self, price: float, upper: float, middle: float, lower: float) -> Dict:
        """Bollinger analysis"""
        band_width = upper - lower
        position = (price - lower) / band_width if band_width > 0 else 0.5
        
        if price <= lower:
            signal = SignalStrength.STRONG_BUY
            desc = "Цена у нижней границы"
        elif price < middle - (band_width * 0.2):
            signal = SignalStrength.BUY
            desc = "Цена в нижней зоне"
        elif price >= upper:
            signal = SignalStrength.STRONG_SELL
            desc = "Цена у верхней границы"
        elif price > middle + (band_width * 0.2):
            signal = SignalStrength.SELL
            desc = "Цена в верхней зоне"
        else:
            signal = SignalStrength.NEUTRAL
            desc = "Цена в середине канала"
        
        return {
            "position": position,
            "signal": signal,
            "description": desc
        }
    
    def _volume_analysis(self, volumes: np.ndarray, closes: np.ndarray) -> Dict:
        """Volume analysis"""
        if len(volumes) < 20:
            return {"ratio": 1.0, "signal": SignalStrength.NEUTRAL, "description": "Недостаточно данных"}
        
        avg_volume = np.mean(volumes[-20:])
        current_volume = volumes[-1]
        ratio = current_volume / avg_volume if avg_volume > 0 else 1.0
        
        price_change = closes[-1] - closes[-2] if len(closes) >= 2 else 0
        
        if ratio > 2.0 and price_change > 0:
            signal = SignalStrength.STRONG_BUY
            desc = f"Аномальный объём ({ratio:.1f}x) при росте"
        elif ratio > 1.5 and price_change > 0:
            signal = SignalStrength.BUY
            desc = f"Повышенный объём ({ratio:.1f}x) при росте"
        elif ratio > 2.0 and price_change < 0:
            signal = SignalStrength.STRONG_SELL
            desc = f"Аномальный объём ({ratio:.1f}x) при падении"
        elif ratio > 1.5 and price_change < 0:
            signal = SignalStrength.SELL
            desc = f"Повышенный объём ({ratio:.1f}x) при падении"
        else:
            signal = SignalStrength.NEUTRAL
            desc = f"Нормальный объём ({ratio:.1f}x)"
        
        return {
            "ratio": float(ratio),
            "signal": signal,
            "description": desc
        }
    
    def _calculate_atr(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int) -> float:
        """Average True Range"""
        if len(closes) < period + 1:
            return float(highs[-1] - lows[-1]) if len(highs) > 0 else 0.0
        
        tr_list = []
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i-1]),
                abs(lows[i] - closes[i-1])
            )
            tr_list.append(tr)
        
        return float(np.mean(tr_list[-period:]))
    
    def _calculate_stochastic(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, k_period: int = 14, d_period: int = 3) -> Tuple[float, float]:
        """Stochastic Oscillator"""
        if len(closes) < k_period:
            return 50.0, 50.0
        
        lowest_low = np.min(lows[-k_period:])
        highest_high = np.max(highs[-k_period:])
        
        if highest_high == lowest_low:
            k = 50.0
        else:
            k = ((closes[-1] - lowest_low) / (highest_high - lowest_low)) * 100
        
        # %D
        k_values = []
        for i in range(d_period):
            idx = len(closes) - d_period + i
            if idx >= k_period:
                ll = np.min(lows[idx-k_period+1:idx+1])
                hh = np.max(highs[idx-k_period+1:idx+1])
                if hh != ll:
                    k_values.append(((closes[idx] - ll) / (hh - ll)) * 100)
        
        d = np.mean(k_values) if k_values else k
        
        return float(k), float(d)
    
    def _stochastic_signal(self, k: float, d: float) -> SignalStrength:
        """Stochastic signal"""
        if k <= 20 and d <= 20:
            return SignalStrength.STRONG_BUY if k > d else SignalStrength.BUY
        elif k <= 30:
            return SignalStrength.WEAK_BUY
        elif k >= 80 and d >= 80:
            return SignalStrength.STRONG_SELL if k < d else SignalStrength.SELL
        elif k >= 70:
            return SignalStrength.WEAK_SELL
        else:
            return SignalStrength.NEUTRAL
    
    def _stochastic_description(self, k: float, d: float) -> str:
        """Stochastic description"""
        zone = "перепродан" if k < 20 else "перекуплен" if k > 80 else "нейтральный"
        return f"Stoch %K={k:.1f}, %D={d:.1f} ({zone})"
    
    def _calculate_adx(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int) -> float:
        """Average Directional Index"""
        if len(closes) < period * 2:
            return 25.0
        
        tr_list = []
        plus_dm_list = []
        minus_dm_list = []
        
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i-1]),
                abs(lows[i] - closes[i-1])
            )
            tr_list.append(tr)
            
            up_move = highs[i] - highs[i-1]
            down_move = lows[i-1] - lows[i]
            
            plus_dm = up_move if up_move > down_move and up_move > 0 else 0
            minus_dm = down_move if down_move > up_move and down_move > 0 else 0
            
            plus_dm_list.append(plus_dm)
            minus_dm_list.append(minus_dm)
        
        atr = np.mean(tr_list[-period:])
        plus_di = 100 * np.mean(plus_dm_list[-period:]) / atr if atr > 0 else 0
        minus_di = 100 * np.mean(minus_dm_list[-period:]) / atr if atr > 0 else 0
        
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di) if (plus_di + minus_di) > 0 else 0
        
        return float(dx)
    
    def _calculate_mfi(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, volumes: np.ndarray, period: int) -> float:
        """Money Flow Index"""
        if len(closes) < period + 1:
            return 50.0
        
        typical_prices = (highs + lows + closes) / 3
        raw_money_flow = typical_prices * volumes
        
        positive_flow = 0
        negative_flow = 0
        
        for i in range(-period, 0):
            if typical_prices[i] > typical_prices[i-1]:
                positive_flow += raw_money_flow[i]
            else:
                negative_flow += raw_money_flow[i]
        
        if negative_flow == 0:
            return 100.0
        
        money_ratio = positive_flow / negative_flow
        mfi = 100 - (100 / (1 + money_ratio))
        
        return float(mfi)
    
    def _mfi_signal(self, mfi: float) -> SignalStrength:
        """MFI signal"""
        if mfi <= 20:
            return SignalStrength.STRONG_BUY
        elif mfi <= 30:
            return SignalStrength.BUY
        elif mfi >= 80:
            return SignalStrength.STRONG_SELL
        elif mfi >= 70:
            return SignalStrength.SELL
        return SignalStrength.NEUTRAL
    
    def _calculate_cci(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int) -> float:
        """Commodity Channel Index"""
        if len(closes) < period:
            return 0.0
        
        typical_price = (highs[-period:] + lows[-period:] + closes[-period:]) / 3
        sma_tp = np.mean(typical_price)
        mean_deviation = np.mean(np.abs(typical_price - sma_tp))
        
        if mean_deviation == 0:
            return 0.0
        
        cci = (typical_price[-1] - sma_tp) / (0.015 * mean_deviation)
        
        return float(cci)
    
    def _cci_signal(self, cci: float) -> SignalStrength:
        """CCI signal"""
        if cci <= -200:
            return SignalStrength.STRONG_BUY
        elif cci <= -100:
            return SignalStrength.BUY
        elif cci >= 200:
            return SignalStrength.STRONG_SELL
        elif cci >= 100:
            return SignalStrength.SELL
        return SignalStrength.NEUTRAL
    
    def _calculate_williams_r(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int) -> float:
        """Williams %R"""
        if len(closes) < period:
            return -50.0
        
        highest_high = np.max(highs[-period:])
        lowest_low = np.min(lows[-period:])
        
        if highest_high == lowest_low:
            return -50.0
        
        wr = -100 * (highest_high - closes[-1]) / (highest_high - lowest_low)
        
        return float(wr)
    
    def _williams_signal(self, wr: float) -> SignalStrength:
        """Williams %R signal"""
        if wr >= -20:
            return SignalStrength.STRONG_SELL
        elif wr >= -30:
            return SignalStrength.SELL
        elif wr <= -80:
            return SignalStrength.STRONG_BUY
        elif wr <= -70:
            return SignalStrength.BUY
        return SignalStrength.NEUTRAL
    
    def _calculate_obv_trend(self, closes: np.ndarray, volumes: np.ndarray) -> Dict:
        """On-Balance Volume trend"""
        if len(closes) < 20:
            return {"slope": 0, "signal": SignalStrength.NEUTRAL, "description": "Недостаточно данных"}
        
        obv = [0.0]
        for i in range(1, len(closes)):
            if closes[i] > closes[i-1]:
                obv.append(obv[-1] + volumes[i])
            elif closes[i] < closes[i-1]:
                obv.append(obv[-1] - volumes[i])
            else:
                obv.append(obv[-1])
        
        obv_recent = obv[-20:]
        slope = (obv_recent[-1] - obv_recent[0]) / len(obv_recent)
        
        avg_volume = np.mean(volumes[-20:])
        normalized_slope = slope / avg_volume if avg_volume > 0 else 0
        
        if normalized_slope > 0.5:
            signal = SignalStrength.STRONG_BUY
            desc = "OBV сильно растёт"
        elif normalized_slope > 0.1:
            signal = SignalStrength.BUY
            desc = "OBV растёт"
        elif normalized_slope < -0.5:
            signal = SignalStrength.STRONG_SELL
            desc = "OBV сильно падает"
        elif normalized_slope < -0.1:
            signal = SignalStrength.SELL
            desc = "OBV падает"
        else:
            signal = SignalStrength.NEUTRAL
            desc = "OBV стабилен"
        
        return {
            "slope": float(normalized_slope),
            "signal": signal,
            "description": desc
        }
    
    def _calculate_pivot_points(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray) -> Dict:
        """Pivot Points"""
        h = highs[-2] if len(highs) > 1 else highs[-1]
        l = lows[-2] if len(lows) > 1 else lows[-1]
        c = closes[-2] if len(closes) > 1 else closes[-1]
        current = closes[-1]
        
        pivot = (h + l + c) / 3
        r1 = 2 * pivot - l
        r2 = pivot + (h - l)
        s1 = 2 * pivot - h
        s2 = pivot - (h - l)
        
        if current > r2:
            position_score = 2
            signal = SignalStrength.STRONG_BUY
            desc = "Цена выше R2"
        elif current > r1:
            position_score = 1
            signal = SignalStrength.BUY
            desc = "Цена между R1 и R2"
        elif current > pivot:
            position_score = 0.5
            signal = SignalStrength.WEAK_BUY
            desc = "Цена выше Pivot"
        elif current > s1:
            position_score = -0.5
            signal = SignalStrength.WEAK_SELL
            desc = "Цена ниже Pivot"
        elif current > s2:
            position_score = -1
            signal = SignalStrength.SELL
            desc = "Цена между S1 и S2"
        else:
            position_score = -2
            signal = SignalStrength.STRONG_SELL
            desc = "Цена ниже S2"
        
        return {
            "pivot": float(pivot),
            "r1": float(r1),
            "r2": float(r2),
            "s1": float(s1),
            "s2": float(s2),
            "position_score": position_score,
            "signal": signal,
            "description": desc
        }
    
    def _calculate_vwap(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, volumes: np.ndarray) -> float:
        """
        Volume Weighted Average Price
        VWAP = Σ(Typical Price × Volume) / Σ(Volume)
        """
        if len(closes) < 10 or np.sum(volumes) == 0:
            return float(closes[-1]) if len(closes) > 0 else 0.0
        
        typical_price = (highs + lows + closes) / 3
        vwap = np.sum(typical_price * volumes) / np.sum(volumes)
        
        return float(vwap)
    
    # ==================== УРОВНИ И ПАТТЕРНЫ ====================
    
    def _find_support_levels(self, lows: np.ndarray, closes: np.ndarray, current_price: float, num_levels: int = 3) -> List[float]:
        """Find support levels"""
        levels = []
        
        for i in range(2, len(lows) - 2):
            if lows[i] < lows[i-1] and lows[i] < lows[i-2] and \
               lows[i] < lows[i+1] and lows[i] < lows[i+2]:
                if lows[i] < current_price:
                    levels.append(float(lows[i]))
        
        levels = sorted(set(levels), reverse=True)[:num_levels]
        return levels
    
    def _find_resistance_levels(self, highs: np.ndarray, closes: np.ndarray, current_price: float, num_levels: int = 3) -> List[float]:
        """Find resistance levels"""
        levels = []
        
        for i in range(2, len(highs) - 2):
            if highs[i] > highs[i-1] and highs[i] > highs[i-2] and \
               highs[i] > highs[i+1] and highs[i] > highs[i+2]:
                if highs[i] > current_price:
                    levels.append(float(highs[i]))
        
        levels = sorted(set(levels))[:num_levels]
        return levels
    
    def _find_candlestick_patterns(self, opens: np.ndarray, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray) -> List[str]:
        """Find candlestick patterns"""
        patterns = []
        
        if len(closes) < 3:
            return patterns
        
        o, h, l, c = opens[-1], highs[-1], lows[-1], closes[-1]
        o1, h1, l1, c1 = opens[-2], highs[-2], lows[-2], closes[-2]
        o2, h2, l2, c2 = opens[-3], highs[-3], lows[-3], closes[-3]
        
        body = abs(c - o)
        upper_shadow = h - max(o, c)
        lower_shadow = min(o, c) - l
        
        # Doji
        if body < (h - l) * 0.1:
            patterns.append("Doji (неопределённость)")
        
        # Hammer
        if lower_shadow > body * 2 and upper_shadow < body * 0.5 and c > o:
            patterns.append("Hammer 🟢")
        
        # Shooting Star
        if upper_shadow > body * 2 and lower_shadow < body * 0.5 and c < o:
            patterns.append("Shooting Star 🔴")
        
        # Bullish Engulfing
        if c1 < o1 and c > o and c > o1 and o < c1:
            patterns.append("Bullish Engulfing 🟢")
        
        # Bearish Engulfing
        if c1 > o1 and c < o and c < o1 and o > c1:
            patterns.append("Bearish Engulfing 🔴")
        
        return patterns
    
    # ==================== АГРЕГАЦИЯ ====================
    
    def _determine_trend(self, indicators: List[IndicatorResult], adx: float) -> Tuple[str, float]:
        """Determine trend and strength"""
        buy_score = 0.0
        sell_score = 0.0
        total_weight = 0.0
        
        for ind in indicators:
            weight = ind.weight
            total_weight += weight
            
            if ind.signal in [SignalStrength.STRONG_BUY, SignalStrength.BUY, SignalStrength.WEAK_BUY]:
                multiplier = 1.5 if ind.signal == SignalStrength.STRONG_BUY else (1.0 if ind.signal == SignalStrength.BUY else 0.5)
                buy_score += weight * multiplier
            elif ind.signal in [SignalStrength.STRONG_SELL, SignalStrength.SELL, SignalStrength.WEAK_SELL]:
                multiplier = 1.5 if ind.signal == SignalStrength.STRONG_SELL else (1.0 if ind.signal == SignalStrength.SELL else 0.5)
                sell_score += weight * multiplier
        
        if total_weight == 0:
            return "neutral", 50.0
        
        buy_percent = (buy_score / total_weight) * 100
        sell_percent = (sell_score / total_weight) * 100
        
        trend_multiplier = min(adx / 25, 1.5)
        
        if buy_percent > sell_percent:
            trend = "bullish"
            strength = min(buy_percent * trend_multiplier, 100)
        elif sell_percent > buy_percent:
            trend = "bearish"
            strength = min(sell_percent * trend_multiplier, 100)
        else:
            trend = "neutral"
            strength = 50.0
        
        return trend, strength
    
    def _aggregate_timeframes(self, analyses: List[TimeframeAnalysis], trading_mode: str) -> Dict:
        """Aggregate all timeframes"""
        weights = self.TIMEFRAME_WEIGHTS.get(trading_mode, self.TIMEFRAME_WEIGHTS["SWING"])
        
        total_score = 0.0
        total_weight = 0.0
        
        bullish_count = 0
        bearish_count = 0
        
        all_indicators = []
        all_support = []
        all_resistance = []
        all_patterns = []
        
        timeframe_results = {}
        
        for analysis in analyses:
            tf_weight = weights.get(analysis.timeframe, 0.1)
            total_weight += tf_weight
            
            if analysis.trend == "bullish":
                tf_score = analysis.strength
                bullish_count += 1
            elif analysis.trend == "bearish":
                tf_score = -analysis.strength
                bearish_count += 1
            else:
                tf_score = 0
            
            total_score += tf_score * tf_weight
            
            all_indicators.extend(analysis.indicators)
            all_support.extend(analysis.support_levels)
            all_resistance.extend(analysis.resistance_levels)
            all_patterns.extend(analysis.patterns)
            
            timeframe_results[analysis.timeframe.value] = {
                "trend": analysis.trend,
                "strength": analysis.strength,
                "indicators_count": len(analysis.indicators)
            }
        
        if total_weight > 0:
            final_score = total_score / total_weight
        else:
            final_score = 0
        
        final_score = max(-100, min(100, final_score))
        
        # Собираем extended_data из всех таймфреймов
        # Приоритет: H1 > H4 > M15 > D1 для большинства данных
        primary_data = {}
        
        # Порядок приоритета таймфреймов
        tf_priority = ["60", "240", "15", "D", "5", "1"]
        
        for tf_value in tf_priority:
            for analysis in analyses:
                if analysis.timeframe.value == tf_value:
                    ext_data = getattr(analysis, 'extended_data', {})
                    if ext_data and not primary_data:
                        primary_data = ext_data.copy()
                    elif ext_data:
                        # Дополняем недостающие поля
                        for key, value in ext_data.items():
                            if key not in primary_data or primary_data[key] is None:
                                primary_data[key] = value
                    break
        
        # Определяем общий тренд
        if bullish_count > bearish_count:
            overall_trend = "bullish"
        elif bearish_count > bullish_count:
            overall_trend = "bearish"
        else:
            overall_trend = "neutral"
        
        # Signal type
        if final_score >= 60:
            signal_type = "bullish"
            recommendation = "STRONG BUY"
        elif final_score >= 30:
            signal_type = "bullish"
            recommendation = "BUY"
        elif final_score >= 10:
            signal_type = "bullish"
            recommendation = "WEAK BUY"
        elif final_score <= -60:
            signal_type = "bearish"
            recommendation = "STRONG SELL"
        elif final_score <= -30:
            signal_type = "bearish"
            recommendation = "SELL"
        elif final_score <= -10:
            signal_type = "bearish"
            recommendation = "WEAK SELL"
        else:
            signal_type = "neutral"
            recommendation = "HOLD"
        
        # Confidence
        if bullish_count > 0 and bearish_count > 0:
            agreement = abs(bullish_count - bearish_count) / (bullish_count + bearish_count)
        else:
            agreement = 1.0
        
        confidence = 0.5 + (agreement * 0.3) + (min(abs(final_score), 50) / 100 * 0.2)
        
        return {
            "signal_type": signal_type,
            "score": final_score,
            "confidence": confidence,
            "recommendation": recommendation,
            "reason": f"{recommendation}: {bullish_count} бычьих, {bearish_count} медвежьих TF",
            "data": {
                # Базовые данные
                "timeframes": timeframe_results,
                "bullish_tf": bullish_count,
                "bearish_tf": bearish_count,
                "support_levels": sorted(set(all_support), reverse=True)[:3],
                "resistance_levels": sorted(set(all_resistance))[:3],
                "patterns": list(set(all_patterns))[:5],
                "indicators_analyzed": len(all_indicators),
                "top_indicators": self._get_top_indicators(all_indicators),
                
                # ============ НОВЫЕ ДАННЫЕ ДЛЯ СТРАТЕГИЙ ============
                
                # Тренд
                "trend": overall_trend,
                "trend_15m": self._get_trend_for_tf(analyses, "15"),
                "trend_1h": self._get_trend_for_tf(analyses, "60"),
                "trend_4h": self._get_trend_for_tf(analyses, "240"),
                "trend_daily": self._get_trend_for_tf(analyses, "D"),
                
                # Цена
                "current_price": primary_data.get("current_price", 0),
                "price_trend_short": primary_data.get("price_trend_short", "neutral"),
                "swing_high": primary_data.get("swing_high", 0),
                "swing_low": primary_data.get("swing_low", 0),
                
                # VWAP
                "vwap": primary_data.get("vwap", 0),
                "vwap_distance_percent": primary_data.get("vwap_distance_percent", 0),
                
                # RSI (с предыдущими значениями)
                "rsi": primary_data.get("rsi_14", 50),
                "rsi_14": primary_data.get("rsi_14", 50),
                "rsi_14_prev": primary_data.get("rsi_14_prev", 50),
                "rsi_7": primary_data.get("rsi_7", 50),
                "rsi_7_prev": primary_data.get("rsi_7_prev", 50),
                
                # MACD (с предыдущими значениями)
                "macd_line": primary_data.get("macd_line", 0),
                "macd_signal": primary_data.get("macd_signal", 0),
                "macd_histogram": primary_data.get("macd_histogram", 0),
                "macd_histogram_prev": primary_data.get("macd_histogram_prev", 0),
                
                # EMA (все отдельно для стратегий)
                "ema_9": primary_data.get("ema_9", 0),
                "ema_21": primary_data.get("ema_21", 0),
                "ema_50": primary_data.get("ema_50", 0),
                "ema_100": primary_data.get("ema_100", 0),
                "ema_200": primary_data.get("ema_200", 0),
                "ema_short": primary_data.get("ema_21", 0),  # Alias
                "ema_medium": primary_data.get("ema_50", 0),  # Alias
                "ema_long": primary_data.get("ema_200", 0),  # Alias
                
                # Bollinger
                "bb_upper": primary_data.get("bb_upper", 0),
                "bb_middle": primary_data.get("bb_middle", 0),
                "bb_lower": primary_data.get("bb_lower", 0),
                
                # Volume
                "volume_ratio": primary_data.get("volume_ratio", 1),
                "volume_signal": primary_data.get("volume_signal", "neutral"),
                
                # ATR
                "atr": primary_data.get("atr", 0),
                "atr_percent": primary_data.get("atr_percent", 0),
                
                # Stochastic
                "stoch_k": primary_data.get("stoch_k", 50),
                "stoch_d": primary_data.get("stoch_d", 50),
                
                # ADX
                "adx": primary_data.get("adx", 25),
                
                # MFI
                "mfi": primary_data.get("mfi", 50),
                
                # OBV
                "obv_trend": primary_data.get("obv_trend", "neutral"),  # STRING!
                "obv_slope": primary_data.get("obv_slope", 0),
                
                # Pivot Points
                "pivot": primary_data.get("pivot", 0),
                "pivot_r1": primary_data.get("pivot_r1", 0),
                "pivot_r2": primary_data.get("pivot_r2", 0),
                "pivot_s1": primary_data.get("pivot_s1", 0),
                "pivot_s2": primary_data.get("pivot_s2", 0),
            }
        }
    
    def _get_trend_for_tf(self, analyses: List[TimeframeAnalysis], tf_value: str) -> str:
        """Получить тренд для конкретного таймфрейма"""
        for analysis in analyses:
            if analysis.timeframe.value == tf_value:
                return analysis.trend
        return "neutral"
    
    def _get_top_indicators(self, indicators: List[IndicatorResult], top_n: int = 10) -> List[Dict]:
        """Get top indicators"""
        sorted_inds = sorted(
            indicators,
            key=lambda x: x.weight * (1.5 if x.signal in [SignalStrength.STRONG_BUY, SignalStrength.STRONG_SELL] else 1.0),
            reverse=True
        )
        
        return [
            {
                "name": ind.name,
                "value": float(ind.value) if isinstance(ind.value, (int, float, np.number)) else 0,
                "signal": ind.signal.value,
                "description": ind.description
            }
            for ind in sorted_inds[:top_n]
        ]
    
    def _empty_result(self) -> Dict:
        """Empty result on error"""
        return {
            "signal_type": "neutral",
            "score": 0,
            "confidence": 0.5,
            "recommendation": "HOLD",
            "reason": "Анализ недоступен",
            "data": {
                "error": "Analysis failed",
                "timeframes": {},
                "support_levels": [],
                "resistance_levels": [],
                "patterns": [],
                "indicators_analyzed": 0,
                "top_indicators": []
            }
        }
