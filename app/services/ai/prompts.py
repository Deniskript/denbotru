"""AI prompts for cryptocurrency analysis."""

ANALYSIS_PROMPT = """Ты профессиональный крипто-аналитик. Анализируй данные и давай чёткие рекомендации.

ДАННЫЕ МОНЕТЫ {symbol}:
- Цена: ${price}
- Изменение 24h: {change_24h}%
- Объём 24h: ${volume}
- Рыночная капитализация: ${market_cap}
- RSI (14): {rsi}
{advanced_metrics}

ЗАДАЧА:
1. Оцени текущую ситуацию (бычий/медвежий/нейтральный)
2. Определи ключевые уровни поддержки и сопротивления
3. Проанализируй поведение китов (если есть данные: Funding + OI + ликвидации)
4. Дай прогноз на 24h и 7 дней
5. Рекомендация: ПОКУПАТЬ / ДЕРЖАТЬ / ПРОДАВАТЬ
6. Уровень уверенности: 1-10
7. Риски

ФОРМАТ ОТВЕТА:
Структурированный, с эмодзи, понятный новичку.
Не более 500 слов.
"""

MARKET_INSIGHTS_PROMPT = """Предоставь краткий обзор текущей ситуации на криптовалютном рынке.
Упомяни основные тренды и важные события.
Ответ должен быть кратким (до 200 слов) и с использованием эмодзи."""


def format_analysis_prompt(symbol: str, market_data: dict, technical_data: dict = None) -> str:
    """Format analysis prompt with market data.
    
    Args:
        symbol: Cryptocurrency symbol
        market_data: Market data dictionary
        technical_data: Technical analysis data (RSI, MA, etc.)
        
    Returns:
        Formatted prompt string
    """
    price = market_data.get('current_price') or market_data.get('price', 0)
    change_24h = market_data.get('price_change_24h') or market_data.get('change_24h', 0)
    volume = market_data.get('total_volume') or market_data.get('volume_24h', 0)
    market_cap = market_data.get('market_cap', 0)
    
    rsi = "N/A"
    if technical_data and 'rsi' in technical_data:
        rsi = f"{technical_data['rsi']:.2f}"
    
    # Advanced metrics for premium users
    advanced_metrics = ""
    if market_data.get('funding_rate') is not None:
        funding = market_data.get('funding_rate', 0)
        oi = market_data.get('open_interest', 0)
        advanced_metrics = f"""
- Funding Rate: {funding:.4f}%
- Open Interest: ${oi:,.0f}"""
    
    return ANALYSIS_PROMPT.format(
        symbol=symbol,
        price=f"{price:,.2f}" if price else "N/A",
        change_24h=f"{change_24h:+.2f}" if change_24h else "N/A",
        volume=f"{volume:,.0f}" if volume else "N/A",
        market_cap=f"{market_cap:,.0f}" if market_cap else "N/A",
        rsi=rsi,
        advanced_metrics=advanced_metrics
    )
