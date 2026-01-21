"""
Модуль 1: Technical Analysis (ПРОДВИНУТЫЙ)
RSI, MACD, Bollinger Bands, Volume, Divergence, Patterns
"""
import logging
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from .base import BaseModule, Signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class TechnicalIndicators:
    """Все технические индикаторы"""
    # Цена
    current_price: float = 0
    price_change_1h: float = 0
    price_change_24h: float = 0
    
    # RSI
    rsi_14: float = 50
    rsi_7: float = 50
    rsi_divergence: str = "none"  # bullish / bearish / none
    
    # MACD
    macd_line: float = 0
    macd_signal: float = 0
    macd_histogram: float = 0
    macd_crossover: str = "none"  # bullish / bearish / none
    
    # Moving Averages
    ma_20: float = 0
    ma_50: float = 0
    ma_200: float = 0
    ema_12: float = 0
    ema_26: float = 0
    price_vs_ma200: str = "above"  # above / below
    ma_trend: str = "neutral"  # bullish / bearish / neutral
    
    # Bollinger Bands
    bb_upper: float = 0
    bb_middle: float = 0
    bb_lower: float = 0
    bb_width: float = 0
    bb_position: str = "middle"  # upper / middle / lower / outside_upper / outside_lower
    
    # Volume
    volume_current: float = 0
    volume_average: float = 0
    volume_ratio: float = 1.0  # current / average
    volume_trend: str = "normal"  # high / low / normal
    
    # ATR (Volatility)
    atr_14: float = 0
    atr_percent: float = 0
    volatility: str = "normal"  # high / low / normal
    
    # Support / Resistance
    support_1: float = 0
    support_2: float = 0
    resistance_1: float = 0
    resistance_2: float = 0
    nearest_support_distance: float = 0
    nearest_resistance_distance: float = 0
    
    # Patterns
    pattern_detected: str = "none"
    pattern_type: str = "none"  # bullish / bearish / none
    
    # Trend
    overall_trend: str = "neutral"  # strong_bullish / bullish / neutral / bearish / strong_bearish


