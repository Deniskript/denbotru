"""Alert model."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from decimal import Decimal


@dataclass
class Alert:
    """Alert model for price alerts."""
    
    id: int
    user_id: int
    symbol: str
    alert_type: str  # 'price_above', 'price_below', 'percent_change'
    target_value: Optional[Decimal]
    is_active: bool = True
    created_at: datetime = None
    
    def check_trigger(self, current_price: float) -> bool:
        """Check if alert should be triggered.
        
        Args:
            current_price: Current price of the asset
            
        Returns:
            True if alert should trigger
        """
        if not self.is_active or not self.target_value:
            return False
        
        target = float(self.target_value)
        
        if self.alert_type == "price_above":
            return current_price >= target
        elif self.alert_type == "price_below":
            return current_price <= target
        
        return False
    
    def __str__(self) -> str:
        """String representation of alert."""
        status = "Active" if self.is_active else "Inactive"
        return f"Alert({self.symbol}, {self.alert_type}, {self.target_value}, {status})"
