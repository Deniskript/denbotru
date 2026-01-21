"""Authentication middleware."""

from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
import logging

from app.core.database import db

logger = logging.getLogger(__name__)


class AuthMiddleware(BaseMiddleware):
    """Middleware to check and create users."""
    
    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: Dict[str, Any]
    ) -> Any:
        """Process event and ensure user exists.
        
        Args:
            handler: Next handler
            event: Event (Message or CallbackQuery)
            data: Handler data
            
        Returns:
            Handler result
        """
        user = event.from_user
        
        if not user:
            return await handler(event, data)
        
        try:
            # Check if user exists
            db_user = await db.fetchrow(
                "SELECT * FROM users WHERE telegram_id = $1",
                user.id
            )
            
            if not db_user:
                # Create new user
                await db.execute(
                    """
                    INSERT INTO users (telegram_id, username, first_name)
                    VALUES ($1, $2, $3)
                    """,
                    user.id, user.username, user.first_name
                )
                logger.info(f"Created new user: {user.id}")
            
            # Add user to data
            data['db_user'] = db_user
            
        except Exception as e:
            logger.error(f"Error in auth middleware: {e}")
        
        return await handler(event, data)
