"""
Activity API - Получение логов активности бота
"""

from fastapi import APIRouter, Depends
from typing import Optional

from app.api.auth import get_current_user

router = APIRouter(prefix="/api/activity", tags=["activity"])


@router.get("/logs")
async def get_activity_logs(
    limit: int = 20,
    user = Depends(get_current_user)
):
    """Получить последние логи активности"""
    from app.services.activity_logger import activity_logger
    
    return {
        "logs": activity_logger.get_recent_logs(limit),
        "current_status": activity_logger.get_current_status()
    }


@router.get("/status")
async def get_current_status(user = Depends(get_current_user)):
    """Текущий статус бота"""
    from app.services.activity_logger import activity_logger
    
    return activity_logger.get_current_status()
