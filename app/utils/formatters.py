"""Message formatting utilities."""

from typing import Dict, Any, Optional
from datetime import datetime


def format_price(price: float) -> str:
    """Format price with appropriate decimal places.
    
    Args:
        price: Price value
        
    Returns:
        Formatted price string
    """
    if price >= 1000:
        return f"${price:,.2f}"
    elif price >= 1:
        return f"${price:.2f}"
    elif price >= 0.01:
        return f"${price:.4f}"
    else:
        return f"${price:.8f}"


def format_percent(value: float) -> str:
    """Format percentage change with color indicator.
    
    Args:
        value: Percentage value
        
    Returns:
        Formatted percentage string with emoji
    """
    emoji = "🟢" if value >= 0 else "🔴"
    sign = "+" if value >= 0 else ""
    return f"{emoji} {sign}{value:.2f}%"


def format_market_cap(value: float) -> str:
    """Format market cap in billions or millions.
    
    Args:
        value: Market cap value
        
    Returns:
        Formatted market cap string
    """
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    elif value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    else:
        return f"${value:,.0f}"


def format_volume(value: float) -> str:
    """Format trading volume.
    
    Args:
        value: Volume value
        
    Returns:
        Formatted volume string
    """
    return format_market_cap(value)


def format_analysis_message(symbol: str, market_data: Dict[str, Any], 
                           technical_data: Dict[str, Any] = None,
                           ai_analysis: str = None) -> str:
    """Format complete analysis message.
    
    Args:
        symbol: Cryptocurrency symbol
        market_data: Market data dictionary
        technical_data: Technical analysis data
        ai_analysis: AI analysis text
        
    Returns:
        Formatted message string
    """
    price = market_data.get('current_price') or market_data.get('price', 0)
    change_24h = market_data.get('price_change_24h') or market_data.get('change_24h', 0)
    volume = market_data.get('total_volume') or market_data.get('volume_24h', 0)
    market_cap = market_data.get('market_cap', 0)
    
    message = f"🔍 АНАЛИЗ {symbol}/USDT\n\n"
    message += f"💰 Цена: {format_price(price)}\n"
    message += f"📈 24h: {format_percent(change_24h)}\n"
    
    if market_data.get('price_change_7d'):
        message += f"📊 7d: {format_percent(market_data['price_change_7d'])}\n"
    
    message += f"\n📊 Объём 24h: {format_volume(volume)}\n"
    message += f"💎 Капитализация: {format_market_cap(market_cap)}\n"
    
    # Technical indicators
    if technical_data:
        message += "\n📉 ТЕХНИЧЕСКИЙ АНАЛИЗ:\n"
        
        if technical_data.get('rsi'):
            rsi = technical_data['rsi']
            rsi_status = "перекуплен" if rsi > 70 else "перепродан" if rsi < 30 else "нейтрально"
            message += f"├ RSI (14): {rsi:.1f} ({rsi_status})\n"
        
        if technical_data.get('ma_200'):
            ma200 = technical_data['ma_200']
            trend = "бычий" if price > ma200 else "медвежий"
            message += f"├ MA 200: {format_price(ma200)} ({trend} тренд)\n"
        
        # Support/Resistance levels
        if technical_data.get('support_levels') or technical_data.get('resistance_levels'):
            message += "\n🎯 УРОВНИ:\n"
            
            if technical_data.get('resistance_levels'):
                resistance = technical_data['resistance_levels']
                message += f"├ Сопротивление: {' | '.join(format_price(r) for r in resistance[:2])}\n"
            
            if technical_data.get('support_levels'):
                support = technical_data['support_levels']
                message += f"└ Поддержка: {' | '.join(format_price(s) for s in support[:2])}\n"
    
    # Advanced metrics (for premium)
    if market_data.get('funding_rate') is not None:
        message += "\n🐋 ДАННЫЕ ФЬЮЧЕРСОВ:\n"
        funding = market_data['funding_rate'] * 100
        message += f"├ Funding Rate: {funding:+.4f}%\n"
        
        if market_data.get('open_interest'):
            oi = market_data['open_interest']
            message += f"└ Open Interest: ${oi:,.0f}\n"
    
    # AI Analysis
    if ai_analysis:
        message += f"\n🤖 AI ПРОГНОЗ:\n{ai_analysis}\n"
    
    message += f"\n⏱ Обновлено: {datetime.now().strftime('%H:%M:%S UTC')}"
    
    return message


