"""
API роуты для пользователя
"""
import logging
from fastapi import APIRouter, Depends, HTTPException

from app.core.database import db
from app.api.auth import get_current_user, TelegramUser, get_user_id_from_telegram_id
from app.api.schemas import UserProfile, UserSettings, UserSettingsUpdate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/user", tags=["User"])


@router.get("/me", response_model=UserProfile)
async def get_me(
    user: TelegramUser = Depends(get_current_user)
):
    """Получить профиль текущего пользователя"""
    try:
        row = await db.fetchrow(
            "SELECT * FROM users WHERE telegram_id = $1",
            user.id
        )
        
        if not row:
            # Создаём пользователя если нет
            await db.execute("""
                INSERT INTO users (telegram_id, username, first_name, last_name, created_at)
                VALUES ($1, $2, $3, $4, NOW())
                ON CONFLICT (telegram_id) DO NOTHING
            """, user.id, user.username, user.first_name, user.last_name)
            
            row = await db.fetchrow(
                "SELECT * FROM users WHERE telegram_id = $1",
                user.id
            )
        
        return UserProfile(
            telegram_id=row["telegram_id"],
            username=row.get("username"),
            first_name=row.get("first_name", user.first_name),
            last_name=row.get("last_name"),
            is_premium=row.get("is_premium", False),
            premium_until=row.get("premium_until"),
            created_at=row["created_at"]
        )
        
    except Exception as e:
        logger.error(f"Error getting user profile: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/settings", response_model=UserSettings)
async def get_settings(
    user: TelegramUser = Depends(get_current_user)
):
    """Получить настройки пользователя"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            return UserSettings()
        
        row = await db.fetchrow(
            "SELECT * FROM trading_settings WHERE user_id = $1",
            user_id
        )
        
        if not row:
            return UserSettings()
        
        return UserSettings(
            trading_mode=row.get("trading_mode", "SWING"),
            symbols=row.get("symbols", ["BTC", "ETH", "SOL"]),
            is_active=row.get("is_active", False),
            max_positions=row.get("max_positions", 5),
            risk_per_trade=row.get("risk_per_trade", 2.0),
            daily_loss_limit=row.get("daily_loss_limit", 5.0),
            notifications_enabled=row.get("notifications_enabled", True)
        )
        
    except Exception as e:
        logger.error(f"Error getting settings: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/settings", response_model=UserSettings)
async def update_settings(
    settings: UserSettingsUpdate,
    user: TelegramUser = Depends(get_current_user)
):
    """Обновить настройки пользователя"""
    try:
        user_id = await get_user_id_from_telegram_id(user.id)
        
        if not user_id:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Проверяем существует ли запись
        existing = await db.fetchrow(
            "SELECT * FROM trading_settings WHERE user_id = $1",
            user_id
        )
        
        if existing:
            # Обновляем только переданные поля
            update_fields = []
            params = []
            param_idx = 1
            
            if settings.trading_mode is not None:
                update_fields.append(f"trading_mode = ${param_idx}")
                params.append(settings.trading_mode)
                param_idx += 1
            
            if settings.symbols is not None:
                update_fields.append(f"symbols = ${param_idx}")
                params.append(settings.symbols)
                param_idx += 1
            
            if settings.is_active is not None:
                update_fields.append(f"is_active = ${param_idx}")
                params.append(settings.is_active)
                param_idx += 1
            
            if settings.max_positions is not None:
                update_fields.append(f"max_positions = ${param_idx}")
                params.append(settings.max_positions)
                param_idx += 1
            
            if settings.risk_per_trade is not None:
                update_fields.append(f"risk_per_trade = ${param_idx}")
                params.append(settings.risk_per_trade)
                param_idx += 1
            
            if settings.notifications_enabled is not None:
                update_fields.append(f"notifications_enabled = ${param_idx}")
                params.append(settings.notifications_enabled)
                param_idx += 1
            
            if update_fields:
                update_fields.append("updated_at = NOW()")
                params.append(user_id)
                
                query = f"""
                    UPDATE trading_settings 
                    SET {', '.join(update_fields)}
                    WHERE user_id = ${param_idx}
                """
                await db.execute(query, *params)
        else:
            # Создаём новую запись
            await db.execute("""
                INSERT INTO trading_settings (user_id, trading_mode, symbols, is_active, 
                    max_positions, risk_per_trade, notifications_enabled, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
            """,
                user_id,
                settings.trading_mode or "SWING",
                settings.symbols or ["BTC", "ETH", "SOL"],
                settings.is_active or False,
                settings.max_positions or 5,
                settings.risk_per_trade or 2.0,
                settings.notifications_enabled if settings.notifications_enabled is not None else True
            )
        
        # Возвращаем обновлённые настройки
        return await get_settings(user)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating settings: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/subscription")
async def get_subscription(
    user: TelegramUser = Depends(get_current_user)
):
    """Получить информацию о подписке"""
    try:
        row = await db.fetchrow(
            "SELECT is_premium, premium_until FROM users WHERE telegram_id = $1",
            user.id
        )
        
        if not row:
            return {
                "is_premium": False,
                "premium_until": None,
                "days_left": 0
            }
        
        is_premium = row.get("is_premium", False)
        premium_until = row.get("premium_until")
        
        days_left = 0
        if premium_until:
            from datetime import datetime
            delta = premium_until - datetime.now().date()
            days_left = max(0, delta.days)
        
        return {
            "is_premium": is_premium and days_left > 0,
            "premium_until": premium_until.isoformat() if premium_until else None,
            "days_left": days_left
        }
        
    except Exception as e:
        logger.error(f"Error getting subscription: {e}")
        raise HTTPException(status_code=500, detail=str(e))
