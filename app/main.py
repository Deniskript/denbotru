"""Main bot application file."""

import asyncio
import logging
import socket

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession

from app.core.config import settings
from app.core.database import db
from app.core.redis import redis_client
from app.services.data_providers.coingecko import coingecko_provider
from app.services.data_providers.bybit import bybit_provider

# Import handlers
from app.handlers import start, analysis, subscription, alerts
from app.handlers import trading_commands
from app.handlers.trading_mode import router as trading_mode_router

# Import middlewares
from app.middlewares.auth import AuthMiddleware
from app.middlewares.rate_limit import RateLimitMiddleware
from app.middlewares.subscription import SubscriptionMiddleware

# Import Trading Engine
from app.trading import TradingEngine

# Import Trading Notifier
from app.trading.notifier import init_notifier

# Configure logging
settings.setup_logging()
logger = logging.getLogger(__name__)

# Подавляем предупреждения asyncio о незакрытых сессиях
# (они закрываются корректно, но asyncio выводит warning до полного завершения)
logging.getLogger('asyncio').setLevel(logging.CRITICAL)

# Global Trading Engine instance
trading_engine: TradingEngine = None
trading_engine_task: asyncio.Task = None

# Bot and dispatcher will be initialized in main()
bot: Bot = None
dp = Dispatcher()


async def get_users_for_notifications(min_score: int = 0, min_confidence: float = 0):
    """Get users who should receive notifications based on their settings."""
    try:
        users = await db.fetch("""
            SELECT u.telegram_id, ts.notification_min_score, ts.notification_min_confidence,
                   ts.notify_new_signals, ts.notify_position_open, ts.notify_position_close,
                   ts.notify_stop_loss, ts.notify_take_profit
            FROM users u
            JOIN trading_settings ts ON u.id = ts.user_id
            WHERE ts.notifications_enabled = true
              AND (ts.notification_min_score <= $1 OR $1 = 0)
              AND (ts.notification_min_confidence <= $2 OR $2 = 0)
        """, min_score, min_confidence)
        return users
    except Exception as e:
        logger.error(f"Error getting users for notifications: {e}")
        return []


