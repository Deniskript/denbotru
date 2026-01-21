"""
WebSocket для realtime данных
"""
import asyncio
import json
import logging
from typing import Dict, Set
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect

from app.api.auth import verify_telegram_webapp_data

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Менеджер WebSocket соединений"""
    
    def __init__(self):
        # user_id -> set of websockets
        self.active_connections: Dict[int, Set[WebSocket]] = {}
        # Все соединения для broadcast
        self.all_connections: Set[WebSocket] = set()
    
    async def connect(self, websocket: WebSocket, user_id: int):
        """Подключить пользователя"""
        await websocket.accept()
        
        if user_id not in self.active_connections:
            self.active_connections[user_id] = set()
        
        self.active_connections[user_id].add(websocket)
        self.all_connections.add(websocket)
        
        logger.info(f"WebSocket connected: user {user_id}")
    
    def disconnect(self, websocket: WebSocket, user_id: int):
        """Отключить пользователя"""
        if user_id in self.active_connections:
            self.active_connections[user_id].discard(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
        
        self.all_connections.discard(websocket)
        logger.info(f"WebSocket disconnected: user {user_id}")
    
    async def send_to_user(self, user_id: int, message: dict):
        """Отправить сообщение конкретному пользователю"""
        if user_id in self.active_connections:
            message["timestamp"] = datetime.utcnow().isoformat()
            
            for connection in self.active_connections[user_id].copy():
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logger.error(f"Error sending to user {user_id}: {e}")
                    self.active_connections[user_id].discard(connection)
    
    async def broadcast(self, message: dict):
        """Отправить сообщение всем пользователям"""
        message["timestamp"] = datetime.utcnow().isoformat()
        
        for connection in self.all_connections.copy():
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Broadcast error: {e}")
                self.all_connections.discard(connection)
    
    async def send_signal(self, signal_data: dict):
        """Отправить сигнал всем"""
        await self.broadcast({
            "type": "signal",
            "data": signal_data
        })
    
    async def send_position_update(self, user_id: int, position_data: dict):
        """Отправить обновление позиции пользователю"""
        await self.send_to_user(user_id, {
            "type": "position_update",
            "data": position_data
        })
    
    async def send_position_closed(self, user_id: int, trade_data: dict):
        """Отправить уведомление о закрытии позиции"""
        await self.send_to_user(user_id, {
            "type": "position_closed",
            "data": trade_data
        })
    
    async def send_price_update(self, symbol: str, price: float, change: float):
        """Отправить обновление цены всем"""
        await self.broadcast({
            "type": "price_update",
            "data": {
                "symbol": symbol,
                "price": price,
                "change_percent": change
            }
        })


# Глобальный менеджер соединений
ws_manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint
    
    Подключение: ws://domain/ws?init_data=...
    
    Сообщения от клиента:
    - {"type": "subscribe", "symbols": ["BTC", "ETH"]}
    - {"type": "ping"}
    
    Сообщения от сервера:
    - {"type": "signal", "data": {...}}
    - {"type": "position_update", "data": {...}}
    - {"type": "position_closed", "data": {...}}
    - {"type": "price_update", "data": {...}}
    - {"type": "pong"}
    """
    # Получаем init_data из query params
    init_data = websocket.query_params.get("init_data", "")
    
    # Проверяем авторизацию
    auth_data = verify_telegram_webapp_data(init_data)
    
    if not auth_data or not auth_data.is_valid:
        await websocket.close(code=4001, reason="Unauthorized")
        return
    
    user_id = auth_data.user.id
    
    await ws_manager.connect(websocket, user_id)
    
    try:
        # Отправляем приветствие
        await websocket.send_json({
            "type": "connected",
            "data": {
                "user_id": user_id,
                "message": "Connected to Crypto AI WebSocket"
            },
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Слушаем сообщения
        while True:
            try:
                data = await asyncio.wait_for(
                    websocket.receive_json(),
                    timeout=60.0  # Таймаут 60 секунд
                )
                
                msg_type = data.get("type")
                
                if msg_type == "ping":
                    await websocket.send_json({
                        "type": "pong",
                        "timestamp": datetime.utcnow().isoformat()
                    })
                
                elif msg_type == "subscribe":
                    symbols = data.get("symbols", [])
                    logger.info(f"User {user_id} subscribed to: {symbols}")
                    await websocket.send_json({
                        "type": "subscribed",
                        "data": {"symbols": symbols},
                        "timestamp": datetime.utcnow().isoformat()
                    })
                
            except asyncio.TimeoutError:
                # Отправляем ping для поддержания соединения
                try:
                    await websocket.send_json({
                        "type": "ping",
                        "timestamp": datetime.utcnow().isoformat()
                    })
                except:
                    break
                    
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        ws_manager.disconnect(websocket, user_id)
