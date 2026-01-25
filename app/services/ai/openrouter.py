"""
OpenRouter AI Client - ИСПРАВЛЕННАЯ ВЕРСИЯ
Дешёвая модель для AI reasoning
Использует httpx для лучшей совместимости
"""

import asyncio
import logging
import httpx
from typing import Optional, Dict, List
import os

logger = logging.getLogger(__name__)


class OpenRouterClient:
    """
    Клиент для OpenRouter API
    
    Использует дешёвые модели:
    - claude-3-haiku: ~$0.00025/1K tokens
    - llama-3: бесплатно/дёшево
    - mistral-7b: бесплатно/дёшево
    
    НЕ использует OpenAI модели (гео-блокировка)
    """
    
    API_URL = "https://openrouter.ai/api/v1/chat/completions"
    
    # Модели которые работают (по приоритету качество/цена)
    CHEAP_MODELS = [
        "anthropic/claude-3-5-haiku",         # Лучшее качество (новый)
        "anthropic/claude-3-haiku",           # Хорошее качество
        "meta-llama/llama-3.1-8b-instruct",   # Новый Llama
        "mistralai/mistral-7b-instruct",      # Fallback
    ]
    
    def __init__(self, api_key: str = None):
        # Пытаемся получить ключ из разных источников
        if api_key:
            self.api_key = api_key
        else:
            # Сначала из settings
            try:
                from app.core.config import settings
                self.api_key = settings.openrouter_api_key
            except Exception:
                self.api_key = None
            
            # Fallback на env
            if not self.api_key:
                self.api_key = os.getenv("OPENROUTER_API_KEY")
        
        self._client: Optional[httpx.AsyncClient] = None
        
        if not self.api_key:
            logger.warning("OpenRouter API key not set - AI reasoning disabled")
        else:
            logger.info(f"OpenRouter initialized with key: {self.api_key[:15]}...")
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Получить или создать httpx клиент"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client
    
    async def close(self):
        """Закрыть клиент"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
    
    async def complete(
        self,
        prompt: str,
        max_tokens: int = 150,
        temperature: float = 0.7,
        model: str = None,
        system_prompt: str = None
    ) -> Optional[str]:
        """
        Получить completion от AI
        
        Args:
            prompt: Текст запроса
            max_tokens: Максимум токенов в ответе
            temperature: Креативность (0-1)
            model: Модель (по умолчанию - самая дешёвая)
            system_prompt: Системный промпт
        
        Returns:
            Текст ответа или None при ошибке
        """
        if not self.api_key:
            return None
        
        # Выбираем модель
        model = model or self.CHEAP_MODELS[0]
        
        # Формируем messages
        messages = []
        
        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt
            })
        
        messages.append({
            "role": "user",
            "content": prompt
        })
        
        # Запрос
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://crypto-bot.app",
            "X-Title": "Crypto Trading Bot"
        }
        
        # Пробуем модели по очереди
        models_to_try = [model] if model else self.CHEAP_MODELS
        
        for try_model in models_to_try:
            payload["model"] = try_model
            
            try:
                client = await self._get_client()
                response = await client.post(
                self.API_URL,
                json=payload,
                headers=headers
                )
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Извлекаем текст
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "")
                        logger.info(f"OpenRouter response from {try_model}")
                        return content.strip()
                    
                    return None
                
                elif response.status_code == 429:
                    logger.warning("OpenRouter rate limit - waiting 5s")
                    await asyncio.sleep(5)
                    continue
                
                elif response.status_code == 403:
                    # Гео-блокировка или другая ошибка - пробуем следующую модель
                    logger.warning(f"Model {try_model} blocked (403) - trying next")
                    continue
                
                else:
                    error_text = response.text[:200]
                    logger.error(f"OpenRouter error {response.status_code}: {error_text}")
                    continue
                    
            except httpx.TimeoutException:
                logger.warning(f"OpenRouter timeout for model {try_model}")
                continue
            except Exception as e:
                logger.error(f"OpenRouter error: {e}")
                continue
        
        return None
    
    async def generate_signal_reasoning(
        self,
        symbol: str,
        direction: str,
        score: float,
        confidence: float,
        market_regime: str,
        consensus_type: str,
        strategy_votes: Dict[str, str],
        technical_summary: str = ""
    ) -> str:
        """
        Сгенерировать AI объяснение для сигнала
        """
        
        # Форматируем голоса
        votes_text = "\n".join([
            f"- {k.replace('Strategy', '')}: {v}"
            for k, v in strategy_votes.items()
        ])
        
        prompt = f"""Ты - крипто-аналитик. Объясни торговый сигнал кратко (2-3 предложения на русском).