async def send_notification_to_users(text: str, users: list = None, signal_score: int = 0, signal_confidence: float = 0, notification_type: str = 'signal'):
    """Send notification to all eligible users."""
    global bot
    if not bot:
        return
    
    try:
        if users is None:
            users = await get_users_for_notifications(signal_score, signal_confidence)
        
        for user in users:
            # Check notification type preference
            if notification_type == 'signal' and not user.get('notify_new_signals', True):
                continue
            if notification_type == 'position_open' and not user.get('notify_position_open', True):
                continue
            if notification_type == 'position_close' and not user.get('notify_position_close', True):
                continue
            if notification_type == 'stop_loss' and not user.get('notify_stop_loss', True):
                continue
            if notification_type == 'take_profit' and not user.get('notify_take_profit', True):
                continue
            
            try:
                await bot.send_message(
                    chat_id=user['telegram_id'],
                    text=text,
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.warning(f"Failed to send notification to user {user['telegram_id']}: {e}")
                
    except Exception as e:
        logger.error(f"Error sending notifications: {e}")


async def on_signal_generated(signal):
    """Callback when new trading signal is generated."""
    direction_str = signal.direction.value if hasattr(signal.direction, 'value') else str(signal.direction)
    logger.info(f"📊 New signal: {signal.symbol} {direction_str} (score: {signal.score:.1f})")
    
    # Prepare notification text
    direction_emoji = "🟢" if direction_str == "LONG" else "🔴"
    score_emoji = "🔥" if abs(signal.score) >= 70 else "📊"
    
    text = (
        f"{score_emoji} *НОВЫЙ СИГНАЛ*\n\n"
        f"🪙 *{signal.symbol}/USDT*\n"
        f"{direction_emoji} Направление: *{direction_str}*\n"
        f"📊 Score: *{signal.score:+.0f}*\n"
        f"🎯 Confidence: *{signal.confidence*100:.0f}%*\n"
    )
    
    if hasattr(signal, 'entry_price') and signal.entry_price:
        text += f"\n💰 Вход: *${signal.entry_price:,.2f}*"
    if hasattr(signal, 'stop_loss') and signal.stop_loss:
        text += f"\n🛑 Stop Loss: *${signal.stop_loss:,.2f}*"
    if hasattr(signal, 'take_profit') and signal.take_profit:
        text += f"\n✅ Take Profit: *${signal.take_profit:,.2f}*"
    
    if hasattr(signal, 'ai_reasoning') and signal.ai_reasoning:
        reasoning = signal.ai_reasoning[:200] + "..." if len(signal.ai_reasoning) > 200 else signal.ai_reasoning
        text += f"\n\n🤖 _{reasoning}_"
    
    # Send to users
    await send_notification_to_users(
        text, 
        signal_score=int(abs(signal.score)), 
        signal_confidence=signal.confidence,
        notification_type='signal'
    )


async def on_position_opened(position, signal=None):
    """Callback when position is opened."""
    direction_str = position.direction.value if hasattr(position.direction, 'value') else str(position.direction)
    logger.info(f"📈 Position opened: {position.symbol} {direction_str} @ ${position.entry_price:.2f}")
    
    direction_emoji = "🟢" if direction_str == "LONG" else "🔴"
    
    text = (
        f"📈 *ПОЗИЦИЯ ОТКРЫТА*\n\n"
        f"🪙 *{position.symbol}/USDT*\n"
        f"{direction_emoji} Направление: *{direction_str}*\n"
        f"💰 Вход: *${position.entry_price:,.2f}*\n"
        f"📏 Размер: *${position.size_usd:,.2f}*\n"
    )
    
    if hasattr(position, 'stop_loss') and position.stop_loss:
        text += f"🛑 Stop Loss: *${position.stop_loss:,.2f}*\n"
    if hasattr(position, 'take_profit') and position.take_profit:
        text += f"✅ Take Profit: *${position.take_profit:,.2f}*"
    
    await send_notification_to_users(text, notification_type='position_open')


async def on_position_closed(event):
    """Callback when position is closed."""
    position = event.get('trade') or event.get('position') if isinstance(event, dict) else event
    if not position:
        return
        
    pnl = getattr(position, 'pnl', 0) or 0
    pnl_percent = getattr(position, 'pnl_percent', 0) or 0
    pnl_emoji = "✅" if pnl >= 0 else "❌"
    
    logger.info(f"{pnl_emoji} Position closed: {position.symbol}, PnL: ${pnl:.2f} ({pnl_percent:.2f}%)")
    
    # Determine close reason
    close_reason = getattr(position, 'close_reason', '') or event.get('type', 'close') if isinstance(event, dict) else 'close'
    
    if 'stop' in close_reason.lower():
        title = "🛑 *STOP LOSS*"
        notification_type = 'stop_loss'
    elif 'take' in close_reason.lower() or 'profit' in close_reason.lower():
        title = "🎉 *TAKE PROFIT*"
        notification_type = 'take_profit'
    else:
        title = f"{pnl_emoji} *ПОЗИЦИЯ ЗАКРЫТА*"
        notification_type = 'position_close'
    
    text = (
        f"{title}\n\n"
        f"🪙 *{position.symbol}/USDT*\n"
        f"{'🟢' if pnl >= 0 else '🔴'} PnL: *${pnl:+,.2f}* ({pnl_percent:+.2f}%)\n"
    )
    
    if hasattr(position, 'entry_price'):
        text += f"💰 Вход: ${position.entry_price:,.2f}\n"
    if hasattr(position, 'exit_price') and position.exit_price:
        text += f"💰 Выход: ${position.exit_price:,.2f}"
    
    await send_notification_to_users(text, notification_type=notification_type)


async def start_trading_engine():
    """Start Trading Engine in background."""
    global trading_engine, trading_engine_task
    
    try:
        trading_engine = TradingEngine(user_id=0)
        trading_engine.set_callbacks(
            on_signal=on_signal_generated,
            on_position_opened=on_position_opened,
            on_position_closed=on_position_closed
        )
        await trading_engine.start()
    except Exception as e:
        logger.error(f"Trading Engine error: {e}", exc_info=True)


async def on_startup():
    """Execute on bot startup."""
    global trading_engine_task
    
    logger.info("🚀 Starting Crypto AI Analyst Bot...")
    
    try:
        # Validate configuration
        settings.validate_config()
        logger.info("✅ Configuration validated successfully")
        
        # Connect to PostgreSQL
        await db.connect()
        await db.init_tables()
        logger.info("✅ Database connected and initialized")
        
        # Connect to Redis
        await redis_client.connect()
        logger.info("✅ Redis connected")
        
        # Start Trading Engine in background
        trading_engine_task = asyncio.create_task(start_trading_engine())
        logger.info("🤖 Trading Engine started in background")
        
        logger.info("🎉 Bot started successfully!")
        
    except Exception as e:
        logger.error(f"Error during startup: {e}")
        raise


async def on_shutdown():
    """Execute on bot shutdown."""
    global trading_engine, trading_engine_task
    
    logger.info("🛑 Shutting down bot...")
    
    try:
        # Stop Trading Engine
        if trading_engine:
            await trading_engine.stop()
            logger.info("✅ Trading Engine stopped")
        
        if trading_engine_task and not trading_engine_task.done():
            trading_engine_task.cancel()
            try:
                await trading_engine_task
            except asyncio.CancelledError:
                pass
        
        # Close all module sessions
        try:
            from app.modules import sentiment_module, news_module, whale_module
            
            # Даём время на завершение текущих запросов
            await asyncio.sleep(0.5)
            
            await sentiment_module.close()
            await news_module.close()
            await whale_module.close()
            
            # Ещё пауза для полного закрытия
            await asyncio.sleep(0.5)
            
            logger.info("✅ Analysis modules closed")
        except Exception as e:
            logger.debug(f"Module cleanup: {e}")
        
        # Close data provider sessions
        await coingecko_provider.close()
        await bybit_provider.close()
        logger.info("✅ Data providers closed")
        
        # Close database connection
        await db.disconnect()
        logger.info("✅ Database disconnected")
        
        # Close Redis connection
        await redis_client.disconnect()
        logger.info("✅ Redis disconnected")
        
        # Close bot session
        await bot.session.close()
        logger.info("✅ Bot session closed")
        
        # Финальная пауза для закрытия всех соединений
        await asyncio.sleep(0.3)
        
        logger.info("🎉 Bot stopped successfully")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


def setup_middlewares():
    """Setup all middlewares."""
    # Register middlewares (order matters!)
    dp.message.middleware(AuthMiddleware())
    dp.callback_query.middleware(AuthMiddleware())
    
    dp.message.middleware(RateLimitMiddleware())
    dp.callback_query.middleware(RateLimitMiddleware())
    
    dp.message.middleware(SubscriptionMiddleware())
    dp.callback_query.middleware(SubscriptionMiddleware())
    
    logger.info("Middlewares registered")


def setup_routers():
    """Setup all routers."""
    # Register routers (order matters!)
    dp.include_router(start.router)
    dp.include_router(analysis.router)
    dp.include_router(subscription.router)
    dp.include_router(alerts.router)
    dp.include_router(trading_mode_router)
    dp.include_router(trading_commands.router)
    
    logger.info("Routers registered")


async def main():
    """Main function to run the bot."""
    global bot
    
    try:
        # Create session with IPv4 only (IPv6 not working on this server)
        session = AiohttpSession()
        session._connector_init["family"] = socket.AF_INET
        
        # Initialize bot with IPv4 session
        bot = Bot(
            token=settings.bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
            session=session
        )
        
        # Setup middlewares and routers
        setup_middlewares()
        setup_routers()
        
        # Startup
        await on_startup()
        
        # Initialize Trading Notifier
        init_notifier(bot)
        logger.info("✅ Trading Notifier initialized")
        
        # Start polling
        logger.info("Starting polling...")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
        
    except KeyboardInterrupt:
        logger.info("Bot stopped by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"Critical error in main: {e}", exc_info=True)
    finally:
        await on_shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")