def format_top_coins_message(coins_data: list) -> str:
    """Format message for top coins overview.
    
    Args:
        coins_data: List of coin data dictionaries
        
    Returns:
        Formatted message string
    """
    message = "📊 ТОП-10 КРИПТОВАЛЮТ\n\n"
    
    for i, coin_data in enumerate(coins_data, 1):
        symbol = coin_data.get('symbol', 'N/A')
        price = coin_data.get('price', 0)
        change = coin_data.get('change_24h', 0)
        
        message += f"{i}. {symbol}: {format_price(price)} {format_percent(change)}\n"
    
    message += f"\n⏱ {datetime.now().strftime('%H:%M:%S UTC')}"
    
    return message


def format_aggregated_analysis(analysis, ai_summary: str = "") -> str:
    """Форматирование результата модульного анализа (УЛУЧШЕННОЕ)"""
    
    # Заголовок
    text = f"🔍 **АНАЛИЗ {analysis.symbol}**\n"
    text += f"{'═' * 32}\n\n"
    
    # Score и рекомендация
    score_bar = _create_score_bar(analysis.score)
    text += f"📊 **Score:** {analysis.score:+.0f}/100 {score_bar}\n"
    text += f"💡 **Рекомендация:** {analysis.recommendation}\n"
    text += f"🎯 **Уверенность:** {analysis.confidence:.0%}\n"
    text += f"⚠️ **Риск:** {_format_risk(analysis.risk_level)}\n\n"
    
    # Счётчик сигналов
    text += f"📈 **Сигналы:** {analysis.bullish_count}🟢 | {analysis.bearish_count}🔴 | {analysis.neutral_count}⚪\n\n"
    
    # Разбивка по модулям
    text += "📋 **ДЕТАЛИ ПО МОДУЛЯМ:**\n"
    text += "─" * 32 + "\n"
    
    module_names = {
        "technical": "📊 Technical",
        "market_data": "💹 Market Data",
        "whale": "🐋 Whale Activity",
        "news": "📰 News",
        "sentiment": "😱 Sentiment"
    }
    
    for name, data in analysis.breakdown.items():
        if data.get("signal_type") == "error":
            text += f"❌ {module_names.get(name, name)}: Ошибка\n"
            continue
        
        display_name = module_names.get(name, name)
        signal = data.get("signal_type", "neutral")
        emoji = "🟢" if signal == "bullish" else "🔴" if signal == "bearish" else "⚪"
        confidence = data.get("confidence", 0)
        reason = data.get("reason", "")
        
        # Ограничиваем длину reason
        if len(reason) > 100:
            reason = reason[:97] + "..."
        
        text += f"\n{emoji} **{display_name}** ({confidence:.0%})\n"
        text += f"└ {reason}\n"
        
        # Добавляем ключевые данные модуля
        module_data = data.get("data", {})
        if name == "technical" and module_data:
            rsi = module_data.get("rsi_14", 0)
            trend = module_data.get("overall_trend", "")
            if rsi:
                text += f"   RSI: {rsi:.0f} | Тренд: {trend}\n"
        
        elif name == "market_data" and module_data:
            funding = module_data.get("funding_rate", 0)
            long_ratio = module_data.get("long_ratio", 50)
            if funding:
                text += f"   Funding: {funding:.4f}% | Long: {long_ratio:.0f}%\n"
        
        elif name == "whale" and module_data:
            net_flow = module_data.get("net_flow", 0)
            sentiment = module_data.get("whale_sentiment", "")
            if net_flow:
                text += f"   Net Flow: ${net_flow:+.1f}M | {sentiment}\n"
        
        elif name == "sentiment" and module_data:
            fg = module_data.get("fear_greed", 50)
            classification = module_data.get("classification", "")
            text += f"   Fear & Greed: {fg} ({classification})\n"
    
    # AI резюме
    if ai_summary:
        text += f"\n{'═' * 32}\n"
        text += f"🤖 **AI АНАЛИЗ:**\n\n{ai_summary[:800]}\n"
    
    # Самые сильные сигналы
    if analysis.strongest_bullish or analysis.strongest_bearish:
        text += f"\n{'─' * 32}\n"
        text += "🔑 **Ключевые факторы:**\n"
        if analysis.strongest_bullish:
            text += f"🟢 {analysis.strongest_bullish[:60]}\n"
        if analysis.strongest_bearish:
            text += f"🔴 {analysis.strongest_bearish[:60]}\n"
    
    # Таймстамп
    text += f"\n⏱ {datetime.now().strftime('%d.%m.%Y %H:%M UTC')}"
    
    return text


def _create_score_bar(score: float) -> str:
    """Создать визуальную шкалу score"""
    normalized = (score + 100) / 200  # 0 to 1
    filled = int(normalized * 10)
    
    bar = "▓" * filled + "░" * (10 - filled)
    return f"[{bar}]"


def _format_risk(risk_level: str) -> str:
    """Форматировать уровень риска"""
    if risk_level == "low":
        return "🟢 Низкий"
    elif risk_level == "high":
        return "🔴 Высокий"
    else:
        return "🟡 Средний"
