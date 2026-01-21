"""
AGGREGATOR - Мозг системы (ОБНОВЛЁННЫЙ)
Собирает сигналы от всех модулей и формирует итоговую рекомендацию
"""
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from .base import Signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class AggregatedAnalysis:
    """Результат агрегированного анализа"""
    symbol: str
    score: float                    # -100 до +100
    recommendation: str             # STRONG BUY / BUY / HOLD / SELL / STRONG SELL
    confidence: float               # 0.0 - 1.0
    signals: List[Signal] = field(default_factory=list)
    breakdown: Dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    
    # Дополнительные поля
    bullish_count: int = 0
    bearish_count: int = 0
    neutral_count: int = 0
    
    strongest_bullish: str = ""
    strongest_bearish: str = ""
    
    risk_level: str = "medium"      # low / medium / high
    timeframe: str = "short"        # short / medium / long
    
    timestamp: datetime = field(default_factory=datetime.utcnow)


class Aggregator:
    """
    Агрегатор сигналов от всех модулей
    Использует взвешенную систему для итоговой оценки
    """
    
    # Веса модулей (сумма должна = 1.0)
    MODULE_WEIGHTS = {
        "technical": 0.30,      # Технический анализ - основа
        "market_data": 0.25,    # Рыночные данные (Funding, OI)
        "whale": 0.20,          # Активность китов
        "news": 0.15,           # Новости
        "sentiment": 0.10,      # Настроение рынка
    }
    
    # Коэффициенты корреляции сигналов
    # Если несколько модулей согласны - усиливаем сигнал
    CORRELATION_BONUS = 1.2
    
    def __init__(self, modules: Dict[str, Any]):
        """
        Args:
            modules: Словарь {название: экземпляр модуля}
        """
        self.modules = modules
    
    async def analyze(self, symbol: str) -> AggregatedAnalysis:
        """
        Собрать данные со всех модулей и агрегировать
        """
        signals = []
        breakdown = {}
        errors = []
        
        # Собираем сигналы от каждого модуля
        for name, module in self.modules.items():
            try:
                signal = await module.analyze(symbol)
                signals.append(signal)
                
                breakdown[name] = {
                    "signal_type": signal.signal_type.value,
                    "confidence": round(signal.confidence, 2),
                    "reason": signal.reason,
                    "weight": self.MODULE_WEIGHTS.get(name, 0.1),
                    "data": signal.data
                }
                
                logger.info(f"[{symbol}] {name}: {signal.signal_type.value} ({signal.confidence:.0%})")
                
            except Exception as e:
                logger.error(f"[{symbol}] Module {name} error: {e}")
                errors.append(name)
                breakdown[name] = {
                    "signal_type": "error",
                    "confidence": 0,
                    "reason": f"Ошибка: {str(e)[:50]}",
                    "weight": 0,
                    "data": {}
                }
        
        # Рассчитываем метрики
        score = self._calculate_score(signals)
        score = self._apply_correlation_bonus(score, signals)
        
        recommendation = self._get_recommendation(score)
        confidence = self._calculate_confidence(signals)
        risk_level = self._assess_risk(signals, score)
        
        # Подсчёт сигналов по типу
        bullish_count = sum(1 for s in signals if s.signal_type == SignalType.BULLISH)
        bearish_count = sum(1 for s in signals if s.signal_type == SignalType.BEARISH)
        neutral_count = sum(1 for s in signals if s.signal_type == SignalType.NEUTRAL)
        
        # Находим самые сильные сигналы
        strongest_bullish, strongest_bearish = self._find_strongest_signals(signals)
        
        # Генерируем summary
        summary = self._generate_summary(symbol, score, signals, breakdown)
        
        return AggregatedAnalysis(
            symbol=symbol,
            score=round(score, 1),
            recommendation=recommendation,
            confidence=round(confidence, 2),
            signals=signals,
            breakdown=breakdown,
            summary=summary,
            bullish_count=bullish_count,
            bearish_count=bearish_count,
            neutral_count=neutral_count,
            strongest_bullish=strongest_bullish,
            strongest_bearish=strongest_bearish,
            risk_level=risk_level
        )
    
    def _calculate_score(self, signals: List[Signal]) -> float:
        """Рассчитать взвешенный score от -100 до +100"""
        if not signals:
            return 0.0
        
        total_score = 0.0
        total_weight = 0.0
        
        for signal in signals:
            weight = self.MODULE_WEIGHTS.get(signal.source, 0.1)
            
            # Конвертируем тип сигнала в число
            if signal.signal_type == SignalType.BULLISH:
                value = signal.confidence * 100
            elif signal.signal_type == SignalType.BEARISH:
                value = -signal.confidence * 100
            else:
                value = 0
            
            total_score += value * weight
            total_weight += weight
        
        if total_weight == 0:
            return 0.0
        
        return total_score / total_weight
    
    def _apply_correlation_bonus(self, score: float, signals: List[Signal]) -> float:
        """Применить бонус за согласованность сигналов"""
        if len(signals) < 3:
            return score
        
        bullish = sum(1 for s in signals if s.signal_type == SignalType.BULLISH)
        bearish = sum(1 for s in signals if s.signal_type == SignalType.BEARISH)
        
        # Если 4+ модуля согласны
        agreement_ratio = max(bullish, bearish) / len(signals)
        
        if agreement_ratio >= 0.8:  # 80%+ согласны
            return score * self.CORRELATION_BONUS
        elif agreement_ratio >= 0.6:  # 60%+ согласны
            return score * 1.1
        
        return score
    
    def _get_recommendation(self, score: float) -> str:
        """Получить рекомендацию на основе score"""
        if score >= 70:
            return "🟢🟢 STRONG BUY"
        elif score >= 40:
            return "🟢 BUY"
        elif score >= 15:
            return "🟢 WEAK BUY"
        elif score >= -15:
            return "🟡 HOLD"
        elif score >= -40:
            return "🔴 WEAK SELL"
        elif score >= -70:
            return "🔴 SELL"
        else:
            return "🔴🔴 STRONG SELL"
    
    def _calculate_confidence(self, signals: List[Signal]) -> float:
        """Рассчитать общую уверенность"""
        if not signals:
            return 0.0
        
        # Взвешенное среднее уверенности
        total_conf = 0
        total_weight = 0
        
        for signal in signals:
            weight = self.MODULE_WEIGHTS.get(signal.source, 0.1)
            total_conf += signal.confidence * weight
            total_weight += weight
        
        return total_conf / total_weight if total_weight > 0 else 0
    
    def _assess_risk(self, signals: List[Signal], score: float) -> str:
        """Оценить уровень риска"""
        # Смешанные сигналы = высокий риск
        bullish = sum(1 for s in signals if s.signal_type == SignalType.BULLISH)
        bearish = sum(1 for s in signals if s.signal_type == SignalType.BEARISH)
        
        # Сильный конфликт сигналов
        if bullish >= 2 and bearish >= 2:
            return "high"
        
        # Сильный сигнал
        if abs(score) > 60:
            return "medium"
        
        # Слабый сигнал
        if abs(score) < 20:
            return "high"  # Неопределённость = риск
        
        return "medium"
    
    def _find_strongest_signals(self, signals: List[Signal]) -> tuple:
        """Найти самые сильные бычий и медвежий сигналы"""
        strongest_bullish = ""
        strongest_bearish = ""
        max_bull_conf = 0
        max_bear_conf = 0
        
        for signal in signals:
            if signal.signal_type == SignalType.BULLISH and signal.confidence > max_bull_conf:
                max_bull_conf = signal.confidence
                strongest_bullish = f"{signal.source}: {signal.reason[:50]}"
            elif signal.signal_type == SignalType.BEARISH and signal.confidence > max_bear_conf:
                max_bear_conf = signal.confidence
                strongest_bearish = f"{signal.source}: {signal.reason[:50]}"
        
        return strongest_bullish, strongest_bearish
    
    def _generate_summary(
        self, 
        symbol: str, 
        score: float, 
        signals: List[Signal],
        breakdown: Dict
    ) -> str:
        """Сгенерировать текстовое резюме"""
        bullish = sum(1 for s in signals if s.signal_type == SignalType.BULLISH)
        bearish = sum(1 for s in signals if s.signal_type == SignalType.BEARISH)
        neutral = sum(1 for s in signals if s.signal_type == SignalType.NEUTRAL)
        
        summary = f"📊 Анализ {symbol}: Score {score:+.0f}/100\n"
        summary += f"📈 Модули: {bullish}🟢 | {bearish}🔴 | {neutral}⚪\n\n"
        
        # Ключевые сигналы
        summary += "🔑 Ключевые факторы:\n"
        
        for name, data in breakdown.items():
            if data["signal_type"] == "error":
                continue
            
            emoji = "🟢" if data["signal_type"] == "bullish" else "🔴" if data["signal_type"] == "bearish" else "⚪"
            conf = data["confidence"]
            reason = data["reason"][:60] if data["reason"] else "Нет данных"
            
            summary += f"{emoji} {name.upper()} ({conf:.0%}): {reason}\n"
        
        return summary
