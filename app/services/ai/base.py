"""Base abstract class for AI analyzers."""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class AIAnalyzer(ABC):
    """Abstract base class for AI analysis."""
    
    @abstractmethod
    async def analyze(self, symbol: str, market_data: Dict[str, Any]) -> Optional[str]:
        """Analyze cryptocurrency data and generate insights.
        
        Args:
            symbol: Cryptocurrency symbol
            market_data: Market data dictionary
            
        Returns:
            Analysis text or None
        """
        pass
    
    @abstractmethod
    async def get_market_insights(self) -> Optional[str]:
        """Get general market insights.
        
        Returns:
            Market insights text or None
        """
        pass
