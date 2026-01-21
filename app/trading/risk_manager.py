"""
Risk Manager - Управление рисками
"""
import logging
from typing import Optional, List
from datetime import datetime, date

from app.core.database import db
from .models import TradeSignal, Position, Direction, TradingMode

logger = logging.getLogger(__name__)


class RiskManager:
    """Менеджер рисков для торговли"""
    
    # Лимиты по умолчанию
    DEFAULT_LIMITS = {
        "max_open_positions": 5,           # Макс. открытых позиций
        "max_position_size_percent": 10,   # Макс. размер позиции (% от депозита)
        "daily_loss_limit_percent": 5,     # Макс. дневной убыток (%)
        "max_correlated_positions": 2,     # Макс. коррелированных позиций
        "min_risk_reward": 1.5,            # Мин. Risk:Reward
    }
    
    # Корреляции монет (упрощённо)
    CORRELATIONS = {
        "BTC": ["ETH"],
        "ETH": ["BTC", "SOL"],
        "SOL": ["ETH", "AVAX"],
        "BNB": [],
        "XRP": [],
        "ADA": ["SOL"],
        "DOGE": [],
        "MATIC": ["ETH"],
        "LINK": ["ETH"],
        "AVAX": ["SOL", "ETH"]
    }
    
    def __init__(self, user_id: int, virtual_balance: float = 10000):
        self.user_id = user_id
        self.virtual_balance = virtual_balance
        self.limits = self.DEFAULT_LIMITS.copy()
    
    async def can_open_position(
        self,
        signal: TradeSignal,
        open_positions: List[Position]
    ) -> tuple:
        """
        Проверить можно ли открыть позицию
        
        Returns:
            (можно ли открыть, причина отказа если нельзя)
        """
        
        # 1. Проверяем количество открытых позиций
        if len(open_positions) >= self.limits["max_open_positions"]:
            return False, f"Достигнут лимит открытых позиций ({self.limits['max_open_positions']})"
        
        # 2. Проверяем нет ли уже позиции по этой монете
        for pos in open_positions:
            if pos.symbol == signal.symbol:
                return False, f"Уже есть открытая позиция по {signal.symbol}"
        
        # 3. Проверяем коррелированные позиции
        correlated_count = 0
        correlated_symbols = self.CORRELATIONS.get(signal.symbol, [])
        
        for pos in open_positions:
            if pos.symbol in correlated_symbols:
                correlated_count += 1
        
        if correlated_count >= self.limits["max_correlated_positions"]:
            return False, f"Слишком много коррелированных позиций ({signal.symbol} коррелирует с открытыми)"
        
        # 4. Проверяем дневной убыток
        daily_pnl = await self._get_daily_pnl()
        daily_loss_limit = self.virtual_balance * (self.limits["daily_loss_limit_percent"] / 100)
        
        if daily_pnl <= -daily_loss_limit:
            return False, f"Достигнут дневной лимит убытков ({self.limits['daily_loss_limit_percent']}%)"
        
        # 5. Проверяем Risk:Reward
        if signal.risk_reward_ratio < self.limits["min_risk_reward"]:
            return False, f"Risk:Reward ({signal.risk_reward_ratio:.1f}) ниже минимума ({self.limits['min_risk_reward']})"
        
        return True, "OK"
    
    def calculate_position_size(
        self,
        signal: TradeSignal,
        open_positions: List[Position]
    ) -> float:
        """Рассчитать размер позиции"""
        
        # Базовый размер (% от баланса)
        base_size = self.virtual_balance * (self.limits["max_position_size_percent"] / 100)
        
        # Уменьшаем если уже есть открытые позиции
        position_count = len(open_positions)
        reduction_factor = 1 - (position_count * 0.15)  # Уменьшаем на 15% за каждую позицию
        reduction_factor = max(reduction_factor, 0.4)   # Минимум 40%
        
        # Корректируем по уверенности сигнала
        confidence_factor = 0.5 + (signal.confidence * 0.5)  # 0.5 - 1.0
        
        # Корректируем по силе сигнала
        score_factor = min(abs(signal.score) / 100, 1.0)  # 0.0 - 1.0
        
        final_size = base_size * reduction_factor * confidence_factor * score_factor
        
        # Минимальный размер $50
        return max(round(final_size, 2), 50)
    
    def calculate_stop_loss(
        self,
        signal: TradeSignal,
        entry_price: float
    ) -> float:
        """Рассчитать Stop Loss с учётом ATR (если доступен)"""
        
        # Используем SL из сигнала как базу
        base_sl = signal.stop_loss
        
        # Можно улучшить используя ATR из technical модуля
        technical_data = signal.modules_data.get("technical", {}).get("data", {})
        atr_percent = technical_data.get("atr_percent", 0)
        
        if atr_percent > 0:
            # ATR-based SL (1.5 ATR)
            atr_sl_distance = entry_price * (atr_percent * 1.5 / 100)
            
            if signal.direction == Direction.LONG:
                atr_sl = entry_price - atr_sl_distance
                # Берём более консервативный (ближе к цене)
                return max(base_sl, atr_sl)
            else:  # SHORT
                atr_sl = entry_price + atr_sl_distance
                return min(base_sl, atr_sl)
        
        return base_sl
    
    def calculate_take_profit(
        self,
        signal: TradeSignal,
        entry_price: float,
        stop_loss: float
    ) -> float:
        """Рассчитать Take Profit с учётом Risk:Reward"""
        
        risk = abs(entry_price - stop_loss)
        reward = risk * signal.risk_reward_ratio
        
        if signal.direction == Direction.LONG:
            return entry_price + reward
        else:  # SHORT
            return entry_price - reward
    
    async def _get_daily_pnl(self) -> float:
        """Получить PnL за сегодня"""
        try:
            result = await db.fetchval("""
                SELECT COALESCE(SUM(pnl), 0)
                FROM positions
                WHERE user_id = $1 
                AND DATE(closed_at) = $2
                AND status != 'OPEN'
            """, self.user_id, date.today())
            
            return float(result or 0)
            
        except Exception as e:
            logger.error(f"Error getting daily PnL: {e}")
            return 0
    
    def adjust_for_volatility(
        self,
        size: float,
        signal: TradeSignal
    ) -> float:
        """Корректировать размер позиции по волатильности"""
        
        technical_data = signal.modules_data.get("technical", {}).get("data", {})
        volatility = technical_data.get("volatility", "normal")
        
        if volatility == "very_high":
            return size * 0.5  # Уменьшаем вдвое при высокой волатильности
        elif volatility == "high":
            return size * 0.7
        elif volatility == "low":
            return size * 1.2  # Можно увеличить при низкой
        
        return size
