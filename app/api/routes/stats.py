"""
API роуты для статистики
"""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException

from app.api.auth import get_current_user, TelegramUser, get_user_id_from_telegram_id
from app.api.schemas import (
    TradingStatsResponse, DailyStatsResponse, ChartDataResponse
)
from app.trading import StatisticsTracker

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/stats", tags=["Statistics"])


@router.get("", response_model=TradingStatsResponse)
async def get_stats(
    period: str = Query("all", description="Period: day/week/month/3month/all"),
    user: TelegramUser = Depends(get_current_user)
):
    """Получить статистику торговли"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            # Возвращаем пустую статистику
            return TradingStatsResponse(
                period=period,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                win_rate=0,
                total_pnl=0,
                total_pnl_percent=0,
                avg_win=0,
                avg_loss=0,
                profit_factor=0,
                best_trade={"pnl": 0, "symbol": ""},
                worst_trade={"pnl": 0, "symbol": ""},
                current_streak=0,
                max_win_streak=0,
                max_loss_streak=0,
                stats_by_symbol={},
                module_accuracy={}
            )
        
        tracker = StatisticsTracker(user_id)
        stats = await tracker.get_stats(period)
        
        return TradingStatsResponse(
            period=stats.period,
            total_trades=stats.total_trades,
            winning_trades=stats.winning_trades,
            losing_trades=stats.losing_trades,
            win_rate=round(stats.win_rate, 1),
            total_pnl=round(stats.total_pnl, 2),
            total_pnl_percent=round(stats.total_pnl_percent, 2),
            avg_win=round(stats.avg_win, 2),
            avg_loss=round(stats.avg_loss, 2),
            profit_factor=round(stats.profit_factor, 2),
            best_trade={"pnl": stats.best_trade_pnl, "symbol": stats.best_trade_symbol},
            worst_trade={"pnl": stats.worst_trade_pnl, "symbol": stats.worst_trade_symbol},
            current_streak=stats.current_streak,
            max_win_streak=stats.max_win_streak,
            max_loss_streak=stats.max_loss_streak,
            stats_by_symbol=stats.stats_by_symbol,
            module_accuracy=stats.module_accuracy
        )
        
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/daily", response_model=DailyStatsResponse)
async def get_daily_stats(
    date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format"),
    user: TelegramUser = Depends(get_current_user)
):
    """Получить статистику за день"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            from datetime import date as date_module
            return DailyStatsResponse(
                date=date or date_module.today().isoformat(),
                total_trades=0,
                winning=0,
                losing=0,
                total_pnl=0,
                win_rate=0,
                trades=[]
            )
        
        tracker = StatisticsTracker(user_id)
        
        if date:
            from datetime import datetime
            target_date = datetime.strptime(date, "%Y-%m-%d").date()
        else:
            target_date = None
        
        summary = await tracker.get_daily_summary(target_date)
        
        return DailyStatsResponse(**summary)
        
    except Exception as e:
        logger.error(f"Error getting daily stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/chart", response_model=ChartDataResponse)
async def get_chart_data(
    days: int = Query(30, ge=7, le=365, description="Number of days"),
    user: TelegramUser = Depends(get_current_user)
):
    """Получить данные для графика производительности"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            return ChartDataResponse(data=[])
        
        tracker = StatisticsTracker(user_id)
        data = await tracker.get_performance_chart_data(days)
        
        return ChartDataResponse(data=data)
        
    except Exception as e:
        logger.error(f"Error getting chart data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/by-symbol")
async def get_stats_by_symbol(
    user: TelegramUser = Depends(get_current_user)
):
    """Получить статистику по каждой монете"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            return {}
        
        tracker = StatisticsTracker(user_id)
        return await tracker.get_symbol_performance()
        
    except Exception as e:
        logger.error(f"Error getting symbol stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/modules")
async def get_module_accuracy(
    user: TelegramUser = Depends(get_current_user)
):
    """Получить точность каждого модуля"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            return {
                "technical": 0,
                "market_data": 0,
                "news": 0,
                "sentiment": 0,
                "whale": 0
            }
        
        tracker = StatisticsTracker(user_id)
        stats = await tracker.get_stats("all")
        
        return stats.module_accuracy
        
    except Exception as e:
        logger.error(f"Error getting module accuracy: {e}")
        raise HTTPException(status_code=500, detail=str(e))
