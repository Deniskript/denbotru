"""
API роуты для полных настроек пользователя
Включает: риск-менеджмент, режим работы, Bybit API, уведомления
"""
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional
from decimal import Decimal

from app.api.auth import get_current_user, TelegramUser, get_user_id_from_telegram_id
from app.core.database import db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/settings", tags=["Settings"])


# ==================== PYDANTIC MODELS ====================

class SettingsResponse(BaseModel):
    """Полные настройки пользователя"""
    # Режим работы
    work_mode: str = "signals"  # 'signals' | 'auto_trading'
    trading_style: str = "SWING"  # 'SCALPING' | 'SWING' | 'HOLD'
    is_active: bool = False
    
    # Монеты
    symbols: List[str] = ["BTC", "ETH", "SOL"]
    
    # Риск-менеджмент
    risk_per_trade: float = 2.0
    max_daily_loss: float = 5.0
    max_positions: int = 5
    max_trades_per_session: int = 10
    
    # Цели
    take_profit_multiplier: float = 2.0
    stop_loss_atr_multiplier: float = 1.5
    trailing_stop_enabled: bool = False
    trailing_stop_percent: float = 1.5
    
    # Исполнение
    execution_mode: str = "virtual"  # 'virtual' | 'real'
    leverage: int = 1
    
    # Bybit API
    bybit_connected: bool = False
    bybit_balance: float = 0.0
    bybit_testnet: bool = True
    bybit_api_key_set: bool = False  # Не возвращаем сам ключ!
    
    # Уведомления
    notifications_enabled: bool = True
    notification_min_score: int = 60
    notification_min_confidence: float = 0.70
    notify_new_signals: bool = True
    notify_position_open: bool = True
    notify_position_close: bool = True
    notify_stop_loss: bool = True
    notify_take_profit: bool = True


class SettingsUpdate(BaseModel):
    """Обновление настроек"""
    work_mode: Optional[str] = None
    trading_style: Optional[str] = None
    symbols: Optional[List[str]] = None
    
    risk_per_trade: Optional[float] = Field(None, ge=0.5, le=10.0)
    max_daily_loss: Optional[float] = Field(None, ge=1.0, le=50.0)
    max_positions: Optional[int] = Field(None, ge=1, le=20)
    max_trades_per_session: Optional[int] = Field(None, ge=1, le=100)
    
    take_profit_multiplier: Optional[float] = Field(None, ge=1.0, le=10.0)
    stop_loss_atr_multiplier: Optional[float] = Field(None, ge=0.5, le=5.0)
    trailing_stop_enabled: Optional[bool] = None
    trailing_stop_percent: Optional[float] = Field(None, ge=0.5, le=10.0)
    
    execution_mode: Optional[str] = None
    leverage: Optional[int] = Field(None, ge=1, le=50)
    
    bybit_api_key: Optional[str] = None
    bybit_api_secret: Optional[str] = None
    bybit_testnet: Optional[bool] = None
    
    notifications_enabled: Optional[bool] = None
    notification_min_score: Optional[int] = Field(None, ge=0, le=100)
    notification_min_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    notify_new_signals: Optional[bool] = None
    notify_position_open: Optional[bool] = None
    notify_position_close: Optional[bool] = None
    notify_stop_loss: Optional[bool] = None
    notify_take_profit: Optional[bool] = None


class ManualPositionRequest(BaseModel):
    """Ручной ввод позиции"""
    symbol: str
    direction: str  # 'LONG' | 'SHORT'
    entry_price: float = Field(..., gt=0)
    size_usd: float = Field(..., gt=0)


class BybitCheckRequest(BaseModel):
    """Проверка Bybit API"""
    api_key: str
    api_secret: str
    testnet: bool = True


# ==================== ENDPOINTS ====================

