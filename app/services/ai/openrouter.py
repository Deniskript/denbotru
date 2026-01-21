"""
AI Analyzer через OpenRouter API
Поддерживает Claude, GPT и другие модели
"""

import aiohttp
import asyncio
import logging
import json
import traceback
from typing import Optional, Dict, Any

from app.core.config import settings
from app.core.redis import redis_client
from .base import AIAnalyzer
from .prompts import format_analysis_prompt, MARKET_INSIGHTS_PROMPT

logger = logging.getLogger(__name__)

# Timeout 30 секунд для AI запросов (OpenRouter может быть медленным)
AI_TIMEOUT = aiohttp.ClientTimeout(total=30)


class OpenRouterAnalyzer(AIAnalyzer):
    """AI анализатор через OpenRouter"""
    
    BASE_URL = "https://openrouter.ai/api/v1/chat/completions"
    
    def __init__(self):
        self.api_key = settings.openrouter_api_key
        self.model = settings.ai_model
    
    async def close(self):
        """Закрыть ресурсы (no-op, используем async with для каждого запроса)"""
        pass
    
    async def analyze(
        self, 
        symbol: str, 
        market_data: Dict[str, Any],
        technical_data: Optional[Dict] = None
    ) -> Optional[str]:
        """
        Выполнить AI анализ криптовалюты
        
        Args:
            symbol: Символ монеты (BTC, ETH)
            market_data: Рыночные данные
            technical_data: Технические индикаторы (опционально)
        
        Returns:
            Текст анализа от AI или None если ошибка
        """
        # Проверяем API key
        if not self.api_key:
            logger.warning(f"OpenRouter API key not configured, skipping AI analysis for {symbol}")
            return None
        
        # Проверяем кэш
        try:
            cache_key = f"ai_analysis:{symbol}:{hash(json.dumps(market_data, sort_keys=True, default=str))}"
            cached = await redis_client.get(cache_key)
            if cached:
                logger.info(f"AI analysis for {symbol} from cache")
                return cached
        except Exception:
            pass  # Redis не обязателен
        
        # Формируем промпт
        prompt = format_analysis_prompt(symbol, market_data, technical_data)
        
        try:
            # ВАЖНО: используем async with для auto-close session
            async with aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://crypto-ai-bot.com",
                    "X-Title": "Crypto AI Analyst Bot"
                },
                timeout=AI_TIMEOUT
            ) as session:
                payload = {
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Ты профессиональный крипто-аналитик. Анализируй данные и давай чёткие рекомендации на русском языке. Используй эмодзи для наглядности. Отвечай кратко - максимум 3-4 предложения."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "max_tokens": 500,
                    "temperature": 0.7,
                }
                
                async with session.post(self.BASE_URL, json=payload) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"OpenRouter API error {response.status}: {error_text[:200]}")
                        return None
                    
                    data = await response.json()
                    
                    if "choices" not in data or not data["choices"]:
                        logger.error(f"OpenRouter empty response: {data}")
                        return None
                    
                    analysis = data["choices"][0]["message"]["content"]
                    
                    # Кэшируем на 30 минут (игнорируем ошибки Redis)
                    try:
                        await redis_client.set(cache_key, analysis, expire=1800)
                    except Exception:
                        pass
                    
                    logger.info(f"AI analysis for {symbol} completed")
                    return analysis
        
        except asyncio.TimeoutError:
            logger.warning(f"AI analysis timeout for {symbol} (10s)")
            return None
        except Exception as e:
            # Полный traceback для диагностики
            logger.error(f"AI analysis error for {symbol}: {e}\n{traceback.format_exc()}")
            return None
    
    def _get_fallback_analysis(self, symbol: str, market_data: Dict) -> str:
        """Резервный анализ без AI"""
        price = market_data.get("price", 0) or market_data.get("current_price", 0)
        change = market_data.get("price_change_24h", 0)
        
        trend = "📈 растёт" if change > 0 else "📉 падает" if change < 0 else "➡️ без изменений"
        
        return f"""
🔍 **Анализ {symbol}** (без AI)

💰 Цена: ${price:,.2f}
📊 Изменение 24ч: {change:+.2f}%
📈 Тренд: {trend}

⚠️ AI анализ временно недоступен.
Данные актуальны, но без расширенной аналитики.

💡 Рекомендация: Дождитесь восстановления AI или проведите собственный анализ.
"""
    
    async def get_market_insights(self) -> Optional[str]:
        """Получить общий обзор рынка"""
        if not self.api_key:
            return None
        
        # Проверяем кэш
        try:
            cache_key = "ai_market_insights"
            cached = await redis_client.get(cache_key)
            if cached:
                return cached
        except Exception:
            pass
        
        try:
            async with aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=AI_TIMEOUT
            ) as session:
                payload = {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "Ты крипто-аналитик. Отвечай кратко и по делу на русском."},
                        {"role": "user", "content": MARKET_INSIGHTS_PROMPT}
                    ],
                    "max_tokens": 400,
                    "temperature": 0.7,
                }
                
                async with session.post(self.BASE_URL, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get("choices"):
                            summary = data["choices"][0]["message"]["content"]
                            try:
                                await redis_client.set(cache_key, summary, expire=3600)
                            except Exception:
                                pass
                            return summary
                    
        except asyncio.TimeoutError:
            logger.warning("Market insights timeout (10s)")
        except Exception as e:
            logger.error(f"Market insights error: {e}\n{traceback.format_exc()}")
        
        return None


# Глобальный экземпляр
openrouter_analyzer = OpenRouterAnalyzer()

# Алиасы для совместимости
claude_analyzer = openrouter_analyzer
ClaudeAnalyzer = OpenRouterAnalyzer
