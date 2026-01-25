"""
Position Manager - Управление позициями
"""
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
import json

from app.core.database import db
from .models import (
    Position, Trade, TradeSignal, Direction,
    PositionStatus, TradingMode
)
from .risk_manager import RiskManager

logger = logging.getLogger(__name__)


class PositionManager:
    """Менеджер позиций (виртуальная торговля)"""
    
    def __init__(self, user_id: int, data_provider):
        self.user_id = user_id
        self.provider = data_provider
        self.risk_manager = RiskManager(user_id)
    
    async def open_position(self, signal: TradeSignal) -> Optional[Position]:
        """Открыть новую позицию на основе сигнала"""
        
        # Получаем открытые позиции
        open_positions = await self.get_open_positions()
        
        # Проверяем через risk manager
        can_open, reason = await self.risk_manager.can_open_position(signal, open_positions)
        
        if not can_open:
            logger.warning(f"Cannot open position for {signal.symbol}: {reason}")
            return None
        
        # Рассчитываем размер позиции
        size = self.risk_manager.calculate_position_size(signal, open_positions)
        size = self.risk_manager.adjust_for_volatility(size, signal)
        
        # Получаем актуальную цену
        ticker = await self.provider.get_ticker(signal.symbol)
        entry_price = ticker.get("price", signal.entry_price)
        
        if entry_price == 0:
            entry_price = signal.entry_price
        
        # Рассчитываем SL/TP
        stop_loss = self.risk_manager.calculate_stop_loss(signal, entry_price)
        take_profit = self.risk_manager.calculate_take_profit(signal, entry_price, stop_loss)
        
        # Создаём позицию
        position = Position(
            user_id=self.user_id,
            signal_id=signal.id,
            symbol=signal.symbol,
            direction=signal.direction,
            entry_price=entry_price,
            current_price=entry_price,
            stop_loss=round(stop_loss, 2),
            take_profit=round(take_profit, 2),
            size_usd=size,
            status=PositionStatus.OPEN,
            entry_reason=getattr(signal, 'ai_reasoning', getattr(signal, 'reasoning', '')),
            entry_modules_snapshot=signal.modules_data,
            trading_mode=signal.trading_mode
        )
        
        # Сохраняем в БД
        try:
            # signal.id может быть строкой (BTC_123456) или int
            signal_id = signal.id
            if isinstance(signal_id, str):
                signal_id = None  # Не сохраняем строковый ID
            
            position_id = await db.fetchval("""
                INSERT INTO positions (
                    user_id, signal_id, symbol, direction,
                    entry_price, current_price, stop_loss, take_profit,
                    size_usd, status, entry_reason, entry_modules_snapshot,
                    trading_mode, opened_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12::jsonb, $13, $14)
                RETURNING id
            """,
                self.user_id, 
                signal_id, 
                signal.symbol, 
                signal.direction.value if hasattr(signal.direction, 'value') else str(signal.direction),
                entry_price, 
                entry_price, 
                position.stop_loss, 
                position.take_profit,
                size, 
                PositionStatus.OPEN.value, 
                getattr(signal, 'ai_reasoning', getattr(signal, 'reasoning', '')),
                json.dumps(signal.modules_data) if signal.modules_data else '{}',
                signal.trading_mode.value if hasattr(signal.trading_mode, 'value') else str(signal.trading_mode), 
                datetime.utcnow()
            )
            
            position.id = position_id
            direction_str = signal.direction.value if hasattr(signal.direction, 'value') else str(signal.direction)
            logger.info(f"✅ Position opened: {signal.symbol} {direction_str} @ {entry_price}")
            
            return position
            
        except Exception as e:
            logger.error(f"Error saving position: {e}")
            return None
    
    async def close_position(
        self,
        position: Position,
        exit_price: float,
        exit_reason: str,
        status: PositionStatus = PositionStatus.CLOSED
    ) -> Optional[Trade]:
        """Закрыть позицию"""
        
        # Рассчитываем PnL
        position.calculate_pnl(exit_price)
        position.exit_price = exit_price
        position.exit_reason = exit_reason
        position.status = status
        position.closed_at = datetime.utcnow()
        
        try:
            # Обновляем позицию в БД
            await db.execute("""
                UPDATE positions SET
                    exit_price = $1,
                    pnl = $2,
                    pnl_percent = $3,
                    status = $4,
                    exit_reason = $5,
                    closed_at = $6
                WHERE id = $7
            """,
                exit_price, 
                position.pnl, 
                position.pnl_percent,
                status.value, 
                exit_reason, 
                position.closed_at, 
                position.id
            )
            
            # Создаём запись Trade для истории
            trade = await self._create_trade_record(position)
            
            logger.info(f"✅ Position closed: {position.symbol} PnL: ${position.pnl:.2f} ({position.pnl_percent:+.2f}%)")
            
            return trade
            
        except Exception as e:
            logger.error(f"Error closing position: {e}")
            return None
    
    async def update_positions(self) -> List[Dict[str, Any]]:
        """
        Обновить все открытые позиции (проверка SL/TP)
        Вызывается периодически
        
        Returns:
            Список событий (закрытые позиции)
        """
        events = []
        open_positions = await self.get_open_positions()
        
        for position in open_positions:
            try:
                # Получаем текущую цену
                ticker = await self.provider.get_ticker(position.symbol)
                current_price = ticker.get("price", 0)
                
                if current_price == 0:
                    continue
                
                # Обновляем PnL
                position.calculate_pnl(current_price)
                
                # Проверяем Stop Loss
                if position.check_stop_loss(current_price):
                    trade = await self.close_position(
                        position,
                        current_price,
                        f"Stop Loss triggered at ${current_price:.2f}",
                        PositionStatus.STOPPED
                    )
                    
                    events.append({
                        "type": "STOP_LOSS",
                        "position": position,
                        "trade": trade,
                        "message": f"🔴 STOP LOSS: {position.symbol} закрыт с убытком ${position.pnl:.2f} ({position.pnl_percent:.2f}%)"
                    })
                    continue
                
                # Проверяем Take Profit
                if position.check_take_profit(current_price):
                    trade = await self.close_position(
                        position,
                        current_price,
                        f"Take Profit reached at ${current_price:.2f}",
                        PositionStatus.TAKE_PROFIT
                    )
                    
                    events.append({
                        "type": "TAKE_PROFIT",
                        "position": position,
                        "trade": trade,
                        "message": f"🟢 TAKE PROFIT: {position.symbol} закрыт с прибылью +${position.pnl:.2f} ({position.pnl_percent:.2f}%)"
                    })
                    continue
                
                # Обновляем текущую цену в БД
                await db.execute("""
                    UPDATE positions SET 
                        current_price = $1, 
                        pnl = $2, 
                        pnl_percent = $3
                    WHERE id = $4
                """, current_price, position.pnl, position.pnl_percent, position.id)
                
            except Exception as e:
                logger.error(f"Error updating position {position.id}: {e}")
        
        return events
    
    async def get_open_positions(self) -> List[Position]:
        """Получить все открытые позиции пользователя"""
        try:
            rows = await db.fetch("""
                SELECT * FROM positions
                WHERE user_id = $1 AND status = 'OPEN'
                ORDER BY opened_at DESC
            """, self.user_id)
            
            positions = []
            for row in rows:
                pos = Position(
                    id=row["id"],
                    user_id=row["user_id"],
                    signal_id=row.get("signal_id"),
                    symbol=row["symbol"],
                    direction=Direction(row["direction"]),
                    entry_price=float(row["entry_price"]),
                    current_price=float(row.get("current_price", row["entry_price"])),
                    stop_loss=float(row["stop_loss"]),
                    take_profit=float(row["take_profit"]),
                    size_usd=float(row["size_usd"]),
                    pnl=float(row.get("pnl", 0)),
                    pnl_percent=float(row.get("pnl_percent", 0)),
                    status=PositionStatus(row["status"]),
                    entry_reason=row.get("entry_reason", ""),
                    opened_at=row["opened_at"],
                    trading_mode=TradingMode(row.get("trading_mode", "SWING"))
                )
                positions.append(pos)
            
            return positions
            
        except Exception as e:
            logger.error(f"Error getting open positions: {e}")
            return []
    
    async def get_all_positions(self, limit: int = 50) -> List[Position]:
        """Получить все позиции пользователя (включая закрытые)"""
        try:
            rows = await db.fetch("""
                SELECT * FROM positions
                WHERE user_id = $1
                ORDER BY opened_at DESC
                LIMIT $2
            """, self.user_id, limit)
            
            positions = []
            for row in rows:
                pos = Position(
                    id=row["id"],
                    user_id=row["user_id"],
                    signal_id=row.get("signal_id"),
                    symbol=row["symbol"],
                    direction=Direction(row["direction"]),
                    entry_price=float(row["entry_price"]),
                    current_price=float(row.get("current_price", row["entry_price"])),
                    exit_price=float(row["exit_price"]) if row.get("exit_price") else None,
                    stop_loss=float(row["stop_loss"]),
                    take_profit=float(row["take_profit"]),
                    size_usd=float(row["size_usd"]),
                    pnl=float(row.get("pnl", 0)),
                    pnl_percent=float(row.get("pnl_percent", 0)),
                    status=PositionStatus(row["status"]),
                    entry_reason=row.get("entry_reason", ""),
                    exit_reason=row.get("exit_reason", ""),
                    opened_at=row["opened_at"],
                    closed_at=row.get("closed_at"),
                    trading_mode=TradingMode(row.get("trading_mode", "SWING"))
                )
                positions.append(pos)
            
            return positions
            
        except Exception as e:
            logger.error(f"Error getting all positions: {e}")
            return []
    
    async def get_position_by_id(self, position_id: int) -> Optional[Position]:
        """Получить позицию по ID"""
        try:
            row = await db.fetchrow("""
                SELECT * FROM positions WHERE id = $1 AND user_id = $2
            """, position_id, self.user_id)
            
            if not row:
                return None
            
            return Position(
                id=row["id"],
                user_id=row["user_id"],
                signal_id=row.get("signal_id"),
                symbol=row["symbol"],
                direction=Direction(row["direction"]),
                entry_price=float(row["entry_price"]),
                current_price=float(row.get("current_price", row["entry_price"])),
                exit_price=float(row["exit_price"]) if row.get("exit_price") else None,
                stop_loss=float(row["stop_loss"]),
                take_profit=float(row["take_profit"]),
                size_usd=float(row["size_usd"]),
                pnl=float(row.get("pnl", 0)),
                pnl_percent=float(row.get("pnl_percent", 0)),
                status=PositionStatus(row["status"]),
                entry_reason=row.get("entry_reason", ""),
                exit_reason=row.get("exit_reason", ""),
                opened_at=row["opened_at"],
                closed_at=row.get("closed_at")
            )
            
        except Exception as e:
            logger.error(f"Error getting position: {e}")
            return None
    
    async def manual_close_position(
        self, 
        position_id: int, 
        reason: str = "Manual close"
    ) -> Optional[Trade]:
        """Закрыть позицию вручную"""
        position = await self.get_position_by_id(position_id)
        
        if not position:
            logger.warning(f"Position {position_id} not found")
            return None
        
        if position.status != PositionStatus.OPEN:
            logger.warning(f"Position {position_id} is not open")
            return None
        
        # Получаем текущую цену
        ticker = await self.provider.get_ticker(position.symbol)
        current_price = ticker.get("price", position.current_price)
        
        return await self.close_position(
            position,
            current_price,
            reason,
            PositionStatus.CLOSED
        )
    
    async def update_stop_loss(
        self, 
        position_id: int, 
        new_stop_loss: float
    ) -> bool:
        """Обновить Stop Loss позиции (trailing stop)"""
        try:
            position = await self.get_position_by_id(position_id)
            
            if not position or position.status != PositionStatus.OPEN:
                return False
            
            # Проверяем что новый SL лучше текущего
            if position.direction == Direction.LONG:
                if new_stop_loss <= position.stop_loss:
                    return False  # Нельзя ухудшать SL
            else:
                if new_stop_loss >= position.stop_loss:
                    return False
            
            await db.execute("""
                UPDATE positions SET stop_loss = $1 WHERE id = $2
            """, new_stop_loss, position_id)
            
            logger.info(f"Stop Loss updated for position {position_id}: {new_stop_loss}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating stop loss: {e}")
            return False
    
    async def _create_trade_record(self, position: Position) -> Optional[Trade]:
        """Создать запись о сделке для истории"""
        try:
            # Рассчитываем длительность
            duration_minutes = 0
            if position.closed_at and position.opened_at:
                duration_minutes = int((position.closed_at - position.opened_at).total_seconds() / 60)
            
            trade = Trade(
                user_id=position.user_id,
                position_id=position.id,
                symbol=position.symbol,
                direction=position.direction,
                entry_price=position.entry_price,
                exit_price=position.exit_price or position.current_price,
                stop_loss=position.stop_loss,
                take_profit=position.take_profit,
                size_usd=position.size_usd,
                pnl=position.pnl,
                pnl_percent=position.pnl_percent,
                is_winner=position.pnl > 0,
                exit_type=position.status,
                entry_reason=position.entry_reason,
                exit_reason=position.exit_reason,
                modules_snapshot=position.entry_modules_snapshot,
                opened_at=position.opened_at,
                closed_at=position.closed_at or datetime.utcnow(),
                duration_minutes=duration_minutes,
                trading_mode=position.trading_mode
            )
            
            # Сохраняем в БД
            trade_id = await db.fetchval("""
                INSERT INTO trades (
                    user_id, position_id, symbol, direction,
                    entry_price, exit_price, stop_loss, take_profit,
                    size_usd, pnl, pnl_percent, is_winner,
                    exit_type, entry_reason, exit_reason,
                    modules_snapshot, opened_at, closed_at, duration_minutes,
                    trading_mode
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16::jsonb, $17, $18, $19, $20)
                RETURNING id
            """,
                trade.user_id, trade.position_id, trade.symbol, trade.direction.value,
                trade.entry_price, trade.exit_price, trade.stop_loss, trade.take_profit,
                trade.size_usd, trade.pnl, trade.pnl_percent, trade.is_winner,
                trade.exit_type.value, trade.entry_reason, trade.exit_reason,
                json.dumps(trade.modules_snapshot) if trade.modules_snapshot else '{}',
                trade.opened_at, trade.closed_at, trade.duration_minutes,
                trade.trading_mode.value
            )
            
            trade.id = trade_id
            return trade
            
        except Exception as e:
            logger.error(f"Error creating trade record: {e}")
            return None
