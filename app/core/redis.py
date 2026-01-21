"""Redis client module for caching."""

import redis.asyncio as redis
from typing import Optional, Any
import json
import logging

from app.core.config import settings
from app.core.constants import CACHE_TTL_SECONDS

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis client for caching and session management."""
    
    def __init__(self):
        """Initialize Redis client."""
        self.client: Optional[redis.Redis] = None
    
    async def connect(self):
        """Connect to Redis (graceful - не падает при ошибке)."""
        try:
            self.client = redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True
            )
            
            # Test connection
            await self.client.ping()
            logger.info("✅ Successfully connected to Redis")
            
        except Exception as e:
            # НЕ бросаем исключение - работаем без кэша
            logger.warning(f"⚠️ Redis connection failed: {e}. Running without cache.")
            self.client = None
    
    async def disconnect(self):
        """Close Redis connection."""
        if self.client:
            await self.client.close()
            logger.info("Redis connection closed")
    
    async def get(self, key: str) -> Optional[str]:
        """Get value by key.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None
        """
        if not self.client:
            logger.warning(f"Redis client not connected, skipping GET for key {key}")
            return None
        try:
            return await self.client.get(key)
        except Exception as e:
            logger.error(f"Redis GET error for key {key}: {e}")
            return None
    
    async def set(self, key: str, value: str, expire: int = CACHE_TTL_SECONDS):
        """Set value with expiration time in seconds.
        
        Args:
            key: Cache key
            value: Value to cache
            expire: Expiration time in seconds
        """
        if not self.client:
            logger.warning(f"Redis client not connected, skipping SET for key {key}")
            return
        try:
            await self.client.set(key, value, ex=expire)
        except Exception as e:
            logger.error(f"Redis SET error for key {key}: {e}")
    
    async def get_json(self, key: str) -> Optional[Any]:
        """Get JSON value by key.
        
        Args:
            key: Cache key
            
        Returns:
            Parsed JSON or None
        """
        if not self.client:
            return None
        value = await self.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error for key {key}: {e}")
                return None
        return None
    
    async def set_json(self, key: str, value: Any, expire: int = CACHE_TTL_SECONDS):
        """Set JSON value with expiration.
        
        Args:
            key: Cache key
            value: Value to cache (will be JSON encoded)
            expire: Expiration time in seconds
        """
        if not self.client:
            return
        try:
            json_value = json.dumps(value)
            await self.set(key, json_value, expire)
        except (TypeError, ValueError) as e:
            logger.error(f"JSON encode error for key {key}: {e}")
    
    async def delete(self, key: str):
        """Delete key.
        
        Args:
            key: Cache key to delete
        """
        try:
            await self.client.delete(key)
        except Exception as e:
            logger.error(f"Redis DELETE error for key {key}: {e}")
    
    async def exists(self, key: str) -> bool:
        """Check if key exists.
        
        Args:
            key: Cache key
            
        Returns:
            True if key exists
        """
        try:
            return await self.client.exists(key) > 0
        except Exception as e:
            logger.error(f"Redis EXISTS error for key {key}: {e}")
            return False
    
    async def incr(self, key: str) -> int:
        """Increment key value.
        
        Args:
            key: Cache key
            
        Returns:
            New value after increment
        """
        try:
            return await self.client.incr(key)
        except Exception as e:
            logger.error(f"Redis INCR error for key {key}: {e}")
            return 0
    
    async def expire(self, key: str, seconds: int):
        """Set expiration time for key.
        
        Args:
            key: Cache key
            seconds: Expiration time in seconds
        """
        try:
            await self.client.expire(key, seconds)
        except Exception as e:
            logger.error(f"Redis EXPIRE error for key {key}: {e}")


# Global Redis client instance
redis_client = RedisClient()
