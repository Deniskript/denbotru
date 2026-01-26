"""
Модели данных для Trading Engine
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum


class Direction(str, Enum):
    """Направление сделки"""
    LONG = "LONG"
    SHORT = "SHORT"


class PositionStatus(str, Enum):
    """Статус позиции"""
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    STOPPED = "STOPPED"      # Закрыта по Stop Loss
    TAKE_PROFIT = "TAKE_PROFIT"  # Закрыта по Take Profit


class SignalStrength(str, Enum):
    """Сила сигнала"""
    STRONG = "STRONG"        # Score > 70
    MODERATE = "MODERATE"    # Score 50-70
    WEAK = "WEAK"           # Score 30-50


class TradingMode(str, Enum):
    """Режим торговли"""
    SCALPING = "SCALPING"       # 100+ сделок/день, держим 5-30 мин
    SWING = "SWING"             # 5-20 сделок/день, держим часы-дни
    POSITION = "POSITION"       # 1-5 сделок/неделю, держим дни-недели
    HOLD = "HOLD"               # Долгосрочно, держим недели-месяцы


class TriggerType(str, Enum):
    """Тип триггера для срочного анализа"""
    SCHEDULED = "SCHEDULED"         # Плановый анализ
    BREAKING_NEWS = "BREAKING_NEWS" # Важная новость
    WHALE_MOVE = "WHALE_MOVE"       # Крупная транзакция кита
    PRICE_SPIKE = "PRICE_SPIKE"     # Резкое движение цены
    FUNDING_EXTREME = "FUNDING_EXTREME"  # Экстремальный funding
    LIQUIDATION_CASCADE = "LIQUIDATION_CASCADE"  # Массовые ликвидации
    SENTIMENT_EXTREME = "SENTIMENT_EXTREME"  # Экстремальный Fear & Greed


@dataclass
class TradeSignal:
    """Торговый сигнал"""
    id: Optional[int] = None
    symbol: str = ""
    direction: Direction = Direction.LONG
    score: float = 0
    confidence: float = 0
    strength: SignalStrength = SignalStrength.WEAK
    
    # Цены
    entry_price: float = 0
    stop_loss: float = 0
    take_profit: float = 0
    
    # Риск
    risk_percent: float = 2.0      # % от депозита на сделку
    risk_reward_ratio: float = 1.5  # Risk:Reward
    
    # Метаданные
    trading_mode: TradingMode = TradingMode.SWING
    trigger_type: TriggerType = TriggerType.SCHEDULED
    
    # Данные модулей
    modules_data: Dict[str, Any] = field(default_factory=dict)
    ai_reasoning: str = ""
    
    # Время
    created_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None  # Сигнал истекает
    
    # Флаги
    is_urgent: bool = False
    is_executed: bool = False
    
    def to_dict(self) -> Dict:
        direction_val = self.direction.value if hasattr(self.direction, 'value') else str(self.direction)
        strength_val = self.strength.value if hasattr(self.strength, 'value') else str(self.strength)
        return {
            "id": self.id,
            "symbol": self.symbol,
            "direction": direction_val,
            "score": self.score,
            "confidence": self.confidence,
            "strength": strength_val,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "risk_percent": self.risk_percent,
            "risk_reward_ratio": self.risk_reward_ratio,
            "trading_mode": self.trading_mode.value,
            "trigger_type": self.trigger_type.value,
            "modules_data": self.modules_data,
            "ai_reasoning": self.ai_reasoning,
            "created_at": self.created_at.isoformat(),
            "is_urgent": self.is_urgent,
            "is_executed": self.is_executed
        }


@dataclass
class Position:
    """Открытая позиция (виртуальная сделка)"""
    id: Optional[int] = None
    user_id: int = 0
    signal_id: Optional[int] = None
    
    # Основное
    symbol: str = ""
    direction: Direction = Direction.LONG
    
    # Цены
    entry_price: float = 0
    current_price: float = 0
    exit_price: Optional[float] = None
    stop_loss: float = 0
    take_profit: float = 0
    
    # Размер
    size_usd: float = 100          # Размер позиции в USD
    leverage: float = 1            # Плечо (1 = без плеча)
    
    # PnL
    pnl: float = 0                 # Прибыль/убыток в USD
    pnl_percent: float = 0         # Прибыль/убыток в %
    
    # Статус
    status: PositionStatus = PositionStatus.OPEN
    
    # Причины
    entry_reason: str = ""
    exit_reason: str = ""
    
    # Данные модулей на момент входа
    entry_modules_snapshot: Dict[str, Any] = field(default_factory=dict)
    
    # Время
    opened_at: datetime = field(default_factory=datetime.utcnow)
    closed_at: Optional[datetime] = None
    
    # Метаданные
    trading_mode: TradingMode = TradingMode.SWING
    
    def calculate_pnl(self, current_price: float) -> None:
        """Рассчитать текущий PnL"""
        self.current_price = current_price
        
        if self.direction == Direction.LONG:
            self.pnl_percent = ((current_price - self.entry_price) / self.entry_price) * 100
        else:  # SHORT
            self.pnl_percent = ((self.entry_price - current_price) / self.entry_price) * 100
        
        self.pnl = self.size_usd * (self.pnl_percent / 100) * self.leverage
    
    def check_stop_loss(self, current_price: float) -> bool:
        """Проверить достижение Stop Loss"""
        if self.direction == Direction.LONG:
            return current_price <= self.stop_loss
        else:  # SHORT
            return current_price >= self.stop_loss
    
    def check_take_profit(self, current_price: float) -> bool:
        """Проверить достижение Take Profit"""
        if self.direction == Direction.LONG:
            return current_price >= self.take_profit
        else:  # SHORT
            return current_price <= self.take_profit
    
    def to_dict(self) -> Dict:
        direction_val = self.direction.value if hasattr(self.direction, 'value') else str(self.direction)
        return {
            "id": self.id,
            "user_id": self.user_id,
            "signal_id": self.signal_id,
            "symbol": self.symbol,
            "direction": direction_val,
            "entry_price": self.entry_price,
            "current_price": self.current_price,
            "exit_price": self.exit_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "size_usd": self.size_usd,
            "leverage": self.leverage,
            "pnl": round(self.pnl, 2),
            "pnl_percent": round(self.pnl_percent, 2),
            "status": self.status.value,
            "entry_reason": self.entry_reason,
            "exit_reason": self.exit_reason,
            "opened_at": self.opened_at.isoformat(),
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "trading_mode": self.trading_mode.value
        }


@dataclass
class Trade:
    """Закрытая сделка (для истории и статистики)"""
    id: Optional[int] = None
    user_id: int = 0
    position_id: int = 0
    
    symbol: str = ""
    direction: Direction = Direction.LONG
    
    entry_price: float = 0
    exit_price: float = 0
    stop_loss: float = 0
    take_profit: float = 0
    
    size_usd: float = 0
    leverage: float = 1
    
    pnl: float = 0
    pnl_percent: float = 0
    
    is_winner: bool = False
    exit_type: PositionStatus = PositionStatus.CLOSED
    
    entry_reason: str = ""
    exit_reason: str = ""
    
    modules_snapshot: Dict[str, Any] = field(default_factory=dict)
    
    # Какие модули были правы
    technical_correct: Optional[bool] = None
    market_data_correct: Optional[bool] = None
    news_correct: Optional[bool] = None
    sentiment_correct: Optional[bool] = None
    whale_correct: Optional[bool] = None
    
    opened_at: datetime = field(default_factory=datetime.utcnow)
    closed_at: datetime = field(default_factory=datetime.utcnow)
    duration_minutes: int = 0
    
    trading_mode: TradingMode = TradingMode.SWING


@dataclass
class TradingStats:
    """Статистика торговли"""
    user_id: int = 0
    period: str = "all"  # day / week / month / 3month / all
    
    # Основные метрики
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    
    win_rate: float = 0
    
    total_pnl: float = 0
    total_pnl_percent: float = 0
    
    # Средние значения
    avg_win: float = 0
    avg_loss: float = 0
    avg_win_percent: float = 0
    avg_loss_percent: float = 0
    
    # Risk/Reward
    profit_factor: float = 0      # gross_profit / gross_loss
    risk_reward_achieved: float = 0
    
    # Лучшие/худшие
    best_trade_pnl: float = 0
    worst_trade_pnl: float = 0
    best_trade_symbol: str = ""
    worst_trade_symbol: str = ""
    
    # Серии
    current_streak: int = 0       # Текущая серия (+ победы, - поражения)
    max_win_streak: int = 0
    max_loss_streak: int = 0
    
    # По монетам
    stats_by_symbol: Dict[str, Dict] = field(default_factory=dict)
    
    # По модулям (точность каждого)
    module_accuracy: Dict[str, float] = field(default_factory=dict)
    
    # Время
    avg_trade_duration_minutes: float = 0
    
    def to_dict(self) -> Dict:
        return {
            "period": self.period,
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "win_rate": round(self.win_rate, 1),
            "total_pnl": round(self.total_pnl, 2),
            "total_pnl_percent": round(self.total_pnl_percent, 2),
            "avg_win": round(self.avg_win, 2),
            "avg_loss": round(self.avg_loss, 2),
            "profit_factor": round(self.profit_factor, 2),
            "best_trade": {"pnl": self.best_trade_pnl, "symbol": self.best_trade_symbol},
            "worst_trade": {"pnl": self.worst_trade_pnl, "symbol": self.worst_trade_symbol},
            "current_streak": self.current_streak,
            "max_win_streak": self.max_win_streak,
            "max_loss_streak": self.max_loss_streak,
            "stats_by_symbol": self.stats_by_symbol,
            "module_accuracy": self.module_accuracy
        }
