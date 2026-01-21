"""
Signal Generator - Генератор торговых сигналов
"""
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta

from app.core.config import settings
from app.modules import (
    TechnicalModule, MarketDataModule, NewsModule,
    SentimentModule, WhaleModule, Aggregator
)
from app.services.ai.openrouter import openrouter_analyzer
from .models import (
    TradeSignal, Direction, SignalStrength, 
    TradingMode, TriggerType
)
from .event_watchers import TriggerEvent

logger = logging.getLogger(__name__)


class SignalGenerator:
    """Генератор торговых сигналов на основе анализа модулей"""
    
    # Пороги для разных режимов торговли (оптимизированы для реальных сигналов)
    THRESHOLDS = {
        TradingMode.SCALPING: {
            "min_score": 25,           # Низкий порог для скальпинга
            "min_confidence": 0.4,
            "stop_loss_percent": 1.0,
            "take_profit_multiplier": 1.5,
            "expiry_minutes": 30
        },
        TradingMode.SWING: {
            "min_score": 35,           # Понижен с 55
            "min_confidence": 0.45,
            "stop_loss_percent": 2.0,
            "take_profit_multiplier": 2.0,
            "expiry_minutes": 240
        },
        TradingMode.POSITION: {
            "min_score": 50,           # Понижен с 65
            "min_confidence": 0.5,
            "stop_loss_percent": 3.0,
            "take_profit_multiplier": 2.5,
            "expiry_minutes": 1440
        },
        TradingMode.HOLD: {
            "min_score": 60,           # Понижен с 75
            "min_confidence": 0.55,
            "stop_loss_percent": 5.0,
            "take_profit_multiplier": 3.0,
            "expiry_minutes": 10080  # 1 неделя
        }
    }
    
    # Пороги для срочных сигналов (по триггеру)
    URGENT_THRESHOLD_REDUCTION = 10  # Снижаем порог на 10 для срочных
    
    def __init__(self, bybit_provider, cryptocompare_key: str):
        self.bybit = bybit_provider
        self.cryptocompare_key = cryptocompare_key
        self.ai_analyzer = openrouter_analyzer
        
        # Инициализируем модули
        self.modules = {
            "technical": TechnicalModule(bybit_provider),
            "market_data": MarketDataModule(bybit_provider),
            "news": NewsModule(cryptocompare_key),
            "sentiment": SentimentModule(),
            "whale": WhaleModule("")  # Без API ключа пока
        }
        
        self.aggregator = Aggregator(self.modules)
    
    async def generate_signal(
        self,
        symbol: str,
        trading_mode: TradingMode = TradingMode.SWING,
        trigger: Optional[TriggerEvent] = None
    ) -> Optional[TradeSignal]:
        """
        Сгенерировать торговый сигнал для монеты
        
        Args:
            symbol: Символ монеты (BTC, ETH)
            trading_mode: Режим торговли
            trigger: Триггер события (если срочный анализ)
        
        Returns:
            TradeSignal или None если сигнала нет
        """
        logger.info(f"=== Generating signal for {symbol} (mode: {trading_mode.value}) ===")
        
        # Получаем пороги для режима
        thresholds = self.THRESHOLDS[trading_mode].copy()
        logger.info(f"Thresholds: min_score={thresholds['min_score']}, min_confidence={thresholds['min_confidence']}")
        
        # Для срочных сигналов снижаем порог
        is_urgent = trigger is not None
        if is_urgent:
            thresholds["min_score"] -= self.URGENT_THRESHOLD_REDUCTION
        
        try:
            # Выполняем агрегированный анализ
            analysis = await self.aggregator.analyze(symbol)
            
            logger.info(f"Analysis result for {symbol}: score={analysis.score:.1f}, confidence={analysis.confidence:.2f}, recommendation={analysis.recommendation}")
            
            # Проверяем пороги
            score = abs(analysis.score)
            
            if score < thresholds["min_score"]:
                logger.info(f"Score {score:.1f} below threshold {thresholds['min_score']} for {symbol}")
                return None
            
            if analysis.confidence < thresholds["min_confidence"]:
                logger.info(f"Confidence {analysis.confidence:.2f} below threshold {thresholds['min_confidence']} for {symbol}")
                return None
            
            # Определяем направление
            direction = Direction.LONG if analysis.score > 0 else Direction.SHORT
            
            # Определяем силу сигнала
            if score >= 70:
                strength = SignalStrength.STRONG
            elif score >= 50:
                strength = SignalStrength.MODERATE
            else:
                strength = SignalStrength.WEAK
            
            # Получаем текущую цену
            current_price = analysis.breakdown.get("technical", {}).get("data", {}).get("price", 0)
            
            if current_price == 0:
                ticker = await self.bybit.get_ticker(symbol)
                current_price = ticker.get("price", 0)
            
            if current_price == 0:
                logger.error(f"Could not get price for {symbol}")
                return None
            
            # Рассчитываем SL и TP
            sl_percent = thresholds["stop_loss_percent"]
            tp_multiplier = thresholds["take_profit_multiplier"]
            
            if direction == Direction.LONG:
                stop_loss = current_price * (1 - sl_percent / 100)
                take_profit = current_price * (1 + sl_percent * tp_multiplier / 100)
            else:  # SHORT
                stop_loss = current_price * (1 + sl_percent / 100)
                take_profit = current_price * (1 - sl_percent * tp_multiplier / 100)
            
            # Генерируем AI объяснение
            ai_reasoning = await self._generate_ai_reasoning(
                symbol, direction, analysis, trigger
            )
            
            # Создаём сигнал
            signal = TradeSignal(
                symbol=symbol,
                direction=direction,
                score=analysis.score,
                confidence=analysis.confidence,
                strength=strength,
                entry_price=current_price,
                stop_loss=round(stop_loss, 2),
                take_profit=round(take_profit, 2),
                risk_reward_ratio=tp_multiplier,
                trading_mode=trading_mode,
                trigger_type=trigger.trigger_type if trigger else TriggerType.SCHEDULED,
                modules_data=analysis.breakdown,
                ai_reasoning=ai_reasoning,
                is_urgent=is_urgent,
                expires_at=datetime.utcnow() + timedelta(minutes=thresholds["expiry_minutes"])
            )
            
            logger.info(f"✅ Signal generated: {symbol} {direction.value} @ {current_price}")
            
            return signal
            
        except Exception as e:
            logger.error(f"Signal generation error for {symbol}: {e}")
            return None
    
    async def _generate_ai_reasoning(
        self,
        symbol: str,
        direction: Direction,
        analysis,
        trigger: Optional[TriggerEvent]
    ) -> str:
        """Сгенерировать AI объяснение для сигнала"""
        
        # Собираем данные для промпта
        modules_summary = []
        for name, data in analysis.breakdown.items():
            signal_type = data.get("signal_type", "neutral")
            emoji = "🟢" if signal_type == "bullish" else "🔴" if signal_type == "bearish" else "⚪"
            modules_summary.append(f"{emoji} {name}: {data.get('reason', 'N/A')}")
        
        trigger_info = ""
        if trigger:
            trigger_info = f"\n\n🚨 ТРИГГЕР: {trigger.trigger_type.value}\n{trigger.message}"
        
        prompt = f"""
Ты профессиональный крипто-трейдер. Объясни торговый сигнал простым языком.

Монета: {symbol}
Направление: {direction.value}
Score: {analysis.score:+.0f}/100
Уверенность: {analysis.confidence:.0%}

Данные модулей:
{chr(10).join(modules_summary)}
{trigger_info}

Напиши краткое объяснение (3-4 предложения):
1. Почему такое решение?
2. Какие факторы ключевые?
3. На что обратить внимание?

Используй эмодзи и простой язык.
"""
        
        try:
            reasoning = await self.ai_analyzer.analyze(
                symbol=symbol,
                market_data={
                    "prompt": prompt,
                    "score": analysis.score,
                    "direction": direction.value
                }
            )
            return reasoning[:500] if reasoning else ""  # Ограничиваем длину
            
        except Exception as e:
            logger.error(f"AI reasoning error: {e}")
            return f"{'📈' if direction == Direction.LONG else '📉'} {direction.value} сигнал на основе анализа {len(analysis.breakdown)} модулей. Score: {analysis.score:+.0f}"
    
    async def scan_all_symbols(
        self,
        symbols: List[str],
        trading_mode: TradingMode = TradingMode.SWING
    ) -> List[TradeSignal]:
        """Сканировать все монеты и найти сигналы"""
        signals = []
        
        for symbol in symbols:
            try:
                signal = await self.generate_signal(symbol, trading_mode)
                if signal:
                    signals.append(signal)
            except Exception as e:
                logger.error(f"Scan error for {symbol}: {e}")
        
        # Сортируем по силе сигнала
        signals.sort(key=lambda s: abs(s.score), reverse=True)
        
        return signals
