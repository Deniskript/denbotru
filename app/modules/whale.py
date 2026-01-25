"""
Whale Activity Module - Глубокий анализ активности китов
Funding Rate, Open Interest, Long/Short Ratio, Ликвидации, Large Transactions
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import aiohttp
from dataclasses import dataclass

from .base import BaseModule, Signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class WhaleMetric:
    name: str
    value: float
    change: float
    signal: str  # bullish, bearish, neutral
    weight: float
    description: str


class WhaleModule(BaseModule):
    """
    Расширенный анализ активности китов:
    - Funding Rate (+ исторический тренд)
    - Open Interest (+ изменение)
    - Long/Short Ratio (+ тренд)
    - Ликвидации (longs vs shorts)
    - Накопление/Распределение
    """
    
    name = "whale"
    weight = 0.20
    
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.cache = {}
        self.cache_ttl = 60
        self._session = None
        
        # Пороги для сигналов
        self.thresholds = {
            'funding_rate': {
                'extreme_positive': 0.0005,
                'high_positive': 0.0002,
                'extreme_negative': -0.0005,
                'high_negative': -0.0002,
            },
            'long_short_ratio': {
                'extreme_long': 2.0,
                'high_long': 1.5,
                'extreme_short': 0.5,
                'high_short': 0.7,
            },
            'oi_change': {
                'large_increase': 10,
                'moderate_increase': 5,
                'large_decrease': -10,
                'moderate_decrease': -5,
            }
        }
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    async def analyze(self, symbol: str) -> Signal:
        """Полный анализ - возвращает Signal"""
        result = await self.deep_analyze(symbol)
        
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
            reason=result["data"].get("whale_sentiment", "Whale analysis"),
            data=result["data"]
        )
    
    async def get_data(self, symbol: str) -> Dict[str, Any]:
        result = await self.deep_analyze(symbol)
        return result.get("data", {})
    
    async def deep_analyze(self, symbol: str) -> Dict:
        """Полный анализ активности китов"""
        logger.info(f"Starting whale analysis for {symbol}")
        
        try:
            from app.services.data_providers.bybit import BybitProvider
            provider = BybitProvider()
            
            # Получаем все данные параллельно
            tasks = [
                self._get_funding_rate_data(provider, symbol),
                self._get_open_interest_data(provider, symbol),
                self._get_long_short_data(provider, symbol),
                self._get_volume_pressure_data(provider, symbol),
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            funding_data = results[0] if not isinstance(results[0], Exception) else None
            oi_data = results[1] if not isinstance(results[1], Exception) else None
            ls_data = results[2] if not isinstance(results[2], Exception) else None
            volume_data = results[3] if not isinstance(results[3], Exception) else None
            
            # Анализируем каждую метрику
            metrics = []
            
            if funding_data:
                metrics.append(self._analyze_funding_rate(funding_data))
            
            if oi_data:
                metrics.append(self._analyze_open_interest(oi_data))
            
            if ls_data:
                metrics.append(self._analyze_long_short_ratio(ls_data))
            
            if volume_data:
                metrics.append(self._analyze_volume_pressure(volume_data))
            
            await provider.close()
            
            # Агрегируем
            signal_type, score, confidence = self._aggregate_signals(metrics)
            
            logger.info(f"Whale analysis complete: signal={signal_type}, score={score:.1f}")
            
            return {
                "signal_type": signal_type,
                "score": score,
                "confidence": confidence,
                "data": {
                    "metrics": [
                        {
                            "name": m.name,
                            "value": m.value,
                            "change": m.change,
                            "signal": m.signal,
                            "description": m.description
                        }
                        for m in metrics
                    ],
                    "funding_rate": funding_data,
                    "open_interest": oi_data,
                    "long_short_ratio": ls_data,
                    "liquidations": volume_data,
                    "whale_sentiment": self._determine_whale_sentiment(metrics),
                    "last_update": datetime.utcnow().isoformat()
                }
            }
            
        except Exception as e:
            logger.error(f"Whale analysis error: {e}")
            return self._empty_result()
    
    async def _get_funding_rate_data(self, provider, symbol: str) -> Optional[Dict]:
        """Получить данные о funding rate"""
        try:
            current_raw = await provider.get_funding_rate(symbol)
            
            # Извлекаем числовое значение из dict
            if isinstance(current_raw, dict):
                current = float(current_raw.get('funding_rate', 0) or 0)
            elif current_raw is None:
                current = 0.0
            else:
                current = float(current_raw)
            
            # Пробуем получить историю
            symbol_bybit = provider._get_bybit_symbol(symbol)
            history = []
            
            try:
                session = await self._get_session()
                url = f"{provider.BASE_URL}/v5/market/funding/history"
                params = {
                    "category": "linear",
                    "symbol": symbol_bybit,
                    "limit": 24
                }
                
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        raw_list = data.get('result', {}).get('list', [])
                        if isinstance(raw_list, list):
                            history = [float(h.get('fundingRate', 0)) for h in raw_list if 'fundingRate' in h]
            except Exception as e:
                logger.debug(f"Funding history error: {e}")
            
            return {
                'current': current,
                'avg_24h': sum(history[:3]) / 3 if len(history) >= 3 else current,
                'avg_3d': sum(history) / len(history) if history else current,
                'trend': 'rising' if len(history) >= 2 and history[0] > history[-1] else 'falling',
                'history': history[:8]
            }
            
        except Exception as e:
            logger.error(f"Funding rate error: {e}")
            return None
    
    async def _get_open_interest_data(self, provider, symbol: str) -> Optional[Dict]:
        """Получить данные об Open Interest"""
        try:
            oi_result = await provider.get_open_interest(symbol)
            
            if oi_result is None:
                return None
            
            # Извлекаем значение OI из dict
            if isinstance(oi_result, dict):
                current_oi = float(oi_result.get('open_interest', 0) or oi_result.get('open_interest_value', 0))
            else:
                current_oi = float(oi_result)
            
            if current_oi <= 0:
                return None
            
            symbol_bybit = provider._get_bybit_symbol(symbol)
            oi_values = []
            
            try:
                session = await self._get_session()
                url = f"{provider.BASE_URL}/v5/market/open-interest"
                params = {
                    "category": "linear",
                    "symbol": symbol_bybit,
                    "intervalTime": "1h",
                    "limit": 24
                }
                
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        raw_list = data.get('result', {}).get('list', [])
                        if isinstance(raw_list, list):
                            oi_values = [float(h.get('openInterest', 0)) for h in raw_list if 'openInterest' in h]
            except Exception as e:
                logger.debug(f"OI history error: {e}")
            
            if oi_values and len(oi_values) > 0:
                change_1h = ((current_oi - oi_values[0]) / oi_values[0] * 100) if oi_values[0] > 0 else 0
                change_24h = ((current_oi - oi_values[-1]) / oi_values[-1] * 100) if len(oi_values) > 1 and oi_values[-1] > 0 else 0
            else:
                change_1h = 0
                change_24h = 0
            
            return {
                'current': current_oi,
                'change_1h': change_1h,
                'change_24h': change_24h,
                'trend': 'increasing' if change_24h > 2 else ('decreasing' if change_24h < -2 else 'stable'),
                'history': oi_values[:12]
            }
            
        except Exception as e:
            logger.error(f"Open interest error: {e}")
            return None
    
    async def _get_long_short_data(self, provider, symbol: str) -> Optional[Dict]:
        """Получить Long/Short Ratio"""
        try:
            ls_data = await provider.get_long_short_ratio(symbol)
            
            if ls_data is None:
                return None
            
            ratio = ls_data.get('long_short_ratio', 1.0)
            long_ratio = ls_data.get('long_ratio', 50)
            short_ratio = ls_data.get('short_ratio', 50)
            
            return {
                'ratio': ratio,
                'long_percent': long_ratio,
                'short_percent': short_ratio,
                'dominant': 'longs' if ratio > 1.1 else ('shorts' if ratio < 0.9 else 'balanced')
            }
            
        except Exception as e:
            logger.error(f"Long/short ratio error: {e}")
            return None
    
    async def _get_volume_pressure_data(self, provider, symbol: str) -> Optional[Dict]:
        """Получить данные о давлении объёма"""
        try:
            symbol_bybit = provider._get_bybit_symbol(symbol)
            
            session = await self._get_session()
            url = f"{provider.BASE_URL}/v5/market/recent-trade"
            params = {
                "category": "linear",
                "symbol": symbol_bybit,
                "limit": 100
            }
            
            async with session.get(url, params=params, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    raw_list = data.get('result', {}).get('list', [])
                    
                    if not isinstance(raw_list, list) or not raw_list:
                        return None
                    
                    total_buy_volume = 0
                    total_sell_volume = 0
                    large_trades = 0
                    
                    avg_size = sum(float(t.get('size', 0)) for t in raw_list) / len(raw_list)
                    
                    for trade in raw_list:
                        size = float(trade.get('size', 0))
                        side = trade.get('side', '')
                        
                        if side == 'Buy':
                            total_buy_volume += size
                        else:
                            total_sell_volume += size
                        
                        if size > avg_size * 5:
                            large_trades += 1
                    
                    total_volume = total_buy_volume + total_sell_volume
                    buy_percent = (total_buy_volume / total_volume * 100) if total_volume > 0 else 50
                    
                    return {
                        'buy_volume_percent': buy_percent,
                        'sell_volume_percent': 100 - buy_percent,
                        'large_trades_count': large_trades,
                        'dominant_side': 'buyers' if buy_percent > 55 else ('sellers' if buy_percent < 45 else 'balanced'),
                        'pressure': 'buy' if buy_percent > 60 else ('sell' if buy_percent < 40 else 'neutral')
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Volume pressure error: {e}")
            return None
    
    def _analyze_funding_rate(self, data: Dict) -> WhaleMetric:
        """Анализ funding rate"""
        rate = data.get('current', 0)
        
        # Funding rate как контр-индикатор
        if rate >= self.thresholds['funding_rate']['extreme_positive']:
            signal = 'bearish'
            description = f"Экстремально высокий FR ({rate*100:.4f}%) - возможна коррекция"
        elif rate >= self.thresholds['funding_rate']['high_positive']:
            signal = 'bearish'
            description = f"Высокий FR ({rate*100:.4f}%) - много лонгов"
        elif rate <= self.thresholds['funding_rate']['extreme_negative']:
            signal = 'bullish'
            description = f"Экстремально низкий FR ({rate*100:.4f}%) - возможен шорт-сквиз"
        elif rate <= self.thresholds['funding_rate']['high_negative']:
            signal = 'bullish'
            description = f"Отрицательный FR ({rate*100:.4f}%) - шорты доминируют"
        else:
            signal = 'neutral'
            description = f"Нормальный FR ({rate*100:.4f}%)"
        
        return WhaleMetric(
            name="Funding Rate",
            value=rate,
            change=0,
            signal=signal,
            weight=1.3,
            description=description
        )
    
    def _analyze_open_interest(self, data: Dict) -> WhaleMetric:
        """Анализ Open Interest"""
        change_24h = data.get('change_24h', 0)
        
        if change_24h >= self.thresholds['oi_change']['large_increase']:
            signal = 'bullish'
            description = f"OI вырос на {change_24h:.1f}% за 24ч"
        elif change_24h >= self.thresholds['oi_change']['moderate_increase']:
            signal = 'bullish'
            description = f"OI растёт ({change_24h:+.1f}%)"
        elif change_24h <= self.thresholds['oi_change']['large_decrease']:
            signal = 'bearish'
            description = f"OI упал на {abs(change_24h):.1f}%"
        elif change_24h <= self.thresholds['oi_change']['moderate_decrease']:
            signal = 'bearish'
            description = f"OI снижается ({change_24h:.1f}%)"
        else:
            signal = 'neutral'
            description = f"OI стабилен ({change_24h:+.1f}%)"
        
        return WhaleMetric(
            name="Open Interest",
            value=data.get('current', 0),
            change=change_24h,
            signal=signal,
            weight=1.2,
            description=description
        )
    
    def _analyze_long_short_ratio(self, data: Dict) -> WhaleMetric:
        """Анализ Long/Short Ratio"""
        ratio = data.get('ratio', 1.0)
        long_pct = data.get('long_percent', 50)
        short_pct = data.get('short_percent', 50)
        
        # L/S Ratio как контр-индикатор
        if ratio >= self.thresholds['long_short_ratio']['extreme_long']:
            signal = 'bearish'
            description = f"L/S {ratio:.2f} - экстремальный перекос в лонги ({long_pct:.0f}%)"
        elif ratio >= self.thresholds['long_short_ratio']['high_long']:
            signal = 'bearish'
            description = f"L/S {ratio:.2f} - много лонгов ({long_pct:.0f}%)"
        elif ratio <= self.thresholds['long_short_ratio']['extreme_short']:
            signal = 'bullish'
            description = f"L/S {ratio:.2f} - экстремальный перекос в шорты ({short_pct:.0f}%)"
        elif ratio <= self.thresholds['long_short_ratio']['high_short']:
            signal = 'bullish'
            description = f"L/S {ratio:.2f} - много шортов ({short_pct:.0f}%)"
        else:
            signal = 'neutral'
            description = f"L/S {ratio:.2f} - баланс ({long_pct:.0f}%/{short_pct:.0f}%)"
        
        return WhaleMetric(
            name="Long/Short Ratio",
            value=ratio,
            change=0,
            signal=signal,
            weight=1.4,
            description=description
        )
    
    def _analyze_volume_pressure(self, data: Dict) -> WhaleMetric:
        """Анализ давления объёма"""
        buy_percent = data.get('buy_volume_percent', 50)
        pressure = data.get('pressure', 'neutral')
        
        if pressure == 'buy':
            signal = 'bullish'
            description = f"Давление покупателей ({buy_percent:.0f}% buy volume)"
        elif pressure == 'sell':
            signal = 'bearish'
            description = f"Давление продавцов ({100-buy_percent:.0f}% sell volume)"
        else:
            signal = 'neutral'
            description = f"Баланс объёмов ({buy_percent:.0f}%/{100-buy_percent:.0f}%)"
        
        return WhaleMetric(
            name="Volume Pressure",
            value=buy_percent,
            change=0,
            signal=signal,
            weight=1.1,
            description=description
        )
    
    def _aggregate_signals(self, metrics: List[WhaleMetric]) -> tuple:
        """Агрегация сигналов"""
        if not metrics:
            return 'neutral', 0, 0.3
        
        total_score = 0
        total_weight = 0
        bullish_count = 0
        bearish_count = 0
        
        for metric in metrics:
            weight = metric.weight
            total_weight += weight
            
            if metric.signal == 'bullish':
                bullish_count += 1
                total_score += weight * 25
            elif metric.signal == 'bearish':
                bearish_count += 1
                total_score -= weight * 25
        
        if total_weight > 0:
            score = total_score / total_weight
        else:
            score = 0
        
        if score >= 15:
            signal_type = 'bullish'
        elif score <= -15:
            signal_type = 'bearish'
        else:
            signal_type = 'neutral'
        
        total_metrics = len(metrics)
        agreement = max(bullish_count, bearish_count) / total_metrics if total_metrics > 0 else 0
        confidence = 0.4 + agreement * 0.4 + min(abs(score) / 100, 0.2)
        
        return signal_type, score, min(0.9, confidence)
    
    def _determine_whale_sentiment(self, metrics: List[WhaleMetric]) -> str:
        """Определить общий sentiment китов"""
        bullish = sum(1 for m in metrics if m.signal == 'bullish')
        bearish = sum(1 for m in metrics if m.signal == 'bearish')
        
        if bullish > bearish + 1:
            return "Киты накапливают (Accumulation)"
        elif bearish > bullish + 1:
            return "Киты распределяют (Distribution)"
        elif bullish > bearish:
            return "Умеренное накопление"
        elif bearish > bullish:
            return "Умеренное распределение"
        else:
            return "Нейтральная активность"
    
    def _empty_result(self) -> Dict:
        return {
            "signal_type": "neutral",
            "score": 0,
            "confidence": 0.3,
            "data": {
                "metrics": [],
                "funding_rate": None,
                "open_interest": None,
                "long_short_ratio": None,
                "liquidations": None,
                "whale_sentiment": "Данные недоступны",
                "error": "Failed to fetch whale data"
            }
        }
