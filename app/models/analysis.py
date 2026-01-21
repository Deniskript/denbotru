"""Analysis model."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Analysis:
    """Analysis model representing a crypto analysis."""
    
    id: int
    user_id: int
    symbol: str
    result: Optional[str]
    created_at: datetime = None
    
    @property
    def age_minutes(self) -> int:
        """Get age of analysis in minutes.
        
        Returns:
            Age in minutes
        """
        if not self.created_at:
            return 0
        delta = datetime.now() - self.created_at
        return int(delta.total_seconds() / 60)
    
    @property
    def is_fresh(self, threshold_minutes: int = 30) -> bool:
        """Check if analysis is fresh.
        
        Args:
            threshold_minutes: Freshness threshold
            
        Returns:
            True if analysis is fresh
        """
        return self.age_minutes < threshold_minutes
    
    def __str__(self) -> str:
        """String representation of analysis."""
        return f"Analysis({self.symbol}, user: {self.user_id}, {self.created_at})"
