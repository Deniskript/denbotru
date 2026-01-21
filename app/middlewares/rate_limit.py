"""Rate limiting middleware."""

from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
import logging

from app.core.redis import redis_client
from app.core.constants import RATE_LIMIT_WINDOW_SECONDS, RATE_LIMIT_MAX_REQUESTS

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseMiddleware):
    """Middleware to limit request rate."""
    
    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: Dict[str, Any]
    ) -> Any:
        """Check rate limit before processing.
        
        Args:
            handler: Next handler
            event: Event (Message or CallbackQuery)
            data: Handler data
            
        Returns:
            Handler result or None if rate limited
        """
        user = event.from_user
        
        if not user:
            return await handler(event, data)
        
        # Rate limit key
        key = f"rate_limit:{user.id}"
        
        try:
            # Get current count
            count = await redis_client.get(key)
            
            if count is None:
                # First request in window
                await redis_client.set(key, "1", RATE_LIMIT_WINDOW_SECONDS)
            else:
                count_int = int(count)
                
                if count_int >= RATE_LIMIT_MAX_REQUESTS:
                    # Rate limit exceeded
                    logger.warning(f"Rate limit exceeded for user {user.id}")
                    
                    if isinstance(event, Message):
                        await event.answer(
                            "⚠️ Слишком много запросов. Подождите немного."
                        )
                    elif isinstance(event, CallbackQuery):
                        await event.answer(
                            "⚠️ Слишком много запросов",
                            show_alert=True
                        )
                    
                    return None
                
                # Increment counter
                await redis_client.incr(key)
        
        except Exception as e:
            logger.error(f"Error in rate limit middleware: {e}")
            # Continue on error
        
        return await handler(event, data)
