"""
Activity Logger - Система логирования активности бота в реальном времени
Показывает что бот делает прямо сейчас
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import deque

logger = logging.getLogger(__name__)


class ActivityType(Enum):
    # Состояния
    IDLE = "idle"
    ANALYZING = "analyzing"
    COMPARING = "comparing"
    WAITING = "waiting"
    
    # Действия
    SIGNAL_GENERATED = "signal_generated"
    POSITION_OPENED = "position_opened"
    POSITION_CLOSED = "position_closed"
    
    # Ошибки
    ERROR = "error"
    WARNING = "warning"
    
    # Информация
    INFO = "info"
    SUCCESS = "success"


@dataclass
class ActivityLog:
    timestamp: datetime
    type: ActivityType
    message: str
    details: Dict = field(default_factory=dict)
    symbol: Optional[str] = None


class ActivityLogger:
    """
    Логгер активности бота для отображения в UI
    """
    
    def __init__(self, max_logs: int = 100):
        self.logs: deque = deque(maxlen=max_logs)
        self.current_status = ActivityType.IDLE
        self.current_action = "Ожидание запуска"
        self.current_symbol: Optional[str] = None
        self._subscribers: List[Callable] = []
    
    def log(
        self, 
        activity_type: ActivityType, 
        message: str, 
        details: Dict = None,
        symbol: str = None
    ):
        """Добавить лог"""
        entry = ActivityLog(
            timestamp=datetime.utcnow(),
            type=activity_type,
            message=message,
            details=details or {},
            symbol=symbol
        )
        
        self.logs.append(entry)
        self.current_status = activity_type
        self.current_action = message
        self.current_symbol = symbol
        
        # Уведомляем подписчиков
        for callback in self._subscribers:
            try:
                callback(entry)
            except Exception as e:
                logger.error(f"Subscriber callback error: {e}")
        
        logger.debug(f"[{activity_type.value}] {message}")
    
    def subscribe(self, callback: Callable):
        """Подписаться на обновления"""
        self._subscribers.append(callback)
    
    def unsubscribe(self, callback: Callable):
        """Отписаться"""
        if callback in self._subscribers:
            self._subscribers.remove(callback)
    
    def get_recent_logs(self, limit: int = 20) -> List[Dict]:
        """Получить последние логи"""
        recent = list(self.logs)[-limit:]
        return [
            {
                "timestamp": log.timestamp.isoformat(),
                "time_ago": self._format_time_ago(log.timestamp),
                "type": log.type.value,
                "message": log.message,
                "details": log.details,
                "symbol": log.symbol,
                "icon": self._get_icon(log.type)
            }
            for log in reversed(recent)
        ]
    
    def get_current_status(self) -> Dict:
        """Текущий статус бота"""
        return {
            "status": self.current_status.value,
            "action": self.current_action,
            "symbol": self.current_symbol,
            "icon": self._get_icon(self.current_status),
            "color": self._get_color(self.current_status)
        }
    
    def _get_icon(self, activity_type: ActivityType) -> str:
        """Иконка для типа активности"""
        icons = {
            ActivityType.IDLE: "⏸️",
            ActivityType.ANALYZING: "🔍",
            ActivityType.COMPARING: "📊",
            ActivityType.WAITING: "⏳",
            ActivityType.SIGNAL_GENERATED: "📡",
            ActivityType.POSITION_OPENED: "🟢",
            ActivityType.POSITION_CLOSED: "🔴",
            ActivityType.ERROR: "❌",
            ActivityType.WARNING: "⚠️",
            ActivityType.INFO: "ℹ️",
            ActivityType.SUCCESS: "✅",
        }
        return icons.get(activity_type, "•")
    
    def _get_color(self, activity_type: ActivityType) -> str:
        """Цвет для типа"""
        colors = {
            ActivityType.IDLE: "gray",
            ActivityType.ANALYZING: "blue",
            ActivityType.COMPARING: "purple",
            ActivityType.WAITING: "yellow",
            ActivityType.SIGNAL_GENERATED: "blue",
            ActivityType.POSITION_OPENED: "green",
            ActivityType.POSITION_CLOSED: "red",
            ActivityType.ERROR: "red",
            ActivityType.WARNING: "orange",
            ActivityType.INFO: "blue",
            ActivityType.SUCCESS: "green",
        }
        return colors.get(activity_type, "gray")
    
    def _format_time_ago(self, dt: datetime) -> str:
        """Форматирование времени"""
        delta = datetime.utcnow() - dt
        seconds = int(delta.total_seconds())
        
        if seconds < 60:
            return f"{seconds} сек назад"
        elif seconds < 3600:
            return f"{seconds // 60} мин назад"
        else:
            return f"{seconds // 3600} ч назад"
    
    # ==================== УДОБНЫЕ МЕТОДЫ ====================
    
    def analyzing(self, symbol: str, module: str = None):
        """Лог: анализируем"""
        msg = f"Анализирую {symbol}"
        if module:
            msg += f" ({module})"
        self.log(ActivityType.ANALYZING, msg, symbol=symbol)
    
    def comparing(self, symbol: str, details: str = None):
        """Лог: сравниваем"""
        msg = f"Сравниваю данные {symbol}"
        if details:
            msg += f": {details}"
        self.log(ActivityType.COMPARING, msg, symbol=symbol)
    
    def waiting(self, reason: str = None):
        """Лог: ожидание"""
        msg = reason or "Ожидание следующего цикла анализа"
        self.log(ActivityType.WAITING, msg)
    
    def signal(self, symbol: str, direction: str, score: float):
        """Лог: сигнал"""
        self.log(
            ActivityType.SIGNAL_GENERATED,
            f"Сигнал {symbol}: {direction} (score: {score:+.0f})",
            details={"direction": direction, "score": score},
            symbol=symbol
        )
    
    def position_opened(self, symbol: str, direction: str, price: float):
        """Лог: позиция открыта"""
        self.log(
            ActivityType.POSITION_OPENED,
            f"Открыта позиция {symbol} {direction} @ ${price:,.2f}",
            details={"direction": direction, "price": price},
            symbol=symbol
        )
    
    def position_closed(self, symbol: str, pnl: float, reason: str = None):
        """Лог: позиция закрыта"""
        pnl_str = f"+${pnl:.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
        msg = f"Закрыта позиция {symbol}: {pnl_str}"
        if reason:
            msg += f" ({reason})"
        self.log(
            ActivityType.POSITION_CLOSED,
            msg,
            details={"pnl": pnl, "reason": reason},
            symbol=symbol
        )
    
    def error(self, message: str, details: Dict = None):
        """Лог: ошибка"""
        self.log(ActivityType.ERROR, f"Ошибка: {message}", details=details)
    
    def warning(self, message: str):
        """Лог: предупреждение"""
        self.log(ActivityType.WARNING, message)
    
    def info(self, message: str):
        """Лог: информация"""
        self.log(ActivityType.INFO, message)
    
    def success(self, message: str):
        """Лог: успех"""
        self.log(ActivityType.SUCCESS, message)
    
    def start_cycle(self, symbols_count: int):
        """Начало цикла анализа"""
        self.log(ActivityType.INFO, f"Начинаю цикл анализа ({symbols_count} монет)")
    
    def end_cycle(self, next_in_minutes: int):
        """Конец цикла анализа"""
        self.waiting(f"Следующий анализ через {next_in_minutes} мин")


# Глобальный instance
activity_logger = ActivityLogger()
