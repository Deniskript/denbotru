"""
Trading Control API - ОБНОВЛЁННЫЙ
API для управления режимами торговли из WebApp
"""

from fastapi import APIRouter, Depends
import logging

from app.api.auth import get_current_user
from app.trading.notifier import get_notifier, NotifierConfig

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/trading", tags=["trading-control"])


async def get_user_settings_safe(user_id: int) -> dict:
    """Безопасное получение настроек"""
    try:
        from app.core.database import get_user_settings
        return await get_user_settings(user_id)
    except Exception:
        return {
            "notification_min_confidence": 0.6,
            "notification_min_score": 50,
            "symbols": ["BTC", "ETH", "SOL"]
        }


@router.post("/start-signals")
async def start_signals_mode(user = Depends(get_current_user)):
    """
    Запустить режим сигналов
    
    Это запустит:
    1. Стартовое сообщение в Telegram
    2. Промежуточные статусы при изменениях
    3. Финальные сигналы когда консенсус достигнут
    """
    try:
        # user - это TelegramUser объект, не словарь
        user_id = user.id
        
        notifier = get_notifier()
        if not notifier:
            return {"success": False, "error": "Notifier not initialized"}
        
        settings = await get_user_settings_safe(user_id)
        
        config = NotifierConfig(
            signals_enabled=True,
            min_confidence=settings.get("notification_min_confidence", 0.6),
            min_score=settings.get("notification_min_score", 50),
            symbols=settings.get("symbols", ["BTC", "ETH", "SOL"]),
            ai_reasoning=True,
            show_intermediate_status=True  # Промежуточные статусы
        )
        
        await notifier.start_signals_mode(user_id, config)
        
        return {
            "success": True,
            "message": "Signals mode started - check Telegram for messages",
            "config": {
                "symbols": config.symbols,
                "min_confidence": config.min_confidence,
                "min_score": config.min_score,
                "intermediate_status": config.show_intermediate_status
            }
        }
        
    except Exception as e:
        logger.error(f"Start signals error: {e}")
        return {"success": False, "error": str(e)}


@router.post("/stop-signals")
async def stop_signals_mode(user = Depends(get_current_user)):
    """Остановить режим сигналов"""
    try:
        user_id = user.id
        
        notifier = get_notifier()
        if notifier:
            await notifier.stop_all_modes(user_id)
        
        return {"success": True, "message": "Signals mode stopped"}
        
    except Exception as e:
        logger.error(f"Stop signals error: {e}")
        return {"success": False, "error": str(e)}


@router.post("/start-auto")
async def start_auto_mode(user = Depends(get_current_user)):
    """
    Запустить авто-режим
    
    Это запустит:
    1. Стартовое сообщение в Telegram
    2. Промежуточные статусы
    3. Уведомления об открытии/закрытии позиций
    """
    try:
        user_id = user.id
        
        notifier = get_notifier()
        if not notifier:
            return {"success": False, "error": "Notifier not initialized"}
        
        settings = await get_user_settings_safe(user_id)
        
        config = NotifierConfig(
            auto_trading_enabled=True,
            min_confidence=settings.get("notification_min_confidence", 0.6),
            min_score=settings.get("notification_min_score", 50),
            symbols=settings.get("symbols", ["BTC", "ETH", "SOL"]),
            ai_reasoning=True,
            show_intermediate_status=True
        )
        
        await notifier.start_auto_mode(user_id, config)
        
        return {
            "success": True,
            "message": "Auto mode started - check Telegram for messages",
            "config": {
                "symbols": config.symbols,
                "min_confidence": config.min_confidence
            }
        }
        
    except Exception as e:
        logger.error(f"Start auto error: {e}")
        return {"success": False, "error": str(e)}


@router.post("/stop-auto")
async def stop_auto_mode(user = Depends(get_current_user)):
    """Остановить авто-режим"""
    try:
        user_id = user.id
        
        notifier = get_notifier()
        if notifier:
            await notifier.stop_all_modes(user_id)
        
        return {"success": True, "message": "Auto mode stopped"}
        
    except Exception as e:
        logger.error(f"Stop auto error: {e}")
        return {"success": False, "error": str(e)}


@router.get("/mode-status")
async def get_mode_status(user = Depends(get_current_user)):
    """Получить статус режимов"""
    try:
        user_id = user.id
        
        notifier = get_notifier()
        if not notifier:
            return {
                "success": True,
                "data": {
                    "signals_enabled": False,
                    "auto_enabled": False,
                    "tracking_active": False,
                    "notifier_active": False
                }
            }
        
        config = notifier.get_user_config(user_id)
        active_counts = notifier.get_active_users_count()
        
        # Проверяем статус трекера
        from app.trading.status_tracker import get_status_tracker
        tracker = get_status_tracker()
        tracking_active = tracker.is_tracking(user_id) if tracker else False
        
        return {
            "success": True,
            "data": {
                "signals_enabled": config.signals_enabled,
                "auto_enabled": config.auto_trading_enabled,
                "tracking_active": tracking_active,
                "symbols": config.symbols,
                "min_confidence": config.min_confidence,
                "intermediate_status": config.show_intermediate_status,
                "notifier_active": True,
                "active_users": active_counts
            }
        }
        
    except Exception as e:
        logger.error(f"Mode status error: {e}")
        return {"success": False, "error": str(e)}
