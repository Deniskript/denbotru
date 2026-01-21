"""Claude AI analyzer implementation - now using OpenRouter."""

import logging
from typing import Dict, Any, Optional

from app.services.ai.base import AIAnalyzer
from app.services.ai.openrouter import openrouter_analyzer

logger = logging.getLogger(__name__)


class ClaudeAnalyzer(AIAnalyzer):
    """Claude AI-powered cryptocurrency analyzer via OpenRouter."""
    
    def __init__(self):
        """Initialize Claude analyzer."""
        self.analyzer = openrouter_analyzer
    
    async def analyze(self, symbol: str, market_data: Dict[str, Any], technical_data: Dict[str, Any] = None) -> Optional[str]:
        """Analyze cryptocurrency using Claude AI via OpenRouter.
        
        Args:
            symbol: Cryptocurrency symbol
            market_data: Market data dictionary
            technical_data: Technical analysis data
            
        Returns:
            Analysis text or None if error
        """
        return await self.analyzer.analyze(symbol, market_data, technical_data)
    
    async def get_market_insights(self) -> Optional[str]:
        """Get general market insights from Claude.
        
        Returns:
            Market insights text or None if error
        """
        return await self.analyzer.get_market_insights()


# Global instance
claude_analyzer = ClaudeAnalyzer()
