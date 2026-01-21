"""Subscription model."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Subscription:
    """Subscription model."""
    
    id: int
    user_id: int
    plan: str
    price: float
    started_at: datetime
    expires_at: datetime
    is_active: bool = True
    payment_id: Optional[str] = None
    created_at: datetime = None
    
    @property
    def is_expired(self) -> bool:
        """Check if subscription is expired.
        
        Returns:
            True if expired
        """
        return datetime.now() > self.expires_at
    
    @property
    def days_remaining(self) -> int:
        """Get days remaining in subscription.
        
        Returns:
            Number of days remaining
        """
        if self.is_expired:
            return 0
        delta = self.expires_at - datetime.now()
        return delta.days
    
    @property
    def is_valid(self) -> bool:
        """Check if subscription is valid and active.
        
        Returns:
            True if valid
        """
        return self.is_active and not self.is_expired
    
    def __str__(self) -> str:
        """String representation of subscription."""
        status = "Active" if self.is_valid else "Inactive"
        return f"Subscription({self.plan}, {status}, expires: {self.expires_at.date()})"
