"""
FastAPI Application - главная точка входа API
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import db
from app.core.redis import redis_client
from app.api.routes import signals, positions, stats, user, analysis, trading, settings
from app.api.routes import activity, macro, trading_control
from app.api.websocket import websocket_endpoint

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle events"""
    # Startup
    logger.info("🚀 Starting API server...")
    await db.connect()
    logger.info("✅ Database connected")
    await redis_client.connect()
    
    yield
    
    # Shutdown
    logger.info("🛑 Shutting down API server...")
    await redis_client.disconnect()
    await db.disconnect()
    logger.info("✅ Database disconnected")


# Создаём приложение
app = FastAPI(
    title="Crypto AI Trader API",
    description="API для Telegram Mini App криптовалютного трейдера",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)

# CORS для WebApp
cors_origins = [
    "https://web.telegram.org",
    "https://app.cryptoden.ru",
    "https://cryptoden.ru",
    "http://localhost:3000",
    "http://localhost:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Подключаем роуты
app.include_router(signals.router, prefix="/api")
app.include_router(positions.router, prefix="/api")
app.include_router(stats.router, prefix="/api")
app.include_router(user.router, prefix="/api")
app.include_router(analysis.router, prefix="/api")
app.include_router(trading.router, prefix="/api")
app.include_router(settings.router, prefix="/api")
app.include_router(activity.router)  # уже с prefix="/api/activity"
app.include_router(macro.router)      # уже с prefix="/api/macro"
app.include_router(trading_control.router)  # уже с prefix="/api/trading"

# WebSocket
app.websocket("/ws")(websocket_endpoint)


# Health check
@app.get("/health")
async def health_check():
    """Проверка здоровья API"""
    return {
        "status": "healthy",
        "service": "crypto-ai-api",
        "version": "1.0.0"
    }


@app.get("/api")
async def api_root():
    """Корневой эндпоинт API"""
    return {
        "message": "Crypto AI Trader API",
        "version": "1.0.0",
        "docs": "/api/docs",
        "endpoints": {
            "signals": "/api/signals",
            "positions": "/api/positions",
            "stats": "/api/stats",
            "user": "/api/user",
            "analysis": "/api/analysis",
            "trading": "/api/trading",
            "settings": "/api/settings",
            "websocket": "/ws"
        }
    }


# Для запуска через uvicorn
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
