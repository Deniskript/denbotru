"""Technical analysis service."""

import logging
from typing import List, Dict, Any, Optional
import numpy as np

logger = logging.getLogger(__name__)


class TechnicalAnalyzer:
    """Technical analysis calculator."""
    
    @staticmethod
    def calculate_rsi(prices: List[float], period: int = 14) -> Optional[float]:
        """Calculate RSI (Relative Strength Index).
        
        Args:
            prices: List of closing prices
            period: RSI period (default 14)
            
        Returns:
            RSI value or None
        """
        if len(prices) < period + 1:
            return None
        
        try:
            prices_array = np.array(prices)
            deltas = np.diff(prices_array)
            
            gains = np.where(deltas > 0, deltas, 0)
            losses = np.where(deltas < 0, -deltas, 0)
            
            avg_gain = np.mean(gains[-period:])
            avg_loss = np.mean(losses[-period:])
            
            if avg_loss == 0:
                return 100.0
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            return float(rsi)
        except Exception as e:
            logger.error(f"Error calculating RSI: {e}")
            return None
    
    @staticmethod
    def calculate_ma(prices: List[float], period: int) -> Optional[float]:
        """Calculate Moving Average.
        
        Args:
            prices: List of closing prices
            period: MA period
            
        Returns:
            MA value or None
        """
        if len(prices) < period:
            return None
        
        try:
            return float(np.mean(prices[-period:]))
        except Exception as e:
            logger.error(f"Error calculating MA: {e}")
            return None
    
    @staticmethod
    def calculate_support_resistance(prices: List[float], high_prices: List[float] = None, 
                                     low_prices: List[float] = None) -> Dict[str, List[float]]:
        """Calculate support and resistance levels.
        
        Args:
            prices: List of closing prices
            high_prices: List of high prices
            low_prices: List of low prices
            
        Returns:
            Dictionary with support and resistance levels
        """
        if len(prices) < 20:
            return {'support': [], 'resistance': []}
        
        try:
            prices_array = np.array(prices)
            
            # Simple approach: use recent highs/lows
            recent_prices = prices_array[-50:]
            
            resistance_levels = [
                float(np.percentile(recent_prices, 95)),
                float(np.percentile(recent_prices, 90)),
            ]
            
            support_levels = [
                float(np.percentile(recent_prices, 10)),
                float(np.percentile(recent_prices, 5)),
            ]
            
            return {
                'support': sorted(support_levels, reverse=True),
                'resistance': sorted(resistance_levels)
            }
        except Exception as e:
            logger.error(f"Error calculating support/resistance: {e}")
            return {'support': [], 'resistance': []}
    
    @staticmethod
    async def analyze(ohlcv_data: List[List]) -> Dict[str, Any]:
        """Perform full technical analysis.
        
        Args:
            ohlcv_data: OHLCV candlestick data
            
        Returns:
            Dictionary with technical indicators
        """
        if not ohlcv_data or len(ohlcv_data) < 20:
            return {}
        
        try:
            # Extract closing prices
            closes = [float(candle[4] if len(candle) > 4 else candle[1]) for candle in ohlcv_data]
            
            # Calculate indicators
            rsi = TechnicalAnalyzer.calculate_rsi(closes)
            ma_20 = TechnicalAnalyzer.calculate_ma(closes, 20)
            ma_50 = TechnicalAnalyzer.calculate_ma(closes, 50)
            ma_200 = TechnicalAnalyzer.calculate_ma(closes, 200)
            
            levels = TechnicalAnalyzer.calculate_support_resistance(closes)
            
            return {
                'rsi': rsi,
                'ma_20': ma_20,
                'ma_50': ma_50,
                'ma_200': ma_200,
                'support_levels': levels['support'],
                'resistance_levels': levels['resistance'],
                'current_price': closes[-1] if closes else None
            }
        except Exception as e:
            logger.error(f"Error in technical analysis: {e}")
            return {}


# Global instance
technical_analyzer = TechnicalAnalyzer()
