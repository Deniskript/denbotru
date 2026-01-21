"""AI Analyzer service using Claude API."""

import logging
from typing import Optional
from anthropic import AsyncAnthropic

from app.config import settings

logger = logging.getLogger(__name__)


class AIAnalyzer:
    """AI-powered cryptocurrency analyzer using Claude."""
    
    def __init__(self):
        """Initialize AI analyzer."""
        self.client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        self.model = "claude-3-sonnet-20240229"
    
    async def analyze_crypto(self, symbol: str, market_data: dict) -> Optional[str]:
        """Analyze cryptocurrency using AI.
        
        Args:
            symbol: Cryptocurrency symbol
            market_data: Market data dictionary
            
        Returns:
            Analysis text or None if error
        """
        try:
            prompt = f"""
            Проанализируй криптовалюту {symbol} на основе следующих данных:
            
            Цена: ${market_data.get('usd', 'N/A')}
            Изменение за 24ч: {market_data.get('usd_24h_change', 'N/A')}%
            Капитализация: ${market_data.get('usd_market_cap', 'N/A')}
            
            Предоставь краткий анализ:
            1. Текущая ситуация
            2. Краткосрочный прогноз
            3. Рекомендации
            
            Ответ должен быть кратким (до 300 слов) и понятным для обычного пользователя.
            """
            
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            return response.content[0].text
            
        except Exception as e:
            logger.error(f"Error in AI analysis: {e}")
            return None
    
    async def get_market_insights(self) -> Optional[str]:
        """Get general market insights.
        
        Returns:
            Market insights text or None if error
        """
        try:
            prompt = """
            Предоставь краткий обзор текущей ситуации на криптовалютном рынке.
            Упомяни основные тренды и важные события.
            Ответ должен быть кратким (до 200 слов).
            """
            
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=512,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            return response.content[0].text
            
        except Exception as e:
            logger.error(f"Error getting market insights: {e}")
            return None


# Global instance
ai_analyzer = AIAnalyzer()
