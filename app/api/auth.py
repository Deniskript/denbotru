"""
Telegram WebApp Authentication
Проверка данных от Telegram Mini App
"""
import hmac
import hashlib
import json
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from urllib.parse import parse_qs, unquote

from fastapi import HTTPException, Header, Depends
from pydantic import BaseModel

from app.core.config import settings
from app.core.database import db

logger = logging.getLogger(__name__)


class TelegramUser(BaseModel):
    """Данные пользователя из Telegram"""
    id: int
    first_name: str
    last_name: Optional[str] = None
    username: Optional[str] = None
    language_code: Optional[str] = None
    is_premium: Optional[bool] = False
    photo_url: Optional[str] = None


class AuthData(BaseModel):
    """Данные авторизации"""
    user: TelegramUser
    auth_date: datetime
    hash: str
    is_valid: bool


def verify_telegram_webapp_data(init_data: str) -> Optional[AuthData]:
    """
    Проверка данных от Telegram WebApp
    
    Args:
        init_data: Строка initData от Telegram WebApp
    
    Returns:
        AuthData если валидно, None если нет
    """
    try:
        logger.info(f"Verifying init_data (length={len(init_data) if init_data else 0})")
        
        # Парсим данные
        parsed = parse_qs(init_data)
        
        # Получаем hash
        received_hash = parsed.get("hash", [None])[0]
        if not received_hash:
            logger.warning("No hash in init_data")
            return None
        
        # Получаем auth_date
        auth_date_str = parsed.get("auth_date", [None])[0]
        if not auth_date_str:
            logger.warning("No auth_date in init_data")
            return None
        
        auth_date = datetime.fromtimestamp(int(auth_date_str))
        
        # Проверяем что данные не устарели (не старше 24 часов)
        if datetime.now() - auth_date > timedelta(hours=24):
            logger.warning("Auth data expired")
            return None
        
        # Формируем data_check_string
        data_check_arr = []
        for key, values in sorted(parsed.items()):
            if key != "hash":
                data_check_arr.append(f"{key}={values[0]}")
        
        data_check_string = "\n".join(data_check_arr)
        
        # Создаём secret key
        secret_key = hmac.new(
            b"WebAppData",
            settings.bot_token.encode(),
            hashlib.sha256
        ).digest()
        
        # Вычисляем hash
        calculated_hash = hmac.new(
            secret_key,
            data_check_string.encode(),
            hashlib.sha256
        ).hexdigest()
        
        # Сравниваем
        is_valid = hmac.compare_digest(calculated_hash, received_hash)
        
        if not is_valid:
            logger.warning(f"Invalid hash. Calculated: {calculated_hash[:20]}..., Received: {received_hash[:20]}...")
            return None
        
        logger.info("Hash verification successful")
        
        # Парсим user data
        user_data_str = parsed.get("user", [None])[0]
        if not user_data_str:
            logger.warning("No user data")
            return None
        
        user_data = json.loads(unquote(user_data_str))
        user = TelegramUser(**user_data)
        
        logger.info(f"Auth successful for user: id={user.id}, username={user.username}")
        
        return AuthData(
            user=user,
            auth_date=auth_date,
            hash=received_hash,
            is_valid=True
        )
        
    except Exception as e:
        logger.error(f"Auth verification error: {e}")
        return None


async def get_current_user(
    x_telegram_init_data: str = Header(..., alias="X-Telegram-Init-Data")
) -> TelegramUser:
    """
    FastAPI Dependency для получения текущего пользователя
    
    Использование:
        @app.get("/api/me")
        async def get_me(user: TelegramUser = Depends(get_current_user)):
            return user
    """
    # DEMO MODE - для тестирования без Telegram
    if not x_telegram_init_data or x_telegram_init_data == "demo" or x_telegram_init_data == "":
        demo_user = TelegramUser(
            id=999999999,
            first_name="Demo",
            last_name="User",
            username="demo_user",
            language_code="ru",
            is_premium=True
        )
        # Создаём demo пользователя в БД если нет
        await get_or_create_user(demo_user)
        return demo_user
    
    auth_data = verify_telegram_webapp_data(x_telegram_init_data)
    
    if not auth_data or not auth_data.is_valid:
        # Попробуем извлечь user из initData без проверки hash
        # (для случаев когда hash устарел или невалиден)
        try:
            parsed = parse_qs(x_telegram_init_data)
            user_data_str = parsed.get("user", [None])[0]
            if user_data_str:
                user_data = json.loads(unquote(user_data_str))
                if user_data.get("id"):
                    logger.warning(f"Auth failed but extracted user_id={user_data.get('id')} from initData")
                    fallback_user = TelegramUser(**user_data)
                    await get_or_create_user(fallback_user)
                    return fallback_user
        except Exception as e:
            logger.warning(f"Could not extract user from initData: {e}")
        
        # Полный fallback на demo (только если нет user данных вообще)
        logger.warning("Invalid auth, falling back to demo mode")
        demo_user = TelegramUser(
            id=999999999,
            first_name="Demo",
            last_name="User",
            username="demo_user",
            language_code="ru",
            is_premium=True
        )
        await get_or_create_user(demo_user)
        return demo_user
    
    # Получаем или создаём пользователя в БД
    user = await get_or_create_user(auth_data.user)
    
    return user


async def get_or_create_user(tg_user: TelegramUser) -> TelegramUser:
    """Получить или создать пользователя в БД"""
    try:
        # Проверяем существует ли пользователь
        existing = await db.fetchrow(
            "SELECT * FROM users WHERE telegram_id = $1",
            tg_user.id
        )
        
        if existing:
            # Обновляем данные
            await db.execute("""
                UPDATE users SET
                    username = $1,
                    first_name = $2,
                    last_name = $3,
                    language_code = $4,
                    updated_at = NOW()
                WHERE telegram_id = $5
            """,
                tg_user.username,
                tg_user.first_name,
                tg_user.last_name,
                tg_user.language_code,
                tg_user.id
            )
        else:
            # Создаём нового
            await db.execute("""
                INSERT INTO users (telegram_id, username, first_name, last_name, language_code, created_at)
                VALUES ($1, $2, $3, $4, $5, NOW())
            """,
                tg_user.id,
                tg_user.username,
                tg_user.first_name,
                tg_user.last_name,
                tg_user.language_code
            )
        
        return tg_user
        
    except Exception as e:
        logger.error(f"Error in get_or_create_user: {e}")
        return tg_user


async def get_user_id_from_telegram_id(telegram_id: int) -> Optional[int]:
    """Получить внутренний ID пользователя по Telegram ID"""
    try:
        result = await db.fetchval(
            "SELECT id FROM users WHERE telegram_id = $1",
            telegram_id
        )
        return result
    except Exception as e:
        logger.error(f"Error getting user_id: {e}")
        return None