class TechnicalModule(BaseModule):
    """Продвинутый модуль технического анализа"""
    
    name = "technical"
    weight = 0.30
    
    def __init__(self, data_provider):
        self.provider = data_provider
    
    async def get_data(self, symbol: str) -> Dict[str, Any]:
        """Получить все данные для технического анализа"""
        # Получаем свечи разных таймфреймов
        klines_1h = await self.provider.get_klines(symbol, interval="1h", limit=200)
        klines_4h = await self.provider.get_klines(symbol, interval="4h", limit=100)
        klines_1d = await self.provider.get_klines(symbol, interval="1d", limit=100)
        
        if not klines_1h:
            return {}
        
        # Извлекаем данные
        closes = [k["close"] for k in klines_1h]
        highs = [k["high"] for k in klines_1h]
        lows = [k["low"] for k in klines_1h]
        volumes = [k["volume"] for k in klines_1h]
        
        closes_4h = [k["close"] for k in klines_4h] if klines_4h else closes
        closes_1d = [k["close"] for k in klines_1d] if klines_1d else closes
        
        indicators = TechnicalIndicators()
        
        # === ЦЕНА ===
        indicators.current_price = closes[-1]
        if len(closes) > 1 and closes[-2] != 0:
            indicators.price_change_1h = ((closes[-1] - closes[-2]) / closes[-2]) * 100
        if len(closes) > 24 and closes[-24] != 0:
            indicators.price_change_24h = ((closes[-1] - closes[-24]) / closes[-24]) * 100
        
        # === RSI ===
        indicators.rsi_14 = self._calculate_rsi(closes, 14)
        indicators.rsi_7 = self._calculate_rsi(closes, 7)
        indicators.rsi_divergence = self._detect_rsi_divergence(closes, indicators.rsi_14)
        
        # === MACD ===
        macd_data = self._calculate_macd(closes)
        indicators.macd_line = macd_data["macd"]
        indicators.macd_signal = macd_data["signal"]
        indicators.macd_histogram = macd_data["histogram"]
        indicators.macd_crossover = macd_data["crossover"]
        
        # === MOVING AVERAGES ===
        indicators.ma_20 = self._calculate_sma(closes, 20)
        indicators.ma_50 = self._calculate_sma(closes, 50)
        indicators.ma_200 = self._calculate_sma(closes_1d, 200) if len(closes_1d) >= 200 else self._calculate_sma(closes, 200)
        indicators.ema_12 = self._calculate_ema(closes, 12)
        indicators.ema_26 = self._calculate_ema(closes, 26)
        
        if indicators.ma_200 > 0:
            indicators.price_vs_ma200 = "above" if closes[-1] > indicators.ma_200 else "below"
        
        indicators.ma_trend = self._analyze_ma_trend(
            closes[-1], indicators.ma_20, indicators.ma_50, indicators.ma_200
        )
        
        # === BOLLINGER BANDS ===
        bb_data = self._calculate_bollinger_bands(closes, 20, 2)
        indicators.bb_upper = bb_data["upper"]
        indicators.bb_middle = bb_data["middle"]
        indicators.bb_lower = bb_data["lower"]
        indicators.bb_width = bb_data["width"]
        indicators.bb_position = self._get_bb_position(closes[-1], bb_data)
        
        # === VOLUME ===
        indicators.volume_current = volumes[-1] if volumes else 0
        if volumes:
            indicators.volume_average = sum(volumes[-20:]) / 20 if len(volumes) >= 20 else sum(volumes) / len(volumes)
        indicators.volume_ratio = indicators.volume_current / indicators.volume_average if indicators.volume_average > 0 else 1
        indicators.volume_trend = self._analyze_volume(indicators.volume_ratio)
        
        # === ATR (Volatility) ===
        indicators.atr_14 = self._calculate_atr(highs, lows, closes, 14)
        indicators.atr_percent = (indicators.atr_14 / closes[-1]) * 100 if closes[-1] > 0 else 0
        indicators.volatility = self._analyze_volatility(indicators.atr_percent)
        
        # === SUPPORT / RESISTANCE ===
        supports, resistances = self._find_support_resistance(highs, lows, closes)
        if len(supports) >= 2:
            indicators.support_1 = supports[0]
            indicators.support_2 = supports[1]
        if len(resistances) >= 2:
            indicators.resistance_1 = resistances[0]
            indicators.resistance_2 = resistances[1]
        
        if indicators.support_1 > 0:
            indicators.nearest_support_distance = ((closes[-1] - indicators.support_1) / closes[-1]) * 100
        if indicators.resistance_1 > 0:
            indicators.nearest_resistance_distance = ((indicators.resistance_1 - closes[-1]) / closes[-1]) * 100
        
        # === PATTERNS ===
        pattern = self._detect_candlestick_patterns(klines_1h[-10:])
        indicators.pattern_detected = pattern["name"]
        indicators.pattern_type = pattern["type"]
        
        # === OVERALL TREND ===
        indicators.overall_trend = self._determine_overall_trend(indicators)
        
        return {
            "indicators": indicators,
            "raw": {
                "closes": closes[-50:],
                "highs": highs[-50:],
                "lows": lows[-50:],
                "volumes": volumes[-50:]
            }
        }
    
    async def analyze(self, symbol: str) -> Signal:
        """Выполнить полный технический анализ"""
        data = await self.get_data(symbol)
        
        if not data:
            return Signal(
                source=self.name,
                symbol=symbol,
                signal_type=SignalType.NEUTRAL,
                confidence=0.0,
                reason="Нет данных для анализа",
                data={}
            )
        
        indicators: TechnicalIndicators = data["indicators"]
        
        # Собираем сигналы от каждого индикатора
        signals = []
        reasons = []
        
        # --- RSI ---
        rsi_signal, rsi_reason = self._analyze_rsi(indicators)
        signals.append(rsi_signal)
        reasons.append(rsi_reason)
        
        # --- MACD ---
        macd_signal, macd_reason = self._analyze_macd(indicators)
        signals.append(macd_signal)
        reasons.append(macd_reason)
        
        # --- Moving Averages ---
        ma_signal, ma_reason = self._analyze_moving_averages(indicators)
        signals.append(ma_signal)
        reasons.append(ma_reason)
        
        # --- Bollinger Bands ---
        bb_signal, bb_reason = self._analyze_bollinger(indicators)
        signals.append(bb_signal)
        reasons.append(bb_reason)
        
        # --- Volume ---
        vol_signal, vol_reason = self._analyze_volume_signal(indicators)
        signals.append(vol_signal)
        reasons.append(vol_reason)
        
        # --- Divergence ---
        if indicators.rsi_divergence != "none":
            if indicators.rsi_divergence == "bullish":
                signals.append(1.5)  # Сильный сигнал
                reasons.append("🔥 Бычья дивергенция RSI!")
            else:
                signals.append(-1.5)
                reasons.append("⚠️ Медвежья дивергенция RSI!")
        
        # --- Patterns ---
        if indicators.pattern_detected != "none":
            pattern_weight = 1.2 if indicators.pattern_type == "bullish" else -1.2
            signals.append(pattern_weight)
            reasons.append(f"📊 Паттерн: {indicators.pattern_detected}")
        
        # Рассчитываем итоговый сигнал
        avg_signal = sum(signals) / len(signals) if signals else 0
        
        if avg_signal > 0.5:
            signal_type = SignalType.BULLISH
        elif avg_signal < -0.5:
            signal_type = SignalType.BEARISH
        else:
            signal_type = SignalType.NEUTRAL
        
        confidence = min(abs(avg_signal) / 2 + 0.3, 0.95)
        
        # Формируем данные для вывода
        output_data = {
            "price": indicators.current_price,
            "rsi_14": round(indicators.rsi_14, 1),
            "macd_histogram": round(indicators.macd_histogram, 4),
            "ma_trend": indicators.ma_trend,
            "bb_position": indicators.bb_position,
            "volume_ratio": round(indicators.volume_ratio, 2),
            "volatility": indicators.volatility,
            "support_1": round(indicators.support_1, 2),
            "resistance_1": round(indicators.resistance_1, 2),
            "overall_trend": indicators.overall_trend,
            "divergence": indicators.rsi_divergence,
            "pattern": indicators.pattern_detected
        }
        
        return Signal(
            source=self.name,
            symbol=symbol,
            signal_type=signal_type,
            confidence=confidence,
            reason=" | ".join([r for r in reasons if r]),
            data=output_data
        )
    
    # ==================== РАСЧЁТ ИНДИКАТОРОВ ====================
    
    def _calculate_rsi(self, closes: List[float], period: int = 14) -> float:
        """RSI (Relative Strength Index)"""
        if len(closes) < period + 1:
            return 50.0
        
        deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
        gains = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]
        
        # Используем EMA для сглаживания (более точный RSI)
        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period
        
        for i in range(period, len(gains)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    def _calculate_sma(self, data: List[float], period: int) -> float:
        """Simple Moving Average"""
        if len(data) < period:
            return 0.0
        return sum(data[-period:]) / period
    
    def _calculate_ema(self, data: List[float], period: int) -> float:
        """Exponential Moving Average"""
        if len(data) < period:
            return 0.0
        
        multiplier = 2 / (period + 1)
        ema = sum(data[:period]) / period  # Начальное SMA
        
        for price in data[period:]:
            ema = (price - ema) * multiplier + ema
        
        return ema
    
    def _calculate_macd(self, closes: List[float]) -> Dict[str, Any]:
        """MACD (Moving Average Convergence Divergence)"""
        if len(closes) < 26:
            return {"macd": 0, "signal": 0, "histogram": 0, "crossover": "none"}
        
        ema_12 = self._calculate_ema(closes, 12)
        ema_26 = self._calculate_ema(closes, 26)
        macd_line = ema_12 - ema_26
        
        # Для сигнальной линии нужна история MACD
        macd_history = []
        for i in range(26, len(closes)):
            e12 = self._calculate_ema(closes[:i+1], 12)
            e26 = self._calculate_ema(closes[:i+1], 26)
            macd_history.append(e12 - e26)
        
        signal_line = self._calculate_ema(macd_history, 9) if len(macd_history) >= 9 else macd_line
        histogram = macd_line - signal_line
        
        # Определяем пересечение
        crossover = "none"
        if len(macd_history) >= 2:
            prev_histogram = macd_history[-2] - self._calculate_ema(macd_history[:-1], 9)
            if prev_histogram < 0 and histogram > 0:
                crossover = "bullish"
            elif prev_histogram > 0 and histogram < 0:
                crossover = "bearish"
        
        return {
            "macd": macd_line,
            "signal": signal_line,
            "histogram": histogram,
            "crossover": crossover
        }
    
    def _calculate_bollinger_bands(self, closes: List[float], period: int = 20, std_dev: float = 2) -> Dict:
        """Bollinger Bands"""
        if len(closes) < period:
            return {"upper": 0, "middle": 0, "lower": 0, "width": 0}
        
        middle = self._calculate_sma(closes, period)
        
        # Стандартное отклонение
        squared_diff = [(x - middle) ** 2 for x in closes[-period:]]
        std = (sum(squared_diff) / period) ** 0.5
        
        upper = middle + (std * std_dev)
        lower = middle - (std * std_dev)
        width = ((upper - lower) / middle) * 100  # В процентах
        
        return {
            "upper": upper,
            "middle": middle,
            "lower": lower,
            "width": width
        }
    
    def _calculate_atr(self, highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> float:
        """ATR (Average True Range)"""
        if len(closes) < period + 1:
            return 0.0
        
        true_ranges = []
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i-1]),
                abs(lows[i] - closes[i-1])
            )
            true_ranges.append(tr)
        
        return sum(true_ranges[-period:]) / period
    
    def _find_support_resistance(self, highs: List[float], lows: List[float], closes: List[float]) -> Tuple[List[float], List[float]]:
        """Найти уровни поддержки и сопротивления"""
        if len(closes) < 20:
            return [], []
        
        current_price = closes[-1]
        
        # Ищем локальные минимумы (поддержка)
        supports = []
        for i in range(2, len(lows) - 2):
            if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
                if lows[i] < current_price:  # Только ниже текущей цены
                    supports.append(lows[i])
        
        # Ищем локальные максимумы (сопротивление)
        resistances = []
        for i in range(2, len(highs) - 2):
            if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
                if highs[i] > current_price:  # Только выше текущей цены
                    resistances.append(highs[i])
        
        # Сортируем: поддержка - от ближайшей, сопротивление - от ближайшего
        supports = sorted(set(supports), reverse=True)[:3]
        resistances = sorted(set(resistances))[:3]
        
        return supports, resistances
    
    def _detect_rsi_divergence(self, closes: List[float], current_rsi: float) -> str:
        """Обнаружение дивергенции RSI"""
        if len(closes) < 50:
            return "none"
        
        # Сравниваем последние 20 свечей с предыдущими 20
        recent_closes = closes[-20:]
        prev_closes = closes[-40:-20]
        
        recent_high = max(recent_closes)
        prev_high = max(prev_closes)
        recent_low = min(recent_closes)
        prev_low = min(prev_closes)
        
        # Рассчитываем RSI для предыдущего периода
        prev_rsi = self._calculate_rsi(closes[:-20], 14)
        
        # Бычья дивергенция: цена делает новый минимум, RSI - нет
        if recent_low < prev_low and current_rsi > prev_rsi:
            return "bullish"
        
        # Медвежья дивергенция: цена делает новый максимум, RSI - нет
        if recent_high > prev_high and current_rsi < prev_rsi:
            return "bearish"
        
        return "none"
    
    def _detect_candlestick_patterns(self, klines: List[Dict]) -> Dict[str, str]:
        """Обнаружение свечных паттернов"""
        if len(klines) < 3:
            return {"name": "none", "type": "none"}
        
        last = klines[-1]
        prev = klines[-2]
        
        o, h, l, c = last["open"], last["high"], last["low"], last["close"]
        body = abs(c - o)
        upper_wick = h - max(o, c)
        lower_wick = min(o, c) - l
        
        # Doji
        if body < (h - l) * 0.1:
            return {"name": "Doji", "type": "neutral"}
        
        # Hammer (бычий)
        if lower_wick > body * 2 and upper_wick < body * 0.5 and c > o:
            return {"name": "Hammer", "type": "bullish"}
        
        # Shooting Star (медвежий)
        if upper_wick > body * 2 and lower_wick < body * 0.5 and c < o:
            return {"name": "Shooting Star", "type": "bearish"}
        
        # Engulfing
        prev_body = abs(prev["close"] - prev["open"])
        if body > prev_body * 1.5:
            if c > o and prev["close"] < prev["open"]:
                return {"name": "Bullish Engulfing", "type": "bullish"}
            elif c < o and prev["close"] > prev["open"]:
                return {"name": "Bearish Engulfing", "type": "bearish"}
        
        return {"name": "none", "type": "none"}
    
    # ==================== АНАЛИЗ ИНДИКАТОРОВ ====================
    
    def _analyze_rsi(self, ind: TechnicalIndicators) -> Tuple[float, str]:
        """Анализ RSI"""
        rsi = ind.rsi_14
        
        if rsi < 20:
            return 1.5, f"RSI={rsi:.0f} 🟢 Сильная перепроданность"
        elif rsi < 30:
            return 1.0, f"RSI={rsi:.0f} 🟢 Перепроданность"
        elif rsi < 45:
            return 0.3, f"RSI={rsi:.0f} Ниже среднего"
        elif rsi > 80:
            return -1.5, f"RSI={rsi:.0f} 🔴 Сильная перекупленность"
        elif rsi > 70:
            return -1.0, f"RSI={rsi:.0f} 🔴 Перекупленность"
        elif rsi > 55:
            return -0.3, f"RSI={rsi:.0f} Выше среднего"
        else:
            return 0, f"RSI={rsi:.0f} Нейтрально"
    
    def _analyze_macd(self, ind: TechnicalIndicators) -> Tuple[float, str]:
        """Анализ MACD"""
        if ind.macd_crossover == "bullish":
            return 1.2, "MACD 🟢 Бычье пересечение"
        elif ind.macd_crossover == "bearish":
            return -1.2, "MACD 🔴 Медвежье пересечение"
        elif ind.macd_histogram > 0:
            strength = min(ind.macd_histogram / ind.current_price * 10000, 1)
            return 0.5 * strength, "MACD выше сигнальной"
        elif ind.macd_histogram < 0:
            strength = min(abs(ind.macd_histogram) / ind.current_price * 10000, 1)
            return -0.5 * strength, "MACD ниже сигнальной"
        return 0, "MACD нейтрально"
    
    def _analyze_moving_averages(self, ind: TechnicalIndicators) -> Tuple[float, str]:
        """Анализ скользящих средних"""
        signals = []
        reasons = []
        
        price = ind.current_price
        
        # Цена vs MA200
        if ind.ma_200 > 0:
            if price > ind.ma_200 * 1.1:
                signals.append(1)
                reasons.append("Цена >10% выше MA200")
            elif price > ind.ma_200:
                signals.append(0.5)
                reasons.append("Цена выше MA200")
            elif price < ind.ma_200 * 0.9:
                signals.append(-1)
                reasons.append("Цена >10% ниже MA200")
            else:
                signals.append(-0.5)
                reasons.append("Цена ниже MA200")
        
        # Golden Cross / Death Cross
        if ind.ma_50 > 0 and ind.ma_200 > 0:
            if ind.ma_50 > ind.ma_200:
                signals.append(0.8)
                reasons.append("Golden Cross")
            else:
                signals.append(-0.8)
                reasons.append("Death Cross")
        
        avg = sum(signals) / len(signals) if signals else 0
        return avg, " | ".join(reasons) if reasons else "MA нейтрально"
    
    def _analyze_bollinger(self, ind: TechnicalIndicators) -> Tuple[float, str]:
        """Анализ Bollinger Bands"""
        pos = ind.bb_position
        
        if pos == "outside_lower":
            return 1.2, "BB 🟢 Цена ниже нижней полосы (перепроданность)"
        elif pos == "lower":
            return 0.6, "BB Цена у нижней полосы"
        elif pos == "outside_upper":
            return -1.2, "BB 🔴 Цена выше верхней полосы (перекупленность)"
        elif pos == "upper":
            return -0.6, "BB Цена у верхней полосы"
        else:
            return 0, "BB Цена в середине канала"
    
    def _analyze_volume_signal(self, ind: TechnicalIndicators) -> Tuple[float, str]:
        """Анализ объёма"""
        ratio = ind.volume_ratio
        
        if ratio > 2.5:
            return 0.8, f"📊 Объём x{ratio:.1f} (аномальный)"
        elif ratio > 1.5:
            return 0.4, f"📊 Объём x{ratio:.1f} (повышенный)"
        elif ratio < 0.5:
            return -0.3, f"📊 Объём x{ratio:.1f} (низкий)"
        else:
            return 0, f"📊 Объём x{ratio:.1f} (норма)"
    
    def _analyze_ma_trend(self, price: float, ma20: float, ma50: float, ma200: float) -> str:
        """Определить тренд по MA"""
        if ma200 == 0:
            return "neutral"
        
        if price > ma20 > ma50 > ma200:
            return "strong_bullish"
        elif price > ma50 > ma200:
            return "bullish"
        elif price < ma20 < ma50 < ma200:
            return "strong_bearish"
        elif price < ma50 < ma200:
            return "bearish"
        else:
            return "neutral"
    
    def _get_bb_position(self, price: float, bb: Dict) -> str:
        """Определить позицию цены в Bollinger Bands"""
        if bb["upper"] == 0:
            return "middle"
        
        if price > bb["upper"]:
            return "outside_upper"
        elif price > bb["middle"] + (bb["upper"] - bb["middle"]) * 0.8:
            return "upper"
        elif price < bb["lower"]:
            return "outside_lower"
        elif price < bb["middle"] - (bb["middle"] - bb["lower"]) * 0.8:
            return "lower"
        else:
            return "middle"
    
    def _analyze_volume(self, ratio: float) -> str:
        """Классификация объёма"""
        if ratio > 2:
            return "very_high"
        elif ratio > 1.5:
            return "high"
        elif ratio < 0.5:
            return "low"
        else:
            return "normal"
    
    def _analyze_volatility(self, atr_percent: float) -> str:
        """Классификация волатильности"""
        if atr_percent > 5:
            return "very_high"
        elif atr_percent > 3:
            return "high"
        elif atr_percent < 1:
            return "low"
        else:
            return "normal"
    
    def _determine_overall_trend(self, ind: TechnicalIndicators) -> str:
        """Определить общий тренд"""
        score = 0
        
        # RSI
        if ind.rsi_14 < 30:
            score += 2
        elif ind.rsi_14 > 70:
            score -= 2
        
        # MACD
        if ind.macd_histogram > 0:
            score += 1
        else:
            score -= 1
        
        # MA Trend
        if ind.ma_trend == "strong_bullish":
            score += 2
        elif ind.ma_trend == "bullish":
            score += 1
        elif ind.ma_trend == "bearish":
            score -= 1
        elif ind.ma_trend == "strong_bearish":
            score -= 2
        
        # Bollinger
        if ind.bb_position in ["lower", "outside_lower"]:
            score += 1
        elif ind.bb_position in ["upper", "outside_upper"]:
            score -= 1
        
        if score >= 4:
            return "strong_bullish"
        elif score >= 2:
            return "bullish"
        elif score <= -4:
            return "strong_bearish"
        elif score <= -2:
            return "bearish"
        else:
            return "neutral"
