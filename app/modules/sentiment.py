"""
Модуль 4: Sentiment Analysis (ПРОДВИНУТЫЙ)
Fear & Greed Index + анализ экстремумов + исторический контекст
"""
import aiohttp
import logging
from typing import Dict, Any, Tuple
from dataclasses import dataclass
from datetime import datetime
from .base import BaseModule, Signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class SentimentMetrics:
    """Метрики настроения рынка"""
    # Fear & Greed Index
    fear_greed_value: int = 50
    fear_greed_classification: str = "Neutral"
    
    # Исторический контекст
    fear_greed_yesterday: int = 50
    fear_greed_week_ago: int = 50
    fear_greed_month_ago: int = 50
    
    # Тренд настроения
    sentiment_trend: str = "stable"  # improving / worsening / stable
    sentiment_change_24h: int = 0
    sentiment_change_7d: int = 0
    
    # Экстремумы
    is_extreme: bool = False
    extreme_type: str = "none"  # extreme_fear / extreme_greed / none
    days_in_extreme: int = 0
    
    # Исторические данные для контекста
    avg_30d: float = 50
    min_30d: int = 50
    max_30d: int = 50


class SentimentModule(BaseModule):
    """Продвинутый модуль анализа настроения рынка"""
    
    name = "sentiment"
    weight = 0.10
    
    FEAR_GREED_URL = "https://api.alternative.me/fng/"
    
    # Исторические данные для контекста
    # При каком Fear & Greed были хорошие точки входа
    HISTORICAL_CONTEXT = {
        "extreme_fear_zones": [10, 20],      # Исторически отличные точки входа
        "fear_zones": [20, 35],               # Хорошие точки входа
        "neutral_zones": [35, 65],            # Нейтрально
        "greed_zones": [65, 80],              # Осторожность
        "extreme_greed_zones": [80, 100]      # Исторически плохие точки входа
    }
    
    def __init__(self):
        self._session = None
    
    async def _get_session(self):
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Закрыть HTTP сессию"""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    async def get_data(self, symbol: str = "BTC") -> Dict[str, Any]:
        """Получить данные о настроении рынка"""
        session = await self._get_session()
        metrics = SentimentMetrics()
        
        try:
            # Получаем историю за 30 дней
            async with session.get(f"{self.FEAR_GREED_URL}?limit=31") as resp:
                if resp.status != 200:
                    return {"metrics": metrics}
                
                data = await resp.json()
                fng_data = data.get("data", [])
                
                if not fng_data:
                    return {"metrics": metrics}
                
                # Текущее значение
                current = fng_data[0]
                metrics.fear_greed_value = int(current.get("value", 50))
                metrics.fear_greed_classification = current.get("value_classification", "Neutral")
                
                # Исторические значения
                if len(fng_data) > 1:
                    metrics.fear_greed_yesterday = int(fng_data[1].get("value", 50))
                    metrics.sentiment_change_24h = metrics.fear_greed_value - metrics.fear_greed_yesterday
                
                if len(fng_data) > 7:
                    metrics.fear_greed_week_ago = int(fng_data[7].get("value", 50))
                    metrics.sentiment_change_7d = metrics.fear_greed_value - metrics.fear_greed_week_ago
                
                if len(fng_data) > 30:
                    metrics.fear_greed_month_ago = int(fng_data[30].get("value", 50))
                
                # Статистика за 30 дней
                values = [int(d.get("value", 50)) for d in fng_data[:30]]
                if values:
                    metrics.avg_30d = sum(values) / len(values)
                    metrics.min_30d = min(values)
                    metrics.max_30d = max(values)
                
                # Определяем тренд настроения
                metrics.sentiment_trend = self._determine_trend(metrics)
                
                # Проверяем экстремумы
                metrics.is_extreme, metrics.extreme_type = self._check_extreme(metrics.fear_greed_value)
                
                # Считаем дни в экстремуме
                if metrics.is_extreme:
                    metrics.days_in_extreme = self._count_extreme_days(fng_data, metrics.extreme_type)
                
                return {"metrics": metrics, "history": values}
                
        except Exception as e:
            logger.error(f"Fear & Greed fetch error: {e}")
            return {"metrics": metrics}
    
    def _determine_trend(self, metrics: SentimentMetrics) -> str:
        """Определить тренд настроения"""
        change_24h = metrics.sentiment_change_24h
        change_7d = metrics.sentiment_change_7d
        
        # Улучшение (рост от страха к жадности)
        if change_24h > 5 and change_7d > 10:
            return "strongly_improving"
        elif change_24h > 0 and change_7d > 5:
            return "improving"
        # Ухудшение (падение от жадности к страху)
        elif change_24h < -5 and change_7d < -10:
            return "strongly_worsening"
        elif change_24h < 0 and change_7d < -5:
            return "worsening"
        else:
            return "stable"
    
    def _check_extreme(self, value: int) -> Tuple[bool, str]:
        """Проверить находимся ли в экстремальной зоне"""
        if value <= 20:
            return True, "extreme_fear"
        elif value >= 80:
            return True, "extreme_greed"
        else:
            return False, "none"
    
    def _count_extreme_days(self, fng_data: list, extreme_type: str) -> int:
        """Посчитать сколько дней подряд в экстремуме"""
        days = 0
        threshold = 20 if extreme_type == "extreme_fear" else 80
        
        for d in fng_data:
            value = int(d.get("value", 50))
            if extreme_type == "extreme_fear" and value <= threshold:
                days += 1
            elif extreme_type == "extreme_greed" and value >= threshold:
                days += 1
            else:
                break
        
        return days
    
    async def analyze(self, symbol: str) -> Signal:
        """
        Анализ настроения рынка
        
        ВАЖНО: Fear & Greed используется как КОНТР-ИНДИКАТОР
        - Extreme Fear (0-20) = Исторически лучшее время для покупки
        - Extreme Greed (80-100) = Исторически худшее время для покупки
        """
        try:
            data = await self.get_data(symbol)
            metrics: SentimentMetrics = data.get("metrics", SentimentMetrics())
            
            fg_value = metrics.fear_greed_value
            
            signals = []
            reasons = []
            
            # --- Основной сигнал (КОНТР-ИНДИКАТОР) ---
            main_signal, main_reason = self._analyze_fear_greed(metrics)
            signals.append(main_signal)
            reasons.append(main_reason)
            
            # --- Тренд настроения ---
            trend_signal, trend_reason = self._analyze_trend(metrics)
            signals.append(trend_signal)
            if trend_reason:
                reasons.append(trend_reason)
            
            # --- Экстремум и его длительность ---
            if metrics.is_extreme:
                extreme_signal, extreme_reason = self._analyze_extreme(metrics)
                signals.append(extreme_signal)
                reasons.append(extreme_reason)
            
            # --- Сравнение со средним ---
            avg_signal, avg_reason = self._compare_with_average(metrics)
            signals.append(avg_signal)
            if avg_reason:
                reasons.append(avg_reason)
            
            # Итоговый сигнал
            avg_signal_value = sum(signals) / len(signals) if signals else 0
            
            if avg_signal_value > 0.5:
                signal_type = SignalType.BULLISH
            elif avg_signal_value < -0.5:
                signal_type = SignalType.BEARISH
            else:
                signal_type = SignalType.NEUTRAL
            
            # Уверенность выше при экстремумах
            confidence = 0.4
            if metrics.is_extreme:
                confidence = 0.75
            elif fg_value < 30 or fg_value > 70:
                confidence = 0.6
            
            output_data = {
                "fear_greed": metrics.fear_greed_value,
                "classification": metrics.fear_greed_classification,
                "change_24h": metrics.sentiment_change_24h,
                "change_7d": metrics.sentiment_change_7d,
                "trend": metrics.sentiment_trend,
                "is_extreme": metrics.is_extreme,
                "extreme_type": metrics.extreme_type,
                "days_in_extreme": metrics.days_in_extreme,
                "avg_30d": round(metrics.avg_30d, 1)
            }
            
            return Signal(
                source=self.name,
                symbol=symbol,
                signal_type=signal_type,
                confidence=confidence,
                reason=" | ".join([r for r in reasons if r]),
                data=output_data
            )
        finally:
            # Закрываем сессию после анализа
            try:
                await self.close()
            except Exception:
                pass
    
    def _analyze_fear_greed(self, metrics: SentimentMetrics) -> Tuple[float, str]:
        """Анализ Fear & Greed как контр-индикатора"""
        fg = metrics.fear_greed_value
        classification = metrics.fear_greed_classification
        
        if fg <= 10:
            return 2.0, f"🔥 EXTREME FEAR ({fg}) - Исторически лучшее время покупать!"
        elif fg <= 20:
            return 1.5, f"😱 Extreme Fear ({fg}) - Отличная возможность для входа"
        elif fg <= 30:
            return 1.0, f"😰 Fear ({fg}) - Рынок напуган, хорошие цены"
        elif fg <= 45:
            return 0.4, f"😟 {classification} ({fg}) - Осторожный оптимизм"
        elif fg <= 55:
            return 0, f"😐 {classification} ({fg}) - Рынок в балансе"
        elif fg <= 70:
            return -0.4, f"😊 {classification} ({fg}) - Растущий оптимизм"
        elif fg <= 80:
            return -1.0, f"🤑 Greed ({fg}) - Рынок оптимистичен, осторожность"
        elif fg <= 90:
            return -1.5, f"😵 Extreme Greed ({fg}) - Высокий риск коррекции"
        else:
            return -2.0, f"🚨 EXTREME GREED ({fg}) - Исторически худшее время покупать!"
    
    def _analyze_trend(self, metrics: SentimentMetrics) -> Tuple[float, str]:
        """Анализ тренда настроения"""
        trend = metrics.sentiment_trend
        
        if trend == "strongly_improving":
            return 0.3, f"📈 Настроение быстро улучшается (+{metrics.sentiment_change_7d} за неделю)"
        elif trend == "improving":
            return 0.15, f"📈 Настроение улучшается"
        elif trend == "strongly_worsening":
            return -0.3, f"📉 Настроение быстро ухудшается ({metrics.sentiment_change_7d} за неделю)"
        elif trend == "worsening":
            return -0.15, f"📉 Настроение ухудшается"
        else:
            return 0, ""
    
    def _analyze_extreme(self, metrics: SentimentMetrics) -> Tuple[float, str]:
        """Анализ экстремальных значений"""
        days = metrics.days_in_extreme
        extreme_type = metrics.extreme_type
        
        if extreme_type == "extreme_fear":
            if days >= 7:
                return 1.5, f"💎 {days} дней в Extreme Fear - сильный сигнал на покупку"
            elif days >= 3:
                return 1.0, f"⏰ {days} дня в Extreme Fear - накопление"
            else:
                return 0.5, f"⚡ Начало Extreme Fear ({days} день)"
        
        elif extreme_type == "extreme_greed":
            if days >= 7:
                return -1.5, f"⚠️ {days} дней в Extreme Greed - высокий риск"
            elif days >= 3:
                return -1.0, f"🔔 {days} дня в Extreme Greed - осторожность"
            else:
                return -0.5, f"⚡ Начало Extreme Greed ({days} день)"
        
        return 0, ""
    
    def _compare_with_average(self, metrics: SentimentMetrics) -> Tuple[float, str]:
        """Сравнение с 30-дневным средним"""
        current = metrics.fear_greed_value
        avg = metrics.avg_30d
        diff = current - avg
        
        if diff < -20:
            return 0.4, f"Ниже среднего на {abs(diff):.0f} пунктов"
        elif diff > 20:
            return -0.4, f"Выше среднего на {diff:.0f} пунктов"
        else:
            return 0, ""
