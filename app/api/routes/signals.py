"""
API роуты для сигналов
"""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException

from app.core.database import db
from app.api.auth import get_current_user, TelegramUser, get_user_id_from_telegram_id
from app.api.schemas import SignalResponse, SignalListResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/signals", tags=["Signals"])


@router.get("", response_model=SignalListResponse)
async def get_signals(
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    direction: Optional[str] = Query(None, description="Filter by direction (LONG/SHORT)"),
    urgent_only: bool = Query(False, description="Only urgent signals"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: TelegramUser = Depends(get_current_user)
):
    """Получить список сигналов"""
    try:
        # Базовый запрос
        query = """
            SELECT * FROM trade_signals
            WHERE 1=1
        """
        params = []
        param_idx = 1
        
        # Фильтр по символу
        if symbol:
            query += f" AND symbol = ${param_idx}"
            params.append(symbol.upper())
            param_idx += 1
        
        # Фильтр по направлению
        if direction:
            query += f" AND direction = ${param_idx}"
            params.append(direction.upper())
            param_idx += 1
        
        # Только срочные
        if urgent_only:
            query += " AND is_urgent = TRUE"
        
        # Считаем total
        count_query = query.replace("SELECT *", "SELECT COUNT(*)")
        total = await db.fetchval(count_query, *params)
        
        # Добавляем сортировку и пагинацию
        query += f" ORDER BY created_at DESC LIMIT ${param_idx} OFFSET ${param_idx + 1}"
        params.extend([limit, offset])
        
        rows = await db.fetch(query, *params)
        
        signals = [
            SignalResponse(
                id=row["id"],
                symbol=row["symbol"],
                direction=row["direction"],
                score=row["score"],
                confidence=row["confidence"],
                strength=row.get("strength", "MODERATE"),
                entry_price=row["entry_price"],
                stop_loss=row.get("stop_loss", 0),
                take_profit=row.get("take_profit", 0),
                risk_reward_ratio=row.get("risk_reward_ratio", 1.5),
                trading_mode=row.get("trading_mode", "SWING"),
                trigger_type=row.get("trigger_type", "SCHEDULED"),
                ai_reasoning=row.get("ai_reasoning", ""),
                is_urgent=row.get("is_urgent", False),
                created_at=row["created_at"]
            )
            for row in rows
        ]
        
        return SignalListResponse(signals=signals, total=total or 0)
        
    except Exception as e:
        logger.error(f"Error getting signals: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/latest", response_model=Optional[SignalResponse])
async def get_latest_signal(
    symbol: Optional[str] = Query(None),
    user: TelegramUser = Depends(get_current_user)
):
    """Получить последний сигнал"""
    try:
        query = """
            SELECT * FROM trade_signals
            WHERE 1=1
        """
        params = []
        
        if symbol:
            query += " AND symbol = $1"
            params.append(symbol.upper())
        
        query += " ORDER BY created_at DESC LIMIT 1"
        
        row = await db.fetchrow(query, *params)
        
        if not row:
            return None
        
        return SignalResponse(
            id=row["id"],
            symbol=row["symbol"],
            direction=row["direction"],
            score=row["score"],
            confidence=row["confidence"],
            strength=row.get("strength", "MODERATE"),
            entry_price=row["entry_price"],
            stop_loss=row.get("stop_loss", 0),
            take_profit=row.get("take_profit", 0),
            risk_reward_ratio=row.get("risk_reward_ratio", 1.5),
            trading_mode=row.get("trading_mode", "SWING"),
            trigger_type=row.get("trigger_type", "SCHEDULED"),
            ai_reasoning=row.get("ai_reasoning", ""),
            is_urgent=row.get("is_urgent", False),
            created_at=row["created_at"]
        )
        
    except Exception as e:
        logger.error(f"Error getting latest signal: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{signal_id}", response_model=SignalResponse)
async def get_signal(
    signal_id: int,
    user: TelegramUser = Depends(get_current_user)
):
    """Получить сигнал по ID"""
    try:
        row = await db.fetchrow(
            "SELECT * FROM trade_signals WHERE id = $1",
            signal_id
        )
        
        if not row:
            raise HTTPException(status_code=404, detail="Signal not found")
        
        return SignalResponse(
            id=row["id"],
            symbol=row["symbol"],
            direction=row["direction"],
            score=row["score"],
            confidence=row["confidence"],
            strength=row.get("strength", "MODERATE"),
            entry_price=row["entry_price"],
            stop_loss=row.get("stop_loss", 0),
            take_profit=row.get("take_profit", 0),
            risk_reward_ratio=row.get("risk_reward_ratio", 1.5),
            trading_mode=row.get("trading_mode", "SWING"),
            trigger_type=row.get("trigger_type", "SCHEDULED"),
            ai_reasoning=row.get("ai_reasoning", ""),
            is_urgent=row.get("is_urgent", False),
            created_at=row["created_at"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting signal: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== BRAIN / FILTER STATS ====================

@router.get("/brain/filter-stats")
async def get_filter_stats(user: TelegramUser = Depends(get_current_user)):
    """Получить статистику фильтрации сигналов"""
    try:
        from app.trading.signal_generator import signal_generator
        
        stats = signal_generator.get_filter_stats()
        
        # Процент прохождения
        total = stats.get("total_analyzed", 0)
        passed = stats.get("passed", 0)
        pass_rate = (passed / total * 100) if total > 0 else 0
        
        return {
            "success": True,
            "data": {
                **stats,
                "pass_rate_percent": round(pass_rate, 1)
            }
        }
        
    except Exception as e:
        logger.error(f"Filter stats error: {e}")
        return {"success": False, "error": str(e)}


@router.get("/brain/cooldown/{symbol}")
async def get_cooldown_status(
    symbol: str,
    user: TelegramUser = Depends(get_current_user)
):
    """Получить статус cooldown для символа"""
    try:
        from app.trading.signal_generator import signal_generator
        
        status = signal_generator.get_cooldown_status(symbol.upper())
        
        return {
            "success": True,
            "data": status
        }
        
    except Exception as e:
        logger.error(f"Cooldown status error: {e}")
        return {"success": False, "error": str(e)}


@router.post("/brain/reset-stats")
async def reset_filter_stats(user: TelegramUser = Depends(get_current_user)):
    """Сбросить статистику фильтрации"""
    try:
        from app.trading.signal_generator import signal_generator
        
        signal_generator.reset_filter_stats()
        
        return {
            "success": True,
            "message": "Filter stats reset"
        }
        
    except Exception as e:
        logger.error(f"Reset stats error: {e}")
        return {"success": False, "error": str(e)}
