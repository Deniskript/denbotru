"""
API роуты для управления Trading Engine
"""
import logging
import asyncio
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from app.api.auth import get_current_user, TelegramUser, get_user_id_from_telegram_id
from app.core.database import db
from app.trading import TradingEngine
from app.trading.models import TradingMode

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/trading", tags=["Trading"])

# Глобальный registry для Trading Engines (per user)
TRADING_ENGINES = {}  # {user_id: TradingEngine}
TRADING_TASKS = {}  # {user_id: asyncio.Task}


class StartTradingRequest(BaseModel):
    trading_mode: str = "SWING"  # SCALPING / SWING / POSITION / HOLD
    symbols: List[str] = ["BTC", "ETH", "SOL"]
    risk_per_trade: float = 2.0


class TradingSettingsUpdate(BaseModel):
    trading_mode: Optional[str] = None
    symbols: Optional[List[str]] = None
    is_active: Optional[bool] = None
    risk_per_trade: Optional[float] = None


@router.post("/start")
async def start_trading(
    request: StartTradingRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Запустить Trading Engine для пользователя"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Проверяем что не запущен уже
    if user_id in TRADING_ENGINES and TRADING_ENGINES[user_id].is_running:
        return {
            "success": False,
            "message": "Trading already running",
            "status": await get_trading_status_internal(user_id)
        }
    
    try:
        # Создаём Engine
        engine = TradingEngine(user_id=user_id)
        
        # Парсим режим
        try:
            mode = TradingMode(request.trading_mode.upper())
        except ValueError:
            mode = TradingMode.SWING
        
        engine.set_mode(mode)
        engine.set_symbols(request.symbols)
        
        # Сохраняем настройки в БД
        await db.execute("""
            INSERT INTO trading_settings (user_id, trading_mode, symbols, is_active, risk_per_trade, created_at)
            VALUES ($1, $2, $3, true, $4, NOW())
            ON CONFLICT (user_id) DO UPDATE SET
                trading_mode = $2,
                symbols = $3,
                is_active = true,
                risk_per_trade = $4,
                updated_at = NOW()
        """, user_id, request.trading_mode, request.symbols, request.risk_per_trade)
        
        # Запускаем Engine в фоне
        async def run_engine():
            try:
                await engine.start()
            except Exception as e:
                logger.error(f"Trading engine error for user {user_id}: {e}")
        
        task = asyncio.create_task(run_engine())
        
        # Сохраняем в registry
        TRADING_ENGINES[user_id] = engine
        TRADING_TASKS[user_id] = task
        
        logger.info(f"Trading started for user {user_id}")
        
        return {
            "success": True,
            "message": "Trading started successfully",
            "status": await get_trading_status_internal(user_id)
        }
        
    except Exception as e:
        logger.error(f"Error starting trading for user {user_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stop")
async def stop_trading(user: TelegramUser = Depends(get_current_user)):
    """Остановить Trading Engine"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user_id not in TRADING_ENGINES:
        # Обновляем БД на всякий случай
        await db.execute(
            "UPDATE trading_settings SET is_active = false WHERE user_id = $1",
            user_id
        )
        return {"success": True, "message": "Trading was not running"}
    
    try:
        engine = TRADING_ENGINES[user_id]
        await engine.stop()
        
        # Отменяем task
        if user_id in TRADING_TASKS:
            task = TRADING_TASKS[user_id]
            task.cancel()
            del TRADING_TASKS[user_id]
        
        del TRADING_ENGINES[user_id]
        
        # Обновляем БД
        await db.execute(
            "UPDATE trading_settings SET is_active = false WHERE user_id = $1",
            user_id
        )
        
        logger.info(f"Trading stopped for user {user_id}")
        
        return {"success": True, "message": "Trading stopped"}
        
    except Exception as e:
        logger.error(f"Error stopping trading for user {user_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def get_trading_status(user: TelegramUser = Depends(get_current_user)):
    """Получить статус Trading Engine"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    return await get_trading_status_internal(user_id)


async def get_trading_status_internal(user_id: int) -> dict:
    """Внутренняя функция для получения статуса"""
    engine = TRADING_ENGINES.get(user_id)
    
    # Получаем настройки из БД
    settings = await db.fetchrow(
        "SELECT * FROM trading_settings WHERE user_id = $1",
        user_id
    )
    
    if not settings:
        return {
            "is_running": False,
            "trading_mode": "SWING",
            "symbols": ["BTC", "ETH", "SOL"],
            "open_positions": 0,
            "today_trades": 0,
            "today_pnl": 0.0,
            "win_rate": 0.0
        }
    
    # Считаем открытые позиции
    open_positions = await db.fetchval(
        "SELECT COUNT(*) FROM positions WHERE user_id = $1 AND status = 'OPEN'",
        user_id
    ) or 0
    
    # Сегодняшние сделки
    today_stats = await db.fetchrow("""
        SELECT COUNT(*) as trades, COALESCE(SUM(pnl), 0) as pnl
        FROM trades 
        WHERE user_id = $1 AND DATE(closed_at) = CURRENT_DATE
    """, user_id)
    
    # Win rate за последние 7 дней
    win_rate_data = await db.fetchrow("""
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN is_winner THEN 1 ELSE 0 END) as wins
        FROM trades 
        WHERE user_id = $1 AND closed_at > NOW() - INTERVAL '7 days'
    """, user_id)
    
    win_rate = 0.0
    if win_rate_data and win_rate_data['total'] > 0:
        win_rate = (win_rate_data['wins'] / win_rate_data['total']) * 100
    
    return {
        "is_running": engine.is_running if engine else settings.get('is_active', False),
        "trading_mode": settings['trading_mode'],
        "symbols": settings['symbols'] or ["BTC", "ETH", "SOL"],
        "open_positions": open_positions,
        "today_trades": today_stats['trades'] if today_stats else 0,
        "today_pnl": float(today_stats['pnl']) if today_stats else 0.0,
        "win_rate": round(win_rate, 1)
    }


@router.get("/settings")
async def get_trading_settings(user: TelegramUser = Depends(get_current_user)):
    """Получить настройки торговли"""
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
            INSERT INTO trading_settings (user_id, trading_mode, symbols, is_active, risk_per_trade, created_at)
            VALUES ($1, 'SWING', ARRAY['BTC', 'ETH', 'SOL'], false, 2.0, NOW())
            ON CONFLICT (user_id) DO NOTHING
        """, user_id)
        
        return {
            "trading_mode": "SWING",
            "symbols": ["BTC", "ETH", "SOL"],
            "is_active": False,
            "max_positions": 5,
            "risk_per_trade": 2.0,
            "notifications_enabled": True
        }
    
    return {
        "trading_mode": settings['trading_mode'],
        "symbols": settings['symbols'] or ["BTC", "ETH", "SOL"],
        "is_active": settings['is_active'],
        "max_positions": settings.get('max_positions', 5),
        "risk_per_trade": settings.get('risk_per_trade', 2.0),
        "notifications_enabled": settings.get('notifications_enabled', True)
    }


@router.put("/settings")
async def update_trading_settings(
    update: TradingSettingsUpdate,
    user: TelegramUser = Depends(get_current_user)
):
    """Обновить настройки торговли"""
    user_id = await get_user_id_from_telegram_id(user.id)
    
    if not user_id:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Сначала проверяем/создаём запись
    existing = await db.fetchrow(
        "SELECT 1 FROM trading_settings WHERE user_id = $1",
        user_id
    )
    
    if not existing:
        await db.execute("""
            INSERT INTO trading_settings (user_id, trading_mode, symbols, is_active, risk_per_trade, created_at)
            VALUES ($1, 'SWING', ARRAY['BTC', 'ETH', 'SOL'], false, 2.0, NOW())
        """, user_id)
    
    # Обновляем только предоставленные поля
    updates = []
    params = []
    param_idx = 1
    
    if update.trading_mode:
        updates.append(f"trading_mode = ${param_idx}")
        params.append(update.trading_mode.upper())
        param_idx += 1
    
    if update.symbols:
        updates.append(f"symbols = ${param_idx}")
        params.append(update.symbols)
        param_idx += 1
    
    if update.is_active is not None:
        updates.append(f"is_active = ${param_idx}")
        params.append(update.is_active)
        param_idx += 1
    
    if update.risk_per_trade:
        updates.append(f"risk_per_trade = ${param_idx}")
        params.append(update.risk_per_trade)
        param_idx += 1
    
    if updates:
        query = f"""
            UPDATE trading_settings 
            SET {', '.join(updates)}, updated_at = NOW()
            WHERE user_id = ${param_idx}
        """
        params.append(user_id)
        await db.execute(query, *params)
        
        # Если Engine запущен - обновляем его настройки
        if user_id in TRADING_ENGINES:
            engine = TRADING_ENGINES[user_id]
            if update.trading_mode:
                try:
                    engine.set_mode(TradingMode(update.trading_mode.upper()))
                except ValueError:
                    pass
            if update.symbols:
                engine.set_symbols(update.symbols)
    
    logger.info(f"Trading settings updated for user {user_id}")
    
    return {"success": True, "message": "Settings updated"}
