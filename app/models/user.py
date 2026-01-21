"""User model."""

from dataclasses import dataclass
from datetime import datetime, date
from typing import Optional


@dataclass
class User:
    """User model representing a Telegram user."""
    
    id: int
    telegram_id: int
    username: Optional[str]
    first_name: Optional[str]
    is_premium: bool = False
    premium_until: Optional[datetime] = None
    analyses_today: int = 0
    last_analysis_date: Optional[date] = None
    created_at: datetime = None
    updated_at: datetime = None
    
    @property
    def has_active_premium(self) -> bool:
        """Check if user has active premium subscription.
        
        Returns:
            True if premium is active
        """
        if not self.is_premium or not self.premium_until:
            return False
        return datetime.now() < self.premium_until
    
    @property
    def can_analyze(self, free_limit: int = 3) -> bool:
        """Check if user can perform analysis.
        
        Args:
            free_limit: Daily limit for free users
            
        Returns:
            True if user can analyze
        """
        # Premium users have unlimited analyses
        if self.has_active_premium:
            return True
        
        # Check if it's a new day
        today = date.today()
        if self.last_analysis_date != today:
            return True
        
        # Check daily limit
        return self.analyses_today < free_limit
    
    @property
    def remaining_analyses(self, free_limit: int = 3) -> int:
        """Get remaining analyses for today.
        
        Args:
            free_limit: Daily limit for free users
            
        Returns:
            Number of remaining analyses
        """
        if self.has_active_premium:
            return 999  # Unlimited
        
        today = date.today()
        if self.last_analysis_date != today:
            return free_limit
        
        return max(0, free_limit - self.analyses_today)
    
    def __str__(self) -> str:
        """String representation of user."""
        premium_status = "Premium" if self.has_active_premium else "Free"
        return f"User({self.telegram_id}, {self.username}, {premium_status})"
