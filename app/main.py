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

# Import middlewares
from app.middlewares.auth import AuthMiddleware
from app.middlewares.rate_limit import RateLimitMiddleware
from app.middlewares.subscription import SubscriptionMiddleware

# Import Trading Engine
from app.trading import TradingEngine

# Configure logging
settings.setup_logging()
logger = logging.getLogger(__name__)

# Global Trading Engine instance
trading_engine: TradingEngine = None
trading_engine_task: asyncio.Task = None

# Bot and dispatcher will be initialized in main()
bot: Bot = None
dp = Dispatcher()


async def on_signal_generated(signal):
    """Callback when new trading signal is generated."""
    logger.info(f"📊 New signal: {signal.symbol} {signal.direction.value} (score: {signal.score:.1f})")


async def on_position_opened(position):
    """Callback when position is opened."""
    logger.info(f"📈 Position opened: {position.symbol} {position.direction.value} @ ${position.entry_price:.2f}")


async def on_position_closed(position):
    """Callback when position is closed."""
    pnl_emoji = "✅" if position.pnl >= 0 else "❌"
    logger.info(f"{pnl_emoji} Position closed: {position.symbol}, PnL: ${position.pnl:.2f} ({position.pnl_percent:.2f}%)")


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