Сигнал: {direction} {symbol}
Score: {score:+.0f}/100
Уверенность: {confidence:.0%}
Режим рынка: {market_regime}
Консенсус: {consensus_type}

Голоса стратегий:
{votes_text}

{f"Тех. анализ: {technical_summary}" if technical_summary else ""}

Напиши краткое объяснение почему этот сигнал имеет смысл. 2-3 предложения максимум."""

        try:
            response = await self.complete(
                prompt=prompt,
                max_tokens=150,
                temperature=0.7
            )
            
            if response:
                return response
            
        except Exception as e:
            logger.error(f"AI reasoning error: {e}")
        
        # Fallback
        return self._generate_fallback_reasoning(
            direction, symbol, consensus_type, market_regime
        )
    
    def _generate_fallback_reasoning(
        self,
        direction: str,
        symbol: str,
        consensus_type: str,
        market_regime: str
    ) -> str:
        """Fallback объяснение без AI"""
        
        consensus_text = {
            "strong_consensus": "сильный консенсус стратегий (4-5 из 5)",
            "moderate_consensus": "умеренный консенсус (3 из 5 стратегий)",
            "weak_consensus": "слабый консенсус (2 стратегии)",
            "conflict": "разрешённый конфликт стратегий"
        }.get(consensus_type, "анализ стратегий")
        
        regime_text = {
            "strong_uptrend": "сильного восходящего тренда",
            "uptrend": "восходящего тренда",
            "strong_downtrend": "сильного нисходящего тренда",
            "downtrend": "нисходящего тренда",
            "ranging": "бокового движения",
            "high_volatility": "высокой волатильности"
        }.get(market_regime, "текущего режима рынка")
        
        action = "покупку" if direction == "LONG" else "продажу"
        
        return f"Сигнал на {action} {symbol} на основе {consensus_text} в условиях {regime_text}."
    
    async def generate_trade_analysis(
        self,
        symbol: str,
        direction: str,
        entry_price: float,
        exit_price: float,
        pnl_percent: float,
        close_reason: str,
        duration_minutes: int
    ) -> str:
        """Сгенерировать анализ закрытой сделки"""
        
        result = "прибыльная" if pnl_percent > 0 else "убыточная"
        
        prompt = f"""Проанализируй закрытую сделку кратко (2 предложения на русском).

{direction} {symbol}
Вход: ${entry_price:,.2f}
Выход: ${exit_price:,.2f}
Результат: {pnl_percent:+.2f}% ({result})
Причина закрытия: {close_reason}
Длительность: {duration_minutes} минут

Напиши краткий вывод и рекомендацию."""

        try:
            response = await self.complete(
                prompt=prompt,
                max_tokens=100,
                temperature=0.7
            )
            
            if response:
                return response
                
        except Exception as e:
            logger.error(f"Trade analysis error: {e}")
        
        # Fallback
        if pnl_percent > 0:
            return f"Сделка закрыта в прибыль ({pnl_percent:+.2f}%). Стратегия сработала корректно."
        else:
            return f"Сделка закрыта с убытком ({pnl_percent:.2f}%). Рекомендуется пересмотреть точку входа."


# Глобальный instance (lazy initialization)
_openrouter_client: Optional[OpenRouterClient] = None


def get_openrouter_client() -> OpenRouterClient:
    """Получить глобальный клиент OpenRouter"""
    global _openrouter_client
    if _openrouter_client is None:
        _openrouter_client = OpenRouterClient()
    return _openrouter_client


# Для обратной совместимости
openrouter_client = property(lambda self: get_openrouter_client())


# Для совместимости со старым кодом
class OpenRouterAnalyzer:
    """Обёртка для совместимости"""
    
    def __init__(self):
        self._client = None
    
    @property
    def client(self) -> OpenRouterClient:
        if self._client is None:
            self._client = get_openrouter_client()
        return self._client
    
    async def analyze(self, *args, **kwargs):
        """Placeholder для старого API"""
        return None
    
    async def generate_reasoning(self, *args, **kwargs):
        return await self.client.generate_signal_reasoning(*args, **kwargs)


openrouter_analyzer = OpenRouterAnalyzer()
