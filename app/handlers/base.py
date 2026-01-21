"""Base handler class."""

from aiogram import Router
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class BaseHandler:
    """Base class for all handlers."""
    
    def __init__(self):
        """Initialize base handler."""
        self.router = Router()
        self.setup_handlers()
    
    def setup_handlers(self):
        """Setup handler routes. Override in subclasses."""
        pass
    
    def get_router(self) -> Router:
        """Get router instance.
        
        Returns:
            Router instance
        """
        return self.router