@router.get("", response_model=SettingsResponse)
async def get_settings(user: TelegramUser = Depends(get_current_user)):
    """Получить все настройки пользователя"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    settings = await db.fetchrow(
        "SELECT * FROM trading_settings WHERE user_id = $1",
        user_id
    )
    
    if not settings:
        # Создаём настройки по умолчанию
        await db.execute("""
            INSERT INTO trading_settings (
                user_id, trading_mode, symbols, is_active, 
                risk_per_trade, daily_loss_limit, max_positions,
                work_mode, execution_mode
            )
            VALUES ($1, 'SWING', ARRAY['BTC', 'ETH', 'SOL'], false, 2.0, 5.0, 5, 'signals', 'virtual')
            ON CONFLICT (user_id) DO NOTHING
        """, user_id)
        
        return SettingsResponse()
    
    return SettingsResponse(
        work_mode=settings.get('work_mode') or 'signals',
        trading_style=settings.get('trading_mode') or 'SWING',
        is_active=settings.get('is_active') or False,
        symbols=settings.get('symbols') or ['BTC', 'ETH', 'SOL'],
        risk_per_trade=float(settings.get('risk_per_trade') or 2.0),
        max_daily_loss=float(settings.get('daily_loss_limit') or 5.0),
        max_positions=settings.get('max_positions') or 5,
        max_trades_per_session=settings.get('max_trades_per_session') or 10,
        take_profit_multiplier=float(settings.get('take_profit_multiplier') or 2.0),
        stop_loss_atr_multiplier=float(settings.get('stop_loss_atr_multiplier') or 1.5),
        trailing_stop_enabled=settings.get('trailing_stop_enabled') or False,
        trailing_stop_percent=float(settings.get('trailing_stop_percent') or 1.5),
        execution_mode=settings.get('execution_mode') or 'virtual',
        leverage=settings.get('leverage') or 1,
        bybit_connected=settings.get('bybit_connected') or False,
        bybit_balance=float(settings.get('bybit_balance') or 0.0),
        bybit_testnet=settings.get('bybit_testnet') if settings.get('bybit_testnet') is not None else True,
        bybit_api_key_set=bool(settings.get('bybit_api_key_encrypted')),
        notifications_enabled=settings.get('notifications_enabled') if settings.get('notifications_enabled') is not None else True,
        notification_min_score=settings.get('notification_min_score') or 60,
        notification_min_confidence=float(settings.get('notification_min_confidence') or 0.70),
        notify_new_signals=settings.get('notify_new_signals') if settings.get('notify_new_signals') is not None else True,
        notify_position_open=settings.get('notify_position_open') if settings.get('notify_position_open') is not None else True,
        notify_position_close=settings.get('notify_position_close') if settings.get('notify_position_close') is not None else True,
        notify_stop_loss=settings.get('notify_stop_loss') if settings.get('notify_stop_loss') is not None else True,
        notify_take_profit=settings.get('notify_take_profit') if settings.get('notify_take_profit') is not None else True,
    )


@router.put("")
async def update_settings(
    data: SettingsUpdate,
    user: TelegramUser = Depends(get_current_user)
):
    """Обновить настройки пользователя"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Проверяем/создаём запись
    existing = await db.fetchrow(
        "SELECT 1 FROM trading_settings WHERE user_id = $1",
        user_id
    )
    
    if not existing:
        await db.execute("""
            INSERT INTO trading_settings (user_id, trading_mode, symbols, is_active)
            VALUES ($1, 'SWING', ARRAY['BTC', 'ETH', 'SOL'], false)
        """, user_id)
    
    # Маппинг полей
    field_mapping = {
        'work_mode': 'work_mode',
        'trading_style': 'trading_mode',
        'symbols': 'symbols',
        'risk_per_trade': 'risk_per_trade',
        'max_daily_loss': 'daily_loss_limit',
        'max_positions': 'max_positions',
        'max_trades_per_session': 'max_trades_per_session',
        'take_profit_multiplier': 'take_profit_multiplier',
        'stop_loss_atr_multiplier': 'stop_loss_atr_multiplier',
        'trailing_stop_enabled': 'trailing_stop_enabled',
        'trailing_stop_percent': 'trailing_stop_percent',
        'execution_mode': 'execution_mode',
        'leverage': 'leverage',
        'bybit_testnet': 'bybit_testnet',
        'notifications_enabled': 'notifications_enabled',
        'notification_min_score': 'notification_min_score',
        'notification_min_confidence': 'notification_min_confidence',
        'notify_new_signals': 'notify_new_signals',
        'notify_position_open': 'notify_position_open',
        'notify_position_close': 'notify_position_close',
        'notify_stop_loss': 'notify_stop_loss',
        'notify_take_profit': 'notify_take_profit',
    }
    
    # Собираем обновления
    updates = []
    values = []
    idx = 1
    
    data_dict = data.dict(exclude_none=True)
    
    for field_name, db_column in field_mapping.items():
        if field_name in data_dict:
            value = data_dict[field_name]
            # Преобразуем trading_style в uppercase
            if field_name == 'trading_style' and value:
                value = value.upper()
            updates.append(f"{db_column} = ${idx}")
            values.append(value)
            idx += 1
    
    # Обработка Bybit API ключей (простое хранение - в проде нужно шифрование!)
    if data.bybit_api_key:
        updates.append(f"bybit_api_key_encrypted = ${idx}")
        values.append(data.bybit_api_key)  # TODO: encrypt
        idx += 1
    
    if data.bybit_api_secret:
        updates.append(f"bybit_api_secret_encrypted = ${idx}")
        values.append(data.bybit_api_secret)  # TODO: encrypt
        idx += 1
    
    if not updates:
        return {"success": True, "message": "Nothing to update"}
    
    updates.append("updated_at = NOW()")
    
    query = f"""
        UPDATE trading_settings 
        SET {', '.join(updates)}
        WHERE user_id = ${idx}
    """
    values.append(user_id)
    
    try:
        await db.execute(query, *values)
        logger.info(f"Settings updated for user {user_id}")
        return {"success": True, "message": "Settings updated successfully"}
    except Exception as e:
        logger.error(f"Error updating settings: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/check-bybit")
