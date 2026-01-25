"""Subscription checking middleware.

DEV MODE: Все пользователи имеют Premium статус на время разработки.
"""

from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
from datetime import datetime
import logging

from app.core.database import db

logger = logging.getLogger(__name__)

# DEV MODE: Все пользователи Premium
DEV_MODE_ALL_PREMIUM = True


class SubscriptionMiddleware(BaseMiddleware):
    """Middleware to check subscription status."""
    
    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: Dict[str, Any]
    ) -> Any:
        """Check subscription status and add to data.
        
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
        
        # DEV MODE: Все пользователи Premium
        if DEV_MODE_ALL_PREMIUM:
            data['is_premium'] = True
            return await handler(event, data)
        
        try:
            # Get user subscription info
            user_data = await db.fetchrow(
                """
                SELECT is_premium, premium_until
                FROM users
                WHERE telegram_id = $1
                """,
                user.id
            )
            
            is_premium = False
            
            if user_data:
                if user_data['is_premium'] and user_data['premium_until']:
                    # Check if premium is still active
                    if user_data['premium_until'] > datetime.now():
                        is_premium = True
                    else:
                        # Premium expired, update database
                        await db.execute(
                            """
                            UPDATE users
                            SET is_premium = FALSE
                            WHERE telegram_id = $1
                            """,
                            user.id
                        )
                        logger.info(f"Premium expired for user {user.id}")
            
            # Add premium status to data
            data['is_premium'] = is_premium
            
        except Exception as e:
            logger.error(f"Error in subscription middleware: {e}")
            data['is_premium'] = False
        
        return await handler(event, data)
