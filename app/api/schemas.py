"""
Pydantic схемы для API
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


# ==================== USER ====================

class UserProfile(BaseModel):
    """Профиль пользователя"""
    telegram_id: int
    username: Optional[str]
    first_name: str
    last_name: Optional[str]
    is_premium: bool = False
    premium_until: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True


class UserSettings(BaseModel):
    """Настройки пользователя"""
    trading_mode: str = "SWING"
    symbols: List[str] = ["BTC", "ETH", "SOL"]
    is_active: bool = False
    max_positions: int = 5
    risk_per_trade: float = 2.0
    daily_loss_limit: float = 5.0
    notifications_enabled: bool = True


class UserSettingsUpdate(BaseModel):
    """Обновление настроек"""
    trading_mode: Optional[str] = None
    symbols: Optional[List[str]] = None
    is_active: Optional[bool] = None
    max_positions: Optional[int] = None
    risk_per_trade: Optional[float] = None
    notifications_enabled: Optional[bool] = None


# ==================== SIGNALS ====================

class SignalResponse(BaseModel):
    """Торговый сигнал"""
    id: int
    symbol: str
    direction: str  # LONG / SHORT
    score: float
    confidence: float
    strength: Optional[str] = "MODERATE"  # STRONG / MODERATE / WEAK
    entry_price: float
    stop_loss: Optional[float] = 0
    take_profit: Optional[float] = 0
    risk_reward_ratio: Optional[float] = 1.5
    trading_mode: str = "SWING"
    trigger_type: str = "SCHEDULED"
    ai_reasoning: Optional[str] = ""
    is_urgent: bool = False
    created_at: datetime
    
    class Config:
        from_attributes = True


class SignalListResponse(BaseModel):
    """Список сигналов"""
    signals: List[SignalResponse]
    total: int


# ==================== POSITIONS ====================

class PositionResponse(BaseModel):
    """Позиция"""
    id: int
    symbol: str
    direction: str
    entry_price: float
    current_price: Optional[float] = 0
    exit_price: Optional[float] = None
    stop_loss: float
    take_profit: float
    size_usd: float = 100
    pnl: float = 0
    pnl_percent: float = 0
    status: str = "OPEN"  # OPEN / CLOSED / STOPPED / TAKE_PROFIT
    entry_reason: Optional[str] = ""
    exit_reason: Optional[str] = None
    trading_mode: str = "SWING"
    opened_at: datetime
    closed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class PositionListResponse(BaseModel):
    """Список позиций"""
    positions: List[PositionResponse]
    total: int
    total_pnl: float


class ClosePositionRequest(BaseModel):
    """Запрос на закрытие позиции"""
    reason: str = "Manual close"


# ==================== STATISTICS ====================

class DailyStatsResponse(BaseModel):
    """Дневная статистика"""
    date: str
    total_trades: int
    winning: int
    losing: int
    total_pnl: float
    win_rate: float
    trades: List[Dict[str, Any]]


class TradingStatsResponse(BaseModel):
    """Полная статистика"""
    period: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    total_pnl: float
    total_pnl_percent: float
    avg_win: float
    avg_loss: float
    profit_factor: float
    best_trade: Dict[str, Any]
    worst_trade: Dict[str, Any]
    current_streak: int
    max_win_streak: int
    max_loss_streak: int
    stats_by_symbol: Dict[str, Dict[str, Any]]
    module_accuracy: Dict[str, float]


class ChartDataPoint(BaseModel):
    """Точка данных для графика"""
    date: str
    trades: int
    wins: int
    daily_pnl: float
    cumulative_pnl: float
    win_rate: float


class ChartDataResponse(BaseModel):
    """Данные для графика"""
    data: List[ChartDataPoint]


# ==================== ANALYSIS ====================

class AnalyzeRequest(BaseModel):
    """Запрос на анализ"""
    symbol: str = Field(..., min_length=2, max_length=10)


class ModuleAnalysis(BaseModel):
    """Результат модуля"""
    signal_type: str
    confidence: float
    reason: str
    data: Dict[str, Any]


class AnalysisResponse(BaseModel):
    """Результат анализа"""
    symbol: str
    score: float
    recommendation: str
    confidence: float
    risk_level: str
    bullish_count: int
    bearish_count: int
    neutral_count: int
    modules: Dict[str, ModuleAnalysis]
    ai_summary: Optional[str]
    timestamp: datetime


# ==================== TRADING ENGINE ====================

class EngineStatusResponse(BaseModel):
    """Статус Trading Engine"""
    is_running: bool
    trading_mode: str
    symbols: List[str]
    open_positions: int
    today_trades: int
    today_pnl: float
    today_win_rate: float


class StartEngineRequest(BaseModel):
    """Запрос на запуск Engine"""
    trading_mode: str = "SWING"
    symbols: List[str] = ["BTC", "ETH", "SOL"]


# ==================== WEBSOCKET ====================

class WSMessage(BaseModel):
    """WebSocket сообщение"""
    type: str  # signal / position_update / position_closed / price_update
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)