async def check_bybit_connection(
    data: BybitCheckRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Проверить подключение к Bybit API"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        from app.services.data_providers.bybit import BybitProvider
        
        # Создаём временный провайдер с указанными ключами
        provider = BybitProvider(
            api_key=data.api_key,
            api_secret=data.api_secret,
            testnet=data.testnet
        )
        
        # Пробуем получить баланс
        balance_data = await provider.get_wallet_balance()
        await provider.close()
        
        if balance_data and balance_data.get('success'):
            usdt_balance = balance_data.get('balance', 0)
            
            # Сохраняем успешное подключение
            await db.execute("""
                UPDATE trading_settings 
                SET bybit_connected = true,
                    bybit_balance = $1,
                    bybit_last_check = NOW(),
                    bybit_api_key_encrypted = $2,
                    bybit_api_secret_encrypted = $3,
                    bybit_testnet = $4
                WHERE user_id = $5
            """, usdt_balance, data.api_key, data.api_secret, data.testnet, user_id)
            
            return {
                "success": True,
                "connected": True,
                "balance": usdt_balance,
                "testnet": data.testnet,
                "message": f"Connected! Balance: ${usdt_balance:.2f} USDT"
            }
        else:
            return {
                "success": False,
                "connected": False,
                "message": "Could not retrieve balance. Check API permissions."
            }
            
    except Exception as e:
        logger.error(f"Bybit connection check error: {e}")
        
        # Сохраняем неуспешное подключение
        await db.execute("""
            UPDATE trading_settings 
            SET bybit_connected = false, bybit_last_check = NOW()
            WHERE user_id = $1
        """, user_id)
        
        return {
            "success": False,
            "connected": False,
            "message": f"Connection failed: {str(e)}"
        }


@router.post("/manual-position")
async def add_manual_position(
    data: ManualPositionRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Добавить позицию вручную (для отслеживания существующей сделки)"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Валидация направления
    direction = data.direction.upper()
    if direction not in ['LONG', 'SHORT']:
        raise HTTPException(status_code=400, detail="Direction must be LONG or SHORT")
    
    # Валидация символа
    valid_symbols = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'MATIC']
    symbol = data.symbol.upper()
    if symbol not in valid_symbols:
        raise HTTPException(status_code=400, detail=f"Symbol must be one of: {', '.join(valid_symbols)}")
    
    try:
        # Получаем текущую цену
        from app.services.data_providers.bybit import bybit_provider
        price_data = await bybit_provider.get_price(symbol)
        current_price = price_data.get('usd', data.entry_price) if price_data else data.entry_price
        
        # Рассчитываем PnL
        if direction == 'LONG':
            pnl_percent = ((current_price - data.entry_price) / data.entry_price) * 100
        else:
            pnl_percent = ((data.entry_price - current_price) / data.entry_price) * 100
        
        pnl = data.size_usd * (pnl_percent / 100)
        
        # Создаём позицию
        position_id = await db.fetchval("""
            INSERT INTO positions (
                user_id, symbol, direction,
                entry_price, current_price, user_entry_price,
                size_usd, pnl, pnl_percent,
                status, entry_reason, trading_mode, is_real_trading
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 'OPEN', 'Manual entry', 'MANUAL', true)
            RETURNING id
        """,
            user_id, symbol, direction,
            data.entry_price, current_price, data.entry_price,
            data.size_usd, pnl, pnl_percent
        )
        
        logger.info(f"Manual position created: {position_id} for user {user_id}")
        
        return {
            "success": True,
            "position_id": position_id,
            "symbol": symbol,
            "direction": direction,
            "entry_price": data.entry_price,
            "current_price": current_price,
            "size_usd": data.size_usd,
            "pnl": round(pnl, 2),
            "pnl_percent": round(pnl_percent, 2),
            "message": f"Position added: {symbol} {direction}"
        }
        
    except Exception as e:
        logger.error(f"Error adding manual position: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/trading-status")
async def get_trading_status(user: TelegramUser = Depends(get_current_user)):
    """Получить статус торговли для главного экрана"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Получаем настройки
    settings = await db.fetchrow(
        "SELECT * FROM trading_settings WHERE user_id = $1",
        user_id
    )
    
    # Открытые позиции
    open_positions = await db.fetchval(
        "SELECT COUNT(*) FROM positions WHERE user_id = $1 AND status = 'OPEN'",
        user_id
    ) or 0
    
    # Сегодняшние сделки
    today_stats = await db.fetchrow("""
        SELECT 
            COUNT(*) as trades,
            COALESCE(SUM(pnl), 0) as pnl,
            COALESCE(SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END)::float / NULLIF(COUNT(*), 0) * 100, 0) as win_rate
        FROM trades 
        WHERE user_id = $1 AND DATE(closed_at) = CURRENT_DATE
    """, user_id)
    
    # Последний сигнал
    last_signal = await db.fetchrow("""
        SELECT * FROM trade_signals 
        WHERE created_at > NOW() - INTERVAL '24 hours'
        ORDER BY created_at DESC 
        LIMIT 1
    """)
    
    return {
        "is_running": settings.get('is_active', False) if settings else False,
        "work_mode": settings.get('work_mode', 'signals') if settings else 'signals',
        "trading_style": settings.get('trading_mode', 'SWING') if settings else 'SWING',
        "symbols": settings.get('symbols', ['BTC', 'ETH', 'SOL']) if settings else ['BTC', 'ETH', 'SOL'],
        "open_positions": open_positions,
        "today_trades": today_stats['trades'] if today_stats else 0,
        "today_pnl": float(today_stats['pnl']) if today_stats else 0.0,
        "win_rate": float(today_stats['win_rate']) if today_stats else 0.0,
        "last_signal": {
            "symbol": last_signal['symbol'],
            "direction": last_signal['direction'],
            "score": float(last_signal['score']),
            "confidence": float(last_signal['confidence']),
            "created_at": last_signal['created_at'].isoformat()
        } if last_signal else None
    }
