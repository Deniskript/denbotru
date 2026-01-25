"""
Trading Engine - Главный координатор торговой системы
"""
import asyncio
import logging
from typing import Optional, List, Dict, Any, Callable
from datetime import datetime

from app.core.config import settings
from app.core.database import db
from app.services.data_providers.bybit import BybitProvider
from app.services.activity_logger import activity_logger, ActivityType
from .models import TradingMode, TradeSignal, TriggerType
from .event_watchers import EventWatcherManager, TriggerEvent
from .signal_generator import SignalGenerator
from .position_manager import PositionManager
from .statistics import StatisticsTracker
from .notifier import get_notifier

logger = logging.getLogger(__name__)


class TradingEngine:
    """
    Главный координатор торговой системы
    
    Управляет:
    - Event Watchers (мониторинг триггеров)
    - Signal Generator (генерация сигналов)
    - Position Manager (управление позициями)
    - Statistics Tracker (статистика)
    """
    
    # Интервалы анализа по режимам (секунды)
    ANALYSIS_INTERVALS = {
        TradingMode.SCALPING: 60,      # Каждую минуту
        TradingMode.SWING: 300,        # Каждые 5 минут
        TradingMode.POSITION: 900,     # Каждые 15 минут
        TradingMode.HOLD: 3600,        # Каждый час
    }
    
    # Монеты для отслеживания
    DEFAULT_SYMBOLS = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "MATIC"]
    
    def __init__(self, user_id: int = 0):
        self.user_id = user_id
        self.trading_mode = TradingMode.SWING
        self.symbols = self.DEFAULT_SYMBOLS.copy()
        self.is_running = False
        
        # Инициализируем компоненты
        self.bybit = BybitProvider()
        self.signal_generator = SignalGenerator(
            self.bybit,
            settings.cryptocompare_api_key or ""
        )
        self.position_manager = PositionManager(user_id, self.bybit)
        self.statistics = StatisticsTracker(user_id)
        
        # Event Watchers
        self.event_manager = EventWatcherManager(
            self.bybit,
            settings.cryptocompare_api_key or ""
        )
        self.event_manager.set_trigger_callback(self._on_trigger)
        
        # Callbacks для уведомлений
        self.on_signal: Optional[Callable] = None
        self.on_position_opened: Optional[Callable] = None
        self.on_position_closed: Optional[Callable] = None
        
        # Очередь сигналов
        self.signal_queue: List[TradeSignal] = []
    
    def set_mode(self, mode: TradingMode):
        """Установить режим торговли"""
        self.trading_mode = mode
        logger.info(f"Trading mode set to: {mode.value}")
    
    def set_symbols(self, symbols: List[str]):
        """Установить монеты для отслеживания"""
        self.symbols = symbols
        logger.info(f"Tracking symbols: {symbols}")
    
    def set_callbacks(
        self,
        on_signal: Callable = None,
        on_position_opened: Callable = None,
        on_position_closed: Callable = None
    ):
        """Установить callbacks для уведомлений"""
        self.on_signal = on_signal
        self.on_position_opened = on_position_opened
        self.on_position_closed = on_position_closed
    
    async def start(self):
        """Запустить Trading Engine"""
        if self.is_running:
            logger.warning("Trading Engine already running")
            return
        
        self.is_running = True
        logger.info("🚀 Trading Engine started")
        activity_logger.success(f"Trading Engine запущен (режим: {self.trading_mode.value})")
        
        # Запускаем параллельные задачи
        await asyncio.gather(
            self._run_event_watchers(),
            self._run_scheduled_analysis(),
            self._run_position_monitor(),
            return_exceptions=True
        )
    
    async def stop(self):
        """Остановить Trading Engine"""
        self.is_running = False
        await self.event_manager.stop()
        await self.bybit.close()
        logger.info("🛑 Trading Engine stopped")
        activity_logger.info("Trading Engine остановлен")
    
    async def _run_event_watchers(self):
        """Запустить мониторинг событий"""
        await self.event_manager.start()
    
    async def _run_scheduled_analysis(self):
        """Запустить плановый анализ через Decision Brain"""
        interval = self.ANALYSIS_INTERVALS[self.trading_mode]
        
        # Увеличиваем интервал для Brain анализа (минимум 60 секунд)
        brain_interval = max(interval, 60)
        
        while self.is_running:
            try:
                logger.info(f"🧠 Running Brain analysis for {len(self.symbols)} symbols...")
                activity_logger.start_cycle(len(self.symbols))
                
                signals_generated = 0
                
                for symbol in self.symbols:
                    try:
                        # Используем Brain для генерации сигнала
                        signal = await self.signal_generator.generate_signal_via_brain(
                            symbol,
                            self.trading_mode
                        )
                        
                        if signal:
                            # direction уже строка в BrainTradeSignal
                            direction = signal.direction if isinstance(signal.direction, str) else signal.direction.value
                            activity_logger.signal(symbol, direction, signal.score)
                            await self._process_signal(signal)
                            signals_generated += 1
                            
                            # Ограничиваем количество сигналов за цикл
                            if signals_generated >= 2:
                                logger.info("Max signals per cycle reached (2)")
                                break
                        
                        # Пауза между монетами (3 сек для Brain)
                        await asyncio.sleep(3)
                        
                    except Exception as e:
                        activity_logger.error(f"Ошибка Brain анализа {symbol}: {str(e)}")
                        logger.error(f"Brain analysis error for {symbol}: {e}")
                
                # Конец цикла
                activity_logger.end_cycle(brain_interval // 60)
                logger.info(f"🧠 Cycle complete: {signals_generated} signals generated")
                
            except Exception as e:
                logger.error(f"Scheduled Brain analysis error: {e}")
                activity_logger.error(f"Ошибка цикла Brain анализа: {str(e)}")
            
            await asyncio.sleep(brain_interval)
    
    async def _run_position_monitor(self):
        """Мониторинг открытых позиций (SL/TP)"""
        while self.is_running:
            try:
                events = await self.position_manager.update_positions()
                
                for event in events:
                    logger.info(f"Position event: {event['type']} - {event['message']}")
                    
                    # Логируем закрытие позиции
                    if event.get("trade"):
                        trade = event["trade"]
                        activity_logger.position_closed(
                            trade.symbol,
                            trade.pnl,
                            event.get("type", "closed")
                        )
                    
                    # Вызываем callback
                    if self.on_position_closed and event.get("trade"):
                        await self.on_position_closed(event)
                
            except Exception as e:
                logger.error(f"Position monitor error: {e}")
            
            await asyncio.sleep(30)  # Каждые 30 секунд
    
    async def _on_trigger(self, trigger: TriggerEvent):
        """Обработчик триггеров от Event Watchers"""
        logger.info(f"🔔 Trigger received: {trigger.trigger_type.value} - {trigger.symbol}")
        
        # Определяем символ для анализа
        symbol = trigger.symbol
        if symbol == "MARKET":
            # Для общерыночных триггеров анализируем топ монеты
            symbols_to_analyze = ["BTC", "ETH", "SOL"]
        else:
            symbols_to_analyze = [symbol]
        
        # Срочный анализ
        for sym in symbols_to_analyze:
            signal = await self.signal_generator.generate_signal(
                sym,
                self.trading_mode,
                trigger
            )
            
            if signal:
                signal.is_urgent = True
                await self._process_signal(signal)
    
    async def _process_signal(self, signal: TradeSignal):
        """Обработать сигнал"""
        direction_str = signal.direction if isinstance(signal.direction, str) else signal.direction.value
        logger.info(f"📊 Signal: {signal.symbol} {direction_str} (Score: {signal.score:+.0f})")
        
        # Добавляем в очередь
        self.signal_queue.append(signal)
        
        # Ограничиваем размер очереди
        if len(self.signal_queue) > 100:
            self.signal_queue = self.signal_queue[-50:]
        
        # Вызываем callback
        if self.on_signal:
            await self.on_signal(signal)
        
        # ОТПРАВЛЯЕМ СИГНАЛ В TELEGRAM ВСЕМ ПОДПИСЧИКАМ
        try:
            notifier = get_notifier()
            if notifier:
                await notifier.broadcast_signal(signal)
                logger.info(f"📤 Signal broadcasted to Telegram: {signal.symbol}")
        except Exception as e:
            logger.error(f"Failed to broadcast signal: {e}")
        
        # Пробуем открыть позицию
        position = await self.position_manager.open_position(signal)
        
        if position:
            pos_direction = position.direction if isinstance(position.direction, str) else position.direction.value
            logger.info(f"✅ Position opened: {position.symbol} {pos_direction}")
            
            # Логируем открытие
            activity_logger.position_opened(
                position.symbol,
                pos_direction,
                position.entry_price
            )
            
            if self.on_position_opened:
                await self.on_position_opened(position, signal)
    
    async def get_status(self) -> Dict[str, Any]:
        """Получить статус Trading Engine"""
        open_positions = await self.position_manager.get_open_positions()
        stats = await self.statistics.get_stats("day")
        
        return {
            "is_running": self.is_running,
            "trading_mode": self.trading_mode.value,
            "symbols": self.symbols,
            "open_positions": len(open_positions),
            "positions": [p.to_dict() for p in open_positions],
            "today_stats": {
                "trades": stats.total_trades,
                "win_rate": stats.win_rate,
                "pnl": stats.total_pnl
            },
            "recent_signals": [s.to_dict() for s in self.signal_queue[-5:]]
        }
    
    async def manual_analyze(self, symbol: str) -> Optional[TradeSignal]:
        """Выполнить ручной анализ монеты"""
        signal = await self.signal_generator.generate_signal(
            symbol,
            self.trading_mode
        )
        return signal
    
    async def close_all_positions(self, reason: str = "Manual close all") -> List[Dict]:
        """Закрыть все открытые позиции"""
        results = []
        positions = await self.position_manager.get_open_positions()
        
        for position in positions:
            trade = await self.position_manager.manual_close_position(
                position.id,
                reason
            )
            
            if trade:
                results.append({
                    "symbol": position.symbol,
                    "pnl": position.pnl,
                    "status": "closed"
                })
        
        return results
