"""
Manipulation Detector Module
Детекция рыночных манипуляций и ловушек
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)

# numpy может быть недоступен
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    np = None


class ManipulationType(Enum):
    STOP_HUNT = "stop_hunt"
    LIQUIDITY_GRAB = "liquidity_grab"
    FAKE_BREAKOUT = "fake_breakout"
    SPOOFING = "spoofing"
    WASH_TRADING = "wash_trading"
    FUNDING_MANIPULATION = "funding_manipulation"
    PUMP_AND_DUMP = "pump_and_dump"
    BEAR_TRAP = "bear_trap"
    BULL_TRAP = "bull_trap"
    SPRING = "spring"  # Wyckoff
    UPTHRUST = "upthrust"  # Wyckoff


class ManipulationRisk(Enum):
    CRITICAL = "critical"  # Высокая вероятность ловушки
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    SAFE = "safe"


@dataclass
class ManipulationSignal:
    """Сигнал о манипуляции"""
    type: ManipulationType
    risk: ManipulationRisk
    confidence: float  # 0-1
    price_level: float
    direction: str  # "bullish_trap", "bearish_trap"
    description: str
    recommended_action: str  # "avoid", "wait", "fade", "follow"
    invalidation_price: Optional[float] = None


@dataclass
class LiquidityZone:
    """Зона ликвидности (скопление стопов)"""
    price: float
    strength: float  # 0-100
    type: str  # "buy_stops", "sell_stops"
    touched: bool = False
    swept: bool = False


class ManipulationDetector:
    """
    Детектор рыночных манипуляций
    
    Анализирует:
    1. Stop Hunts - охота за стоп-лоссами
    2. Liquidity Grabs - сбор ликвидности
    3. Fake Breakouts - ложные пробои
    4. Wyckoff Events - Spring/Upthrust
    5. Funding Rate Manipulation
    6. Volume Anomalies
    7. Time-based Manipulation
    """
    
    # Kill Zones (UTC) - время наибольших манипуляций
    KILL_ZONES = {
        "asian_open": (0, 2),      # 00:00-02:00 UTC
        "asian_session": (0, 8),   # 00:00-08:00 UTC
        "london_open": (7, 10),    # 07:00-10:00 UTC - ВАЖНО!
        "london_session": (7, 16), # 07:00-16:00 UTC
        "ny_open": (13, 16),       # 13:00-16:00 UTC - ВАЖНО!
        "ny_session": (13, 21),    # 13:00-21:00 UTC
        "london_close": (15, 17),  # 15:00-17:00 UTC - ВАЖНО!
    }
    
    # Пороги для детекции
    THRESHOLDS = {
        "stop_hunt_wick_ratio": 2.5,      # Тень в 2.5x больше тела
        "liquidity_grab_return": 0.8,     # 80% возврат в течение 5 свечей
        "fake_breakout_candles": 3,       # Пробой и возврат за 3 свечи
        "volume_spike_multiplier": 2.0,   # Объём в 2x выше среднего
        "funding_extreme": 0.05,          # 0.05% funding = экстремум
        "equal_highs_lows_tolerance": 0.002,  # 0.2% для равных хай/лоу
    }
    
    def __init__(self):
        self.data_provider = None
        self._liquidity_map: Dict[str, List[LiquidityZone]] = {}
    
    async def analyze(self, symbol: str) -> Dict:
        """
        Полный анализ на манипуляции
        """
        logger.info(f"Analyzing manipulation patterns for {symbol}")
        
        try:
            from app.services.data_providers.bybit import BybitProvider
            self.data_provider = BybitProvider()
        except ImportError:
            logger.warning("BybitProvider not available")
            return self._empty_result()
        
        try:
            # Получаем данные
            klines_1m = await self.data_provider.get_klines(symbol, "1", 100)
            klines_5m = await self.data_provider.get_klines(symbol, "5", 100)
            klines_15m = await self.data_provider.get_klines(symbol, "15", 100)
            klines_1h = await self.data_provider.get_klines(symbol, "60", 100)
            
            current_price = float(klines_1m[-1]['close']) if klines_1m else 0
            
            # Получаем whale данные для расширенного анализа
            whale_data = {}
            try:
                from app.modules.whale import WhaleModule
                whale_module = WhaleModule()
                whale_result = await whale_module.analyze(symbol)
                # Конвертируем Signal объект в dict
                if hasattr(whale_result, 'data'):
                    whale_data = {"data": whale_result.data or {}}
                elif isinstance(whale_result, dict):
                    whale_data = whale_result
                else:
                    whale_data = {}
            except Exception as e:
                logger.debug(f"Whale data not available: {e}")
            
            # Получаем базовые whale данные
            funding_rate_raw = await self.data_provider.get_funding_rate(symbol)
            open_interest_raw = await self.data_provider.get_open_interest(symbol)
            long_short_ratio_raw = await self.data_provider.get_long_short_ratio(symbol)
            
            # Извлекаем числовые значения из dict
            if isinstance(funding_rate_raw, dict):
                funding_rate = float(funding_rate_raw.get('funding_rate', 0) or 0)
            else:
                funding_rate = float(funding_rate_raw or 0)
            
            if isinstance(open_interest_raw, dict):
                open_interest = float(open_interest_raw.get('open_interest', 0) or open_interest_raw.get('open_interest_value', 0) or 0)
            else:
                open_interest = float(open_interest_raw or 0)
            
            if isinstance(long_short_ratio_raw, dict):
                long_short_ratio = float(long_short_ratio_raw.get('ratio', 1) or long_short_ratio_raw.get('long_short_ratio', 1) or 1)
            else:
                long_short_ratio = float(long_short_ratio_raw or 1)
            
            # Анализируем разные типы манипуляций
            signals = []
            
            # ===== БАЗОВЫЕ ДЕТЕКТОРЫ =====
            
            # 1. Stop Hunt Detection
            stop_hunt = await self._detect_stop_hunt(klines_5m, klines_15m)
            if stop_hunt:
                signals.append(stop_hunt)
            
            # 2. Liquidity Grab Detection
            liquidity_grab = await self._detect_liquidity_grab(klines_5m, klines_1h)
            if liquidity_grab:
                signals.append(liquidity_grab)
            
            # 3. Fake Breakout Detection
            fake_breakout = await self._detect_fake_breakout(klines_15m, klines_1h)
            if fake_breakout:
                signals.append(fake_breakout)
            
            # 4. Wyckoff Spring/Upthrust
            wyckoff = await self._detect_wyckoff_events(klines_1h)
            if wyckoff:
                signals.append(wyckoff)
            
            # 5. Funding Rate Manipulation
            funding_manip = await self._detect_funding_manipulation(
                funding_rate, open_interest, long_short_ratio
            )
            if funding_manip:
                signals.append(funding_manip)
            
            # 6. Volume Anomaly
            volume_anomaly = await self._detect_volume_anomaly(klines_5m)
            if volume_anomaly:
                signals.append(volume_anomaly)
            
            # ===== РАСШИРЕННЫЕ ДЕТЕКТОРЫ =====
            
            # 7. Pump & Dump
            pump_dump = await self._detect_pump_and_dump(klines_15m, klines_1h, symbol)
            if pump_dump:
                signals.append(pump_dump)
            
            # 8. Wash Trading
            wash_trading = await self._detect_wash_trading(klines_5m, symbol)
            if wash_trading:
                signals.append(wash_trading)
            
            # 9. Round Number Trap
            round_trap = await self._detect_round_number_trap(current_price, klines_15m)
            if round_trap:
                signals.append(round_trap)
            
            # 10. Order Book Imbalance (Spoofing)
            orderbook_manip = await self._detect_order_book_imbalance(symbol)
            if orderbook_manip:
                signals.append(orderbook_manip)
            
            # 11. Cascade Liquidation Setup
            cascade_setup = await self._detect_cascade_liquidation_setup(symbol, whale_data)
            if cascade_setup:
                signals.append(cascade_setup)
            
            # ===== ОБЩИЙ АНАЛИЗ =====
            
            # Kill Zone
            kill_zone = self._check_kill_zone()
            
            # 8. Карта ликвидности
            liquidity_map = await self._build_liquidity_map(symbol, klines_1h)
            
            # 9. Equal Highs/Lows (targets)
            equal_levels = await self._find_equal_levels(klines_1h)
            
            # Определяем общий риск
            overall_risk = self._calculate_overall_risk(signals)
            
            # Рекомендация
            recommendation = self._generate_recommendation(
                signals, overall_risk, kill_zone, liquidity_map, current_price
            )
            
            await self.data_provider.close()
            
            return {
                "signal_type": "manipulation_analysis",
                "score": self._risk_to_score(overall_risk),
                "confidence": self._calculate_confidence(signals),
                "data": {
                    "overall_risk": overall_risk.value,
                    "signals_count": len(signals),
                    "manipulation_signals": [
                        {
                            "type": s.type.value,
                            "risk": s.risk.value,
                            "confidence": s.confidence,
                            "price_level": s.price_level,
                            "direction": s.direction,
                            "description": s.description,
                            "action": s.recommended_action
                        }
                        for s in signals
                    ],
                    "kill_zone": kill_zone,
                    "liquidity_map": {
                        "buy_stops": [
                            {"price": z.price, "strength": z.strength}
                            for z in liquidity_map if z.type == "buy_stops"
                        ],
                        "sell_stops": [
                            {"price": z.price, "strength": z.strength}
                            for z in liquidity_map if z.type == "sell_stops"
                        ]
                    },
                    "equal_levels": equal_levels,
                    "recommendation": recommendation,
                    "current_price": current_price,
                    "whale_data_summary": {
                        "funding_rate": funding_rate,
                        "oi_change": whale_data.get("data", {}).get("open_interest", {}).get("change_24h", 0) if whale_data else 0,
                        "ls_ratio": whale_data.get("data", {}).get("long_short_ratio", {}).get("ratio", 1) if whale_data else 1
                    }
                }
            }
            
        except Exception as e:
            logger.error(f"Manipulation analysis error: {e}")
            return self._empty_result()
    
    async def _detect_stop_hunt(
        self, 
        klines_5m: List[Dict], 
        klines_15m: List[Dict]
    ) -> Optional[ManipulationSignal]:
        """
        Детекция Stop Hunt
        
        Признаки:
        - Резкий spike выше/ниже ключевого уровня
        - Длинная тень (wick) относительно тела
        - Быстрый возврат в предыдущий диапазон
        """
        if not klines_5m or len(klines_5m) < 20:
            return None
        
        recent = klines_5m[-10:]
        
        for i, candle in enumerate(recent):
            o, h, l, c = float(candle['open']), float(candle['high']), float(candle['low']), float(candle['close'])
            
            body = abs(c - o)
            upper_wick = h - max(o, c)
            lower_wick = min(o, c) - l
            
            if body == 0:
                body = 0.0001  # Avoid division by zero
            
            # Верхний Stop Hunt (Bull Trap)
            if upper_wick / body >= self.THRESHOLDS["stop_hunt_wick_ratio"]:
                # Проверяем возврат вниз
                if i < len(recent) - 1:
                    next_candle = recent[i + 1]
                    if float(next_candle['close']) < o:  # Возврат ниже открытия
                        return ManipulationSignal(
                            type=ManipulationType.STOP_HUNT,
                            risk=ManipulationRisk.HIGH,
                            confidence=0.75,
                            price_level=h,
                            direction="bull_trap",
                            description=f"Stop Hunt выше ${h:.2f}. Длинная верхняя тень {upper_wick/body:.1f}x от тела. Вероятен разворот вниз.",
                            recommended_action="fade",
                            invalidation_price=h * 1.005  # +0.5% выше пика
                        )
            
            # Нижний Stop Hunt (Bear Trap)
            if lower_wick / body >= self.THRESHOLDS["stop_hunt_wick_ratio"]:
                if i < len(recent) - 1:
                    next_candle = recent[i + 1]
                    if float(next_candle['close']) > o:
                        return ManipulationSignal(
                            type=ManipulationType.STOP_HUNT,
                            risk=ManipulationRisk.HIGH,
                            confidence=0.75,
                            price_level=l,
                            direction="bear_trap",
                            description=f"Stop Hunt ниже ${l:.2f}. Длинная нижняя тень {lower_wick/body:.1f}x от тела. Вероятен разворот вверх.",
                            recommended_action="fade",
                            invalidation_price=l * 0.995
                        )
        
        return None
    
    async def _detect_liquidity_grab(
        self, 
        klines_5m: List[Dict],
        klines_1h: List[Dict]
    ) -> Optional[ManipulationSignal]:
        """
        Детекция Liquidity Grab
        
        Признаки:
        - Пробой очевидного уровня
        - Моментальный возврат внутрь диапазона
        - Закрытие свечи внутри предыдущего диапазона
        """
        if not klines_1h or len(klines_1h) < 20:
            return None
        
        # Находим ключевые уровни из 1h
        highs = [float(k['high']) for k in klines_1h[-20:]]
        lows = [float(k['low']) for k in klines_1h[-20:]]
        
        recent_high = max(highs[:-3])  # Исключаем последние 3
        recent_low = min(lows[:-3])
        
        current = klines_1h[-1]
        c_high = float(current['high'])
        c_low = float(current['low'])
        c_close = float(current['close'])
        
        # Liquidity Grab сверху
        if c_high > recent_high and c_close < recent_high:
            grab_percent = (c_high - recent_high) / recent_high * 100
            return ManipulationSignal(
                type=ManipulationType.LIQUIDITY_GRAB,
                risk=ManipulationRisk.HIGH,
                confidence=0.7,
                price_level=recent_high,
                direction="bull_trap",
                description=f"Liquidity Grab! Пробой ${recent_high:.2f} на {grab_percent:.2f}% и возврат. Buy stops собраны.",
                recommended_action="wait",
                invalidation_price=c_high * 1.002
            )
        
        # Liquidity Grab снизу
        if c_low < recent_low and c_close > recent_low:
            grab_percent = (recent_low - c_low) / recent_low * 100
            return ManipulationSignal(
                type=ManipulationType.LIQUIDITY_GRAB,
                risk=ManipulationRisk.HIGH,
                confidence=0.7,
                price_level=recent_low,
                direction="bear_trap",
                description=f"Liquidity Grab! Пробой ${recent_low:.2f} на {grab_percent:.2f}% и возврат. Sell stops собраны.",
                recommended_action="wait",
                invalidation_price=c_low * 0.998
            )
        
        return None
    
    async def _detect_fake_breakout(
        self, 
        klines_15m: List[Dict],
        klines_1h: List[Dict]
    ) -> Optional[ManipulationSignal]:
        """
        Детекция Fake Breakout (Ложный пробой)
        """
        if not klines_15m or len(klines_15m) < 20:
            return None
        
        # Ищем консолидацию
        highs = [float(k['high']) for k in klines_15m[-20:-5]]
        lows = [float(k['low']) for k in klines_15m[-20:-5]]
        volumes = [float(k['volume']) for k in klines_15m[-20:-5]]
        
        if not highs:
            return None
        
        range_high = max(highs)
        range_low = min(lows)
        avg_volume = sum(volumes) / len(volumes) if volumes else 0
        
        # Последние 5 свечей - ищем пробой и возврат
        recent = klines_15m[-5:]
        
        breakout_up = False
        breakout_down = False
        breakout_price = 0
        
        for candle in recent:
            h, l, c, v = float(candle['high']), float(candle['low']), float(candle['close']), float(candle['volume'])
            
            if h > range_high * 1.002 and v > avg_volume * 1.5:
                breakout_up = True
                breakout_price = h
            
            if l < range_low * 0.998 and v > avg_volume * 1.5:
                breakout_down = True
                breakout_price = l
        
        # Проверяем возврат
        last_close = float(recent[-1]['close'])
        
        if breakout_up and last_close < range_high:
            return ManipulationSignal(
                type=ManipulationType.FAKE_BREAKOUT,
                risk=ManipulationRisk.HIGH,
                confidence=0.65,
                price_level=range_high,
                direction="bull_trap",
                description=f"Fake Breakout! Пробой ${range_high:.2f} не подтверждён. Цена вернулась в диапазон.",
                recommended_action="fade",
                invalidation_price=breakout_price * 1.005
            )
        
        if breakout_down and last_close > range_low:
            return ManipulationSignal(
                type=ManipulationType.FAKE_BREAKOUT,
                risk=ManipulationRisk.HIGH,
                confidence=0.65,
                price_level=range_low,
                direction="bear_trap",
                description=f"Fake Breakout! Пробой ${range_low:.2f} не подтверждён. Цена вернулась в диапазон.",
                recommended_action="fade",
                invalidation_price=breakout_price * 0.995
            )
        
        return None
    
    async def _detect_wyckoff_events(
        self, 
        klines_1h: List[Dict]
    ) -> Optional[ManipulationSignal]:
        """
        Детекция Wyckoff Spring и Upthrust
        """
        if not klines_1h or len(klines_1h) < 50:
            return None
        
        if not NUMPY_AVAILABLE:
            return None
        
        # Анализируем последние 50 свечей
        closes = [float(k['close']) for k in klines_1h[-50:]]
        highs = [float(k['high']) for k in klines_1h[-50:]]
        lows = [float(k['low']) for k in klines_1h[-50:]]
        
        # Определяем диапазон
        range_high = np.percentile(highs[:-10], 95)
        range_low = np.percentile(lows[:-10], 5)
        
        # Последние 10 свечей
        recent_lows = lows[-10:]
        recent_highs = highs[-10:]
        recent_closes = closes[-10:]
        
        # Spring Detection
        for i in range(len(recent_lows)):
            if recent_lows[i] < range_low:
                if i < len(recent_closes) - 2:
                    if recent_closes[i+1] > range_low and recent_closes[i+2] > recent_closes[i+1]:
                        return ManipulationSignal(
                            type=ManipulationType.SPRING,
                            risk=ManipulationRisk.MEDIUM,
                            confidence=0.7,
                            price_level=range_low,
                            direction="bear_trap",
                            description=f"Wyckoff Spring! Ложный пробой ${range_low:.2f} с возвратом. Накопление завершается.",
                            recommended_action="follow",
                            invalidation_price=min(recent_lows) * 0.99
                        )
        
        # Upthrust Detection
        for i in range(len(recent_highs)):
            if recent_highs[i] > range_high:
                if i < len(recent_closes) - 2:
                    if recent_closes[i+1] < range_high and recent_closes[i+2] < recent_closes[i+1]:
                        return ManipulationSignal(
                            type=ManipulationType.UPTHRUST,
                            risk=ManipulationRisk.MEDIUM,
                            confidence=0.7,
                            price_level=range_high,
                            direction="bull_trap",
                            description=f"Wyckoff Upthrust! Ложный пробой ${range_high:.2f} с возвратом. Распределение завершается.",
                            recommended_action="follow",
                            invalidation_price=max(recent_highs) * 1.01
                        )
        
        return None
    
    async def _detect_funding_manipulation(
        self,
        funding_rate: float,
        open_interest: float,
        long_short_ratio: float
    ) -> Optional[ManipulationSignal]:
        """
        Детекция манипуляции через Funding Rate
        """
        if funding_rate is None:
            return None
        
        extreme_positive = funding_rate >= self.THRESHOLDS["funding_extreme"]
        extreme_negative = funding_rate <= -self.THRESHOLDS["funding_extreme"]
        
        if extreme_positive:
            return ManipulationSignal(
                type=ManipulationType.FUNDING_MANIPULATION,
                risk=ManipulationRisk.HIGH,
                confidence=0.65,
                price_level=0,
                direction="bull_trap",
                description=f"Экстремальный Funding Rate +{funding_rate*100:.4f}%! Лонги переполнены. Вероятен дамп для ликвидаций.",
                recommended_action="avoid",
                invalidation_price=None
            )
        
        if extreme_negative:
            return ManipulationSignal(
                type=ManipulationType.FUNDING_MANIPULATION,
                risk=ManipulationRisk.HIGH,
                confidence=0.65,
                price_level=0,
                direction="bear_trap",
                description=f"Экстремальный Funding Rate {funding_rate*100:.4f}%! Шорты переполнены. Вероятен памп для ликвидаций.",
                recommended_action="avoid",
                invalidation_price=None
            )
        
        return None
    
    async def _detect_volume_anomaly(
        self, 
        klines_5m: List[Dict]
    ) -> Optional[ManipulationSignal]:
        """
        Детекция аномалий объёма
        """
        if not klines_5m or len(klines_5m) < 30:
            return None
        
        volumes = [float(k['volume']) for k in klines_5m[-30:]]
        avg_volume = sum(volumes[:-5]) / len(volumes[:-5]) if len(volumes) > 5 else 1
        
        recent = klines_5m[-5:]
        
        for candle in recent:
            v = float(candle['volume'])
            o, c = float(candle['open']), float(candle['close'])
            price_change = abs(c - o) / o * 100 if o > 0 else 0
            
            volume_ratio = v / avg_volume if avg_volume > 0 else 1
            
            # Огромный объём, но маленькое движение = absorption
            if volume_ratio > 3 and price_change < 0.3:
                direction = "bullish" if c > o else "bearish"
                return ManipulationSignal(
                    type=ManipulationType.SPOOFING,
                    risk=ManipulationRisk.MEDIUM,
                    confidence=0.6,
                    price_level=c,
                    direction=f"{direction}_absorption",
                    description=f"Volume Absorption! Объём {volume_ratio:.1f}x от среднего, но цена почти не двигается. Крупный игрок поглощает.",
                    recommended_action="wait"
                )
            
            # Движение без объёма
            if price_change > 1 and volume_ratio < 0.5:
                direction = "bullish" if c > o else "bearish"
                return ManipulationSignal(
                    type=ManipulationType.FAKE_BREAKOUT,
                    risk=ManipulationRisk.MEDIUM,
                    confidence=0.55,
                    price_level=c,
                    direction=f"weak_{direction}",
                    description=f"Подозрительное движение! Цена +{price_change:.1f}% но объём {volume_ratio:.1f}x от среднего. Вероятен откат.",
                    recommended_action="avoid"
                )
        
        return None
    
    # ==================== ДОПОЛНИТЕЛЬНЫЕ ДЕТЕКТОРЫ ====================
    
    async def _detect_pump_and_dump(
        self, 
        klines_15m: List[Dict],
        klines_1h: List[Dict],
        symbol: str
    ) -> Optional[ManipulationSignal]:
        """
        Детекция Pump & Dump
        
        Признаки PUMP:
        - Параболический рост (>10% за час без новостей)
        - Экспоненциальный рост объёма
        - Отсутствие фундаментальных причин
        """
        if not klines_1h or len(klines_1h) < 24:
            return None
        
        if not NUMPY_AVAILABLE:
            return None
        
        # Анализируем последние 24 часа
        closes = [float(k['close']) for k in klines_1h[-24:]]
        volumes = [float(k['volume']) for k in klines_1h[-24:]]
        
        current_price = closes[-1]
        
        # Ищем параболический рост
        max_gain_in_window = 0
        pump_start_idx = 0
        
        for i in range(len(closes) - 6):
            window_start = closes[i]
            window_end = closes[i + 6]
            
            if window_start > 0:
                gain = (window_end - window_start) / window_start * 100
                if gain > max_gain_in_window:
                    max_gain_in_window = gain
                    pump_start_idx = i
        
        # Анализируем объём во время роста
        if pump_start_idx < len(volumes) - 6:
            pump_volumes = volumes[pump_start_idx:pump_start_idx + 6]
            pre_pump_volumes = volumes[max(0, pump_start_idx - 6):pump_start_idx]
            
            avg_pre_pump_volume = np.mean(pre_pump_volumes) if pre_pump_volumes else 1
            avg_pump_volume = np.mean(pump_volumes) if pump_volumes else 1
            
            volume_spike = avg_pump_volume / avg_pre_pump_volume if avg_pre_pump_volume > 0 else 1
        else:
            volume_spike = 1
        
        # Критерии PUMP
        is_altcoin = symbol not in ["BTC", "ETH", "BTCUSDT", "ETHUSDT"]
        pump_threshold = 10 if is_altcoin else 15
        
        if max_gain_in_window >= pump_threshold and volume_spike >= 2.5:
            # Проверяем не было ли уже дампа
            if pump_start_idx + 6 < len(closes):
                post_pump_prices = closes[pump_start_idx + 6:]
                pump_high = max(closes[pump_start_idx:pump_start_idx + 6])
                
                if post_pump_prices and pump_high > 0:
                    drawdown = (pump_high - current_price) / pump_high * 100
                    
                    if drawdown > 5:
                        return ManipulationSignal(
                            type=ManipulationType.PUMP_AND_DUMP,
                            risk=ManipulationRisk.CRITICAL,
                            confidence=0.8,
                            price_level=pump_high,
                            direction="bull_trap",
                            description=f"🚨 PUMP & DUMP! Рост +{max_gain_in_window:.1f}% с объёмом {volume_spike:.1f}x, уже падение -{drawdown:.1f}%",
                            recommended_action="avoid",
                            invalidation_price=None
                        )
            
            # Pump в процессе
            return ManipulationSignal(
                type=ManipulationType.PUMP_AND_DUMP,
                risk=ManipulationRisk.HIGH,
                confidence=0.7,
                price_level=current_price,
                direction="potential_bull_trap",
                description=f"⚠️ Возможный PUMP! Рост +{max_gain_in_window:.1f}% за 6ч с объёмом {volume_spike:.1f}x. Вероятен DUMP!",
                recommended_action="avoid",
                invalidation_price=None
            )
        
        return None
    
    async def _detect_wash_trading(
        self, 
        klines_5m: List[Dict],
        symbol: str
    ) -> Optional[ManipulationSignal]:
        """
        Детекция Wash Trading (фейковый объём)
        
        Признаки:
        - Высокий объём без движения цены
        - Объём сконцентрирован в определённые периоды
        """
        if not klines_5m or len(klines_5m) < 50:
            return None
        
        if not NUMPY_AVAILABLE:
            return None
        
        suspicious_candles = 0
        total_analyzed = 0
        
        volumes = [float(k['volume']) for k in klines_5m[-50:]]
        avg_volume = np.mean(volumes)
        
        for candle in klines_5m[-30:]:
            o, h, l, c, v = (
                float(candle['open']),
                float(candle['high']),
                float(candle['low']),
                float(candle['close']),
                float(candle['volume'])
            )
            
            if o == 0:
                continue
            
            candle_range = h - l
            range_percent = (candle_range / o) * 100
            volume_ratio = v / avg_volume if avg_volume > 0 else 1
            
            total_analyzed += 1
            
            # Подозрительно: огромный объём, но микро-движение
            if volume_ratio > 2 and range_percent < 0.1:
                suspicious_candles += 1
        
        if total_analyzed > 0:
            suspicious_ratio = suspicious_candles / total_analyzed
            
            if suspicious_ratio > 0.3:
                return ManipulationSignal(
                    type=ManipulationType.WASH_TRADING,
                    risk=ManipulationRisk.MEDIUM,
                    confidence=0.6,
                    price_level=0,
                    direction="neutral",
                    description=f"⚠️ Подозрение на Wash Trading! {suspicious_ratio*100:.0f}% свечей с аномальным объёмом без движения.",
                    recommended_action="caution",
                    invalidation_price=None
                )
        
        return None
    
    async def _detect_round_number_trap(
        self, 
        current_price: float,
        klines_15m: List[Dict]
    ) -> Optional[ManipulationSignal]:
        """
        Детекция ловушки на круглых числах
        
        Круглые числа - психологические уровни где скапливаются стопы
        """
        if not klines_15m:
            return None
        
        # Определяем ближайшие круглые уровни
        round_levels = []
        
        if current_price > 10000:
            increments = [10000, 5000, 1000]
        elif current_price > 1000:
            increments = [1000, 500, 100]
        elif current_price > 100:
            increments = [100, 50, 10]
        elif current_price > 10:
            increments = [10, 5, 1]
        else:
            increments = [1, 0.5, 0.1]
        
        for inc in increments:
            level_above = ((current_price // inc) + 1) * inc
            level_below = (current_price // inc) * inc
            
            round_levels.append({"price": level_above, "type": "above", "strength": inc})
            round_levels.append({"price": level_below, "type": "below", "strength": inc})
        
        # Проверяем близость к круглому числу
        for level in round_levels:
            distance_percent = abs(current_price - level["price"]) / current_price * 100
            
            if distance_percent < 0.5:
                highs = [float(k['high']) for k in klines_15m[-10:]]
                lows = [float(k['low']) for k in klines_15m[-10:]]
                
                level_price = level["price"]
                
                if level["type"] == "above":
                    if any(h > level_price * 1.002 for h in highs) and current_price < level_price:
                        return ManipulationSignal(
                            type=ManipulationType.STOP_HUNT,
                            risk=ManipulationRisk.HIGH,
                            confidence=0.7,
                            price_level=level_price,
                            direction="bull_trap",
                            description=f"🎯 Stop Hunt на круглом числе ${level_price:,.0f}! Пробой и возврат - стопы собраны.",
                            recommended_action="fade",
                            invalidation_price=level_price * 1.01
                        )
                else:
                    if any(l < level_price * 0.998 for l in lows) and current_price > level_price:
                        return ManipulationSignal(
                            type=ManipulationType.STOP_HUNT,
                            risk=ManipulationRisk.HIGH,
                            confidence=0.7,
                            price_level=level_price,
                            direction="bear_trap",
                            description=f"🎯 Stop Hunt на круглом числе ${level_price:,.0f}! Пробой и возврат - стопы собраны.",
                            recommended_action="fade",
                            invalidation_price=level_price * 0.99
                        )
        
        # Предупреждение о близости к круглому числу
        nearest_level = min(round_levels, key=lambda x: abs(current_price - x["price"]))
        distance = abs(current_price - nearest_level["price"]) / current_price * 100
        
        if distance < 1:
            return ManipulationSignal(
                type=ManipulationType.STOP_HUNT,
                risk=ManipulationRisk.MEDIUM,
                confidence=0.5,
                price_level=nearest_level["price"],
                direction="potential_trap",
                description=f"⚠️ Цена близко к ${nearest_level['price']:,.0f} ({distance:.2f}%). Возможен Stop Hunt!",
                recommended_action="caution",
                invalidation_price=None
            )
        
        return None
    
    async def _detect_order_book_imbalance(
        self, 
        symbol: str
    ) -> Optional[ManipulationSignal]:
        """
        Детекция дисбаланса в Order Book (Spoofing)
        """
        try:
            orderbook = await self.data_provider.get_orderbook(symbol, limit=50)
            
            if not orderbook:
                return None
            
            bids = orderbook.get("bids", [])
            asks = orderbook.get("asks", [])
            
            if not bids or not asks:
                return None
            
            # Суммарный объём
            total_bid_volume = sum(float(b[1]) for b in bids[:20])
            total_ask_volume = sum(float(a[1]) for a in asks[:20])
            
            # Средний размер ордера
            avg_bid_size = total_bid_volume / len(bids[:20]) if bids else 0
            avg_ask_size = total_ask_volume / len(asks[:20]) if asks else 0
            
            # Ищем стены
            bid_walls = [b for b in bids[:20] if float(b[1]) > avg_bid_size * 5]
            ask_walls = [a for a in asks[:20] if float(a[1]) > avg_ask_size * 5]
            
            # Дисбаланс
            if total_bid_volume > 0 and total_ask_volume > 0:
                imbalance_ratio = total_bid_volume / total_ask_volume
            else:
                imbalance_ratio = 1
            
            if imbalance_ratio > 3:
                return ManipulationSignal(
                    type=ManipulationType.SPOOFING,
                    risk=ManipulationRisk.MEDIUM,
                    confidence=0.5,
                    price_level=float(bids[0][0]) if bids else 0,
                    direction="potential_support",
                    description=f"📊 Order Book дисбаланс: Bids {imbalance_ratio:.1f}x > Asks. Возможна поддержка или spoofing.",
                    recommended_action="monitor",
                    invalidation_price=None
                )
            elif imbalance_ratio < 0.33:
                return ManipulationSignal(
                    type=ManipulationType.SPOOFING,
                    risk=ManipulationRisk.MEDIUM,
                    confidence=0.5,
                    price_level=float(asks[0][0]) if asks else 0,
                    direction="potential_resistance",
                    description=f"📊 Order Book дисбаланс: Asks {1/imbalance_ratio:.1f}x > Bids. Возможно сопротивление или spoofing.",
                    recommended_action="monitor",
                    invalidation_price=None
                )
            
            if bid_walls:
                wall_price = float(bid_walls[0][0])
                wall_size = float(bid_walls[0][1])
                return ManipulationSignal(
                    type=ManipulationType.SPOOFING,
                    risk=ManipulationRisk.LOW,
                    confidence=0.4,
                    price_level=wall_price,
                    direction="bid_wall",
                    description=f"🧱 Bid Wall на ${wall_price:,.2f} ({wall_size:.2f} coins). Возможен spoofing.",
                    recommended_action="monitor",
                    invalidation_price=None
                )
            
            if ask_walls:
                wall_price = float(ask_walls[0][0])
                wall_size = float(ask_walls[0][1])
                return ManipulationSignal(
                    type=ManipulationType.SPOOFING,
                    risk=ManipulationRisk.LOW,
                    confidence=0.4,
                    price_level=wall_price,
                    direction="ask_wall",
                    description=f"🧱 Ask Wall на ${wall_price:,.2f} ({wall_size:.2f} coins). Возможен spoofing.",
                    recommended_action="monitor",
                    invalidation_price=None
                )
            
            return None
            
        except Exception as e:
            logger.debug(f"Order book analysis error: {e}")
            return None
    
    async def _detect_cascade_liquidation_setup(
        self, 
        symbol: str,
        whale_data: Dict
    ) -> Optional[ManipulationSignal]:
        """
        Детекция подготовки к каскадным ликвидациям
        """
        whale_info = whale_data.get("data", {})
        
        oi_data = whale_info.get("open_interest", {})
        funding_data = whale_info.get("funding_rate", {})
        ls_data = whale_info.get("long_short_ratio", {})
        
        if not oi_data or not funding_data:
            return None
        
        oi_change = oi_data.get("change_24h", 0) if isinstance(oi_data, dict) else 0
        funding = funding_data.get("current", 0) if isinstance(funding_data, dict) else 0
        ls_ratio = ls_data.get("ratio", 1) if isinstance(ls_data, dict) else 1
        
        # Условия для каскадных ликвидаций лонгов
        if oi_change > 10 and funding > 0.0005 and ls_ratio > 1.5:
            return ManipulationSignal(
                type=ManipulationType.FUNDING_MANIPULATION,
                risk=ManipulationRisk.HIGH,
                confidence=0.7,
                price_level=0,
                direction="long_liquidation_setup",
                description=f"🚨 ВНИМАНИЕ! Условия для каскадных ликвидаций ЛОНГОВ:\n"
                           f"• OI вырос +{oi_change:.1f}%\n"
                           f"• Funding {funding*100:.4f}% (экстремум)\n"
                           f"• L/S Ratio {ls_ratio:.2f} (перекос в лонги)\n"
                           f"Вероятен дамп для ликвидаций!",
                recommended_action="avoid_longs",
                invalidation_price=None
            )
        
        # Условия для каскадных ликвидаций шортов
        if oi_change > 10 and funding < -0.0005 and ls_ratio < 0.67:
            return ManipulationSignal(
                type=ManipulationType.FUNDING_MANIPULATION,
                risk=ManipulationRisk.HIGH,
                confidence=0.7,
                price_level=0,
                direction="short_liquidation_setup",
                description=f"🚨 ВНИМАНИЕ! Условия для каскадных ликвидаций ШОРТОВ:\n"
                           f"• OI вырос +{oi_change:.1f}%\n"
                           f"• Funding {funding*100:.4f}% (экстремум)\n"
                           f"• L/S Ratio {ls_ratio:.2f} (перекос в шорты)\n"
                           f"Вероятен памп для ликвидаций!",
                recommended_action="avoid_shorts",
                invalidation_price=None
            )
        
        return None
    
    def _check_kill_zone(self) -> Dict:
        """Проверить текущую Kill Zone"""
        current_hour = datetime.utcnow().hour
        
        active_zones = []
        for zone_name, (start, end) in self.KILL_ZONES.items():
            if start <= current_hour < end:
                active_zones.append(zone_name)
        
        high_manipulation_times = ["london_open", "ny_open", "london_close"]
        is_high_risk = any(zone in active_zones for zone in high_manipulation_times)
        
        return {
            "current_hour_utc": current_hour,
            "active_zones": active_zones,
            "is_kill_zone": len(active_zones) > 0,
            "is_high_manipulation_time": is_high_risk,
            "recommendation": "⚠️ Повышенный риск манипуляций" if is_high_risk else "Нормальное время",
            "best_trading_times": ["После London Open (09:00 UTC)", "После NY Open (15:00 UTC)"]
        }
    
    async def _build_liquidity_map(
        self, 
        symbol: str, 
        klines_1h: List[Dict]
    ) -> List[LiquidityZone]:
        """Построить карту ликвидности"""
        if not klines_1h or len(klines_1h) < 50:
            return []
        
        zones = []
        
        highs = [float(k['high']) for k in klines_1h[-50:]]
        lows = [float(k['low']) for k in klines_1h[-50:]]
        current_price = float(klines_1h[-1]['close'])
        
        # Equal Highs (buy stops выше)
        for i in range(len(highs) - 5):
            for j in range(i + 1, min(i + 10, len(highs))):
                if abs(highs[i] - highs[j]) / highs[i] < self.THRESHOLDS["equal_highs_lows_tolerance"]:
                    level = (highs[i] + highs[j]) / 2
                    if level > current_price:
                        zones.append(LiquidityZone(
                            price=level,
                            strength=70,
                            type="buy_stops"
                        ))
        
        # Equal Lows (sell stops ниже)
        for i in range(len(lows) - 5):
            for j in range(i + 1, min(i + 10, len(lows))):
                if abs(lows[i] - lows[j]) / lows[i] < self.THRESHOLDS["equal_highs_lows_tolerance"]:
                    level = (lows[i] + lows[j]) / 2
                    if level < current_price:
                        zones.append(LiquidityZone(
                            price=level,
                            strength=70,
                            type="sell_stops"
                        ))
        
        # Swing Highs/Lows
        for i in range(2, len(highs) - 2):
            if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
                if highs[i] > current_price:
                    zones.append(LiquidityZone(price=highs[i], strength=60, type="buy_stops"))
        
        for i in range(2, len(lows) - 2):
            if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
                if lows[i] < current_price:
                    zones.append(LiquidityZone(price=lows[i], strength=60, type="sell_stops"))
        
        # Удаляем дубликаты
        unique_zones = []
        seen_prices = set()
        for zone in zones:
            rounded = round(zone.price, 0)
            if rounded not in seen_prices:
                seen_prices.add(rounded)
                unique_zones.append(zone)
        
        return sorted(unique_zones, key=lambda x: x.price)
    
    async def _find_equal_levels(self, klines_1h: List[Dict]) -> Dict:
        """Найти Equal Highs/Lows"""
        if not klines_1h or len(klines_1h) < 20:
            return {"equal_highs": [], "equal_lows": []}
        
        highs = [float(k['high']) for k in klines_1h[-30:]]
        lows = [float(k['low']) for k in klines_1h[-30:]]
        current = float(klines_1h[-1]['close'])
        
        equal_highs = []
        equal_lows = []
        
        tolerance = self.THRESHOLDS["equal_highs_lows_tolerance"]
        
        for i in range(len(highs)):
            for j in range(i + 3, len(highs)):
                diff_percent = abs(highs[i] - highs[j]) / highs[i]
                if diff_percent < tolerance:
                    level = (highs[i] + highs[j]) / 2
                    if level > current and level not in [e["price"] for e in equal_highs]:
                        equal_highs.append({
                            "price": level,
                            "distance_percent": (level - current) / current * 100,
                            "target_type": "buy_stops"
                        })
        
        for i in range(len(lows)):
            for j in range(i + 3, len(lows)):
                diff_percent = abs(lows[i] - lows[j]) / lows[i]
                if diff_percent < tolerance:
                    level = (lows[i] + lows[j]) / 2
                    if level < current and level not in [e["price"] for e in equal_lows]:
                        equal_lows.append({
                            "price": level,
                            "distance_percent": (current - level) / current * 100,
                            "target_type": "sell_stops"
                        })
        
        return {
            "equal_highs": sorted(equal_highs, key=lambda x: x["distance_percent"])[:3],
            "equal_lows": sorted(equal_lows, key=lambda x: x["distance_percent"])[:3]
        }
    
    def _calculate_overall_risk(self, signals: List[ManipulationSignal]) -> ManipulationRisk:
        """Рассчитать общий риск"""
        if not signals:
            return ManipulationRisk.LOW
        
        critical_count = sum(1 for s in signals if s.risk == ManipulationRisk.CRITICAL)
        high_count = sum(1 for s in signals if s.risk == ManipulationRisk.HIGH)
        medium_count = sum(1 for s in signals if s.risk == ManipulationRisk.MEDIUM)
        
        if critical_count > 0:
            return ManipulationRisk.CRITICAL
        elif high_count >= 2:
            return ManipulationRisk.CRITICAL
        elif high_count >= 1:
            return ManipulationRisk.HIGH
        elif medium_count >= 2:
            return ManipulationRisk.HIGH
        elif medium_count >= 1:
            return ManipulationRisk.MEDIUM
        else:
            return ManipulationRisk.LOW
    
    def _generate_recommendation(
        self, 
        signals: List[ManipulationSignal],
        risk: ManipulationRisk,
        kill_zone: Dict,
        liquidity_map: List[LiquidityZone],
        current_price: float
    ) -> Dict:
        """Сгенерировать рекомендацию"""
        
        if risk == ManipulationRisk.CRITICAL:
            return {
                "action": "STOP",
                "message": "🚨 КРИТИЧЕСКИЙ РИСК МАНИПУЛЯЦИИ! Не открывать новые позиции.",
                "wait_time": "Минимум 1-2 часа или до окончания kill zone"
            }
        
        if risk == ManipulationRisk.HIGH:
            trap_directions = [s.direction for s in signals if s.direction in ["bull_trap", "bear_trap"]]
            
            if "bull_trap" in trap_directions:
                return {
                    "action": "FADE_LONG",
                    "message": "⚠️ Высокий риск Bull Trap. Лонги опасны. Рассмотреть шорт после подтверждения.",
                    "confirmation_needed": "Закрытие свечи ниже уровня пробоя"
                }
            elif "bear_trap" in trap_directions:
                return {
                    "action": "FADE_SHORT",
                    "message": "⚠️ Высокий риск Bear Trap. Шорты опасны. Рассмотреть лонг после подтверждения.",
                    "confirmation_needed": "Закрытие свечи выше уровня пробоя"
                }
        
        if kill_zone.get("is_high_manipulation_time"):
            return {
                "action": "CAUTION",
                "message": "⏰ Kill Zone активна. Повышенный риск манипуляций. Торговать с уменьшенным размером.",
                "risk_reduction": "50%"
            }
        
        if risk == ManipulationRisk.MEDIUM:
            return {
                "action": "CAUTION",
                "message": "⚡ Умеренный риск. Торговать можно, но с осторожностью.",
                "tips": ["Используйте tight stops", "Не гонитесь за пробоями", "Дождитесь подтверждения"]
            }
        
        return {
            "action": "SAFE",
            "message": "✅ Низкий риск манипуляций. Нормальные условия для торговли.",
            "tips": ["Следуйте стратегии", "Управляйте риском"]
        }
    
    def _risk_to_score(self, risk: ManipulationRisk) -> int:
        """Конвертировать риск в score"""
        mapping = {
            ManipulationRisk.CRITICAL: -50,
            ManipulationRisk.HIGH: -30,
            ManipulationRisk.MEDIUM: -15,
            ManipulationRisk.LOW: 0,
            ManipulationRisk.SAFE: 10
        }
        return mapping.get(risk, 0)
    
    def _calculate_confidence(self, signals: List[ManipulationSignal]) -> float:
        """Рассчитать общую уверенность"""
        if not signals:
            return 0.5
        
        confidences = [s.confidence for s in signals]
        return min(0.9, sum(confidences) / len(confidences) + 0.1 * len(confidences))
    
    def _empty_result(self) -> Dict:
        return {
            "signal_type": "manipulation_analysis",
            "score": 0,
            "confidence": 0.3,
            "data": {
                "overall_risk": "unknown",
                "manipulation_signals": [],
                "kill_zone": self._check_kill_zone(),
                "error": "Analysis failed"
            }
        }


# Глобальный instance
manipulation_detector = ManipulationDetector()
