"""
API роуты для позиций
"""
import logging
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException

from app.core.database import db
from app.services.data_providers.bybit import BybitProvider
from app.api.auth import get_current_user, TelegramUser, get_user_id_from_telegram_id
from app.api.schemas import (
    PositionResponse, PositionListResponse, ClosePositionRequest
)
from app.trading import PositionManager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/positions", tags=["Positions"])


@router.get("", response_model=PositionListResponse)
async def get_positions(
    status: Optional[str] = Query(None, description="Filter by status (OPEN/CLOSED/STOPPED/TAKE_PROFIT)"),
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: TelegramUser = Depends(get_current_user)
):
    """Получить позиции пользователя"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            return PositionListResponse(positions=[], total=0, total_pnl=0)
        
        # Базовый запрос
        query = "SELECT * FROM positions WHERE user_id = $1"
        params = [user_id]
        param_idx = 2
        
        if status:
            query += f" AND status = ${param_idx}"
            params.append(status.upper())
            param_idx += 1
        
        if symbol:
            query += f" AND symbol = ${param_idx}"
            params.append(symbol.upper())
            param_idx += 1
        
        # Total count
        count_query = query.replace("SELECT *", "SELECT COUNT(*)")
        total = await db.fetchval(count_query, *params)
        
        # Total PnL
        pnl_query = query.replace("SELECT *", "SELECT COALESCE(SUM(pnl), 0)")
        total_pnl = await db.fetchval(pnl_query, *params)
        
        # Get rows
        query += f" ORDER BY opened_at DESC LIMIT ${param_idx} OFFSET ${param_idx + 1}"
        params.extend([limit, offset])
        
        rows = await db.fetch(query, *params)
        
        positions = [
            PositionResponse(
                id=row["id"],
                symbol=row["symbol"],
                direction=row["direction"],
                entry_price=float(row["entry_price"]),
                current_price=float(row.get("current_price", row["entry_price"])),
                exit_price=float(row["exit_price"]) if row.get("exit_price") else None,
                stop_loss=float(row["stop_loss"]),
                take_profit=float(row["take_profit"]),
                size_usd=float(row["size_usd"]),
                pnl=float(row.get("pnl", 0)),
                pnl_percent=float(row.get("pnl_percent", 0)),
                status=row["status"],
                entry_reason=row.get("entry_reason", ""),
                exit_reason=row.get("exit_reason"),
                trading_mode=row.get("trading_mode", "SWING"),
                opened_at=row["opened_at"],
                closed_at=row.get("closed_at")
            )
            for row in rows
        ]
        
        return PositionListResponse(
            positions=positions,
            total=total or 0,
            total_pnl=float(total_pnl or 0)
        )
        
    except Exception as e:
        logger.error(f"Error getting positions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/open", response_model=PositionListResponse)
async def get_open_positions(
    user: TelegramUser = Depends(get_current_user)
):
    """Получить открытые позиции с актуальными ценами"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            return PositionListResponse(positions=[], total=0, total_pnl=0)
        
        rows = await db.fetch(
            """
            SELECT * FROM positions 
            WHERE user_id = $1 AND status = 'OPEN'
            ORDER BY opened_at DESC
            """,
            user_id
        )
        
        # Обновляем текущие цены
        bybit = BybitProvider()
        positions = []
        total_pnl = 0
        
        for row in rows:
            current_price = float(row.get("current_price", row["entry_price"]))
            entry_price = float(row["entry_price"])
            
            # Пробуем получить актуальную цену
            try:
                new_price = await bybit.get_price(row["symbol"])
                if new_price:
                    current_price = new_price
            except Exception:
                pass
            
            # Пересчитываем PnL
            if row["direction"] == "LONG":
                pnl_percent = ((current_price - entry_price) / entry_price) * 100
            else:
                pnl_percent = ((entry_price - current_price) / entry_price) * 100
            
            pnl = float(row["size_usd"]) * (pnl_percent / 100)
            total_pnl += pnl
            
            positions.append(PositionResponse(
                id=row["id"],
                symbol=row["symbol"],
                direction=row["direction"],
                entry_price=entry_price,
                current_price=current_price,
                exit_price=float(row["exit_price"]) if row.get("exit_price") else None,
                stop_loss=float(row["stop_loss"]),
                take_profit=float(row["take_profit"]),
                size_usd=float(row["size_usd"]),
                pnl=pnl,
                pnl_percent=pnl_percent,
                status=row["status"],
                entry_reason=row.get("entry_reason", ""),
                exit_reason=row.get("exit_reason"),
                trading_mode=row.get("trading_mode", "SWING"),
                opened_at=row["opened_at"],
                closed_at=row.get("closed_at")
            ))
        
        await bybit.close()
        
        return PositionListResponse(
            positions=positions,
            total=len(positions),
            total_pnl=total_pnl
        )
        
    except Exception as e:
        logger.error(f"Error getting open positions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{position_id}", response_model=PositionResponse)
async def get_position(
    position_id: int,
    user: TelegramUser = Depends(get_current_user)
):
    """Получить позицию по ID"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        row = await db.fetchrow(
            "SELECT * FROM positions WHERE id = $1 AND user_id = $2",
            position_id, user_id
        )
        
        if not row:
            raise HTTPException(status_code=404, detail="Position not found")
        
        return PositionResponse(
            id=row["id"],
            symbol=row["symbol"],
            direction=row["direction"],
            entry_price=float(row["entry_price"]),
            current_price=float(row.get("current_price", row["entry_price"])),
            exit_price=float(row["exit_price"]) if row.get("exit_price") else None,
            stop_loss=float(row["stop_loss"]),
            take_profit=float(row["take_profit"]),
            size_usd=float(row["size_usd"]),
            pnl=float(row.get("pnl", 0)),
            pnl_percent=float(row.get("pnl_percent", 0)),
            status=row["status"],
            entry_reason=row.get("entry_reason", ""),
            exit_reason=row.get("exit_reason"),
            trading_mode=row.get("trading_mode", "SWING"),
            opened_at=row["opened_at"],
            closed_at=row.get("closed_at")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting position: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{position_id}/close")
async def close_position(
    position_id: int,
    request: ClosePositionRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Закрыть позицию вручную"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Создаём PositionManager
        bybit = BybitProvider()
        position_manager = PositionManager(user_id, bybit)
        
        # Закрываем позицию
        trade = await position_manager.manual_close_position(position_id, request.reason)
        
        await bybit.close()
        
        if not trade:
            raise HTTPException(status_code=400, detail="Could not close position")
        
        return {
            "success": True,
            "message": f"Position closed with PnL: ${trade.pnl:.2f}",
            "pnl": trade.pnl,
            "pnl_percent": trade.pnl_percent
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error closing position: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/close-all")
async def close_all_positions(
    user: TelegramUser = Depends(get_current_user)
):
    """Закрыть все открытые позиции"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            raise HTTPException(status_code=404, detail="User not found")
        
        bybit = BybitProvider()
        position_manager = PositionManager(user_id, bybit)
        
        positions = await position_manager.get_open_positions()
        results = []
        total_pnl = 0
        
        for pos in positions:
            trade = await position_manager.manual_close_position(pos.id, "Close all positions")
            if trade:
                results.append({
                    "symbol": trade.symbol,
                    "pnl": trade.pnl
                })
                total_pnl += trade.pnl
        
        await bybit.close()
        
        return {
            "success": True,
            "closed_count": len(results),
            "total_pnl": total_pnl,
            "positions": results
        }
        
    except Exception as e:
        logger.error(f"Error closing all positions: {e}")
        raise HTTPException(status_code=500, detail=str(e))
