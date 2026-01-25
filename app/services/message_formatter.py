"""
Message Formatter
Форматирование сообщений для Telegram (Template + AI Hybrid)
"""

import logging
from datetime import datetime
from typing import Dict, Optional, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SignalMessage:
    """Данные для сообщения о сигнале"""
    symbol: str
    direction: str  # LONG/SHORT
    current_price: float
    entry_range: tuple  # (min, max)
    take_profit: float
    stop_loss: float
    
    # Brain data
    confidence: float
    score: float
    market_regime: str
    consensus_type: str
    strategy_votes: Dict[str, str]
    
    # Optional AI reasoning
    reasoning: str = ""
    historical_winrate: float = 0.0


@dataclass
class TradeOpenMessage:
    """Данные для сообщения об открытии сделки"""
    symbol: str
    direction: str
    entry_price: float
    position_size: float
    position_size_percent: float
    take_profit: float
    stop_loss: float
    
    strategy_name: str
    confidence: float
    reasoning: str = ""


@dataclass
class TradeCloseMessage:
    """Данные для сообщения о закрытии сделки"""
    symbol: str
    direction: str
    entry_price: float
    exit_price: float
    pnl: float
    pnl_percent: float
    is_winner: bool
    
    close_reason: str  # tp, sl, manual, trailing
    duration_minutes: int
    
    # Daily stats
    daily_trades: int
    daily_wins: int
    daily_losses: int
    daily_pnl: float
    
    reasoning: str = ""


class MessageFormatter:
    """
    Форматировщик сообщений
    
    Использует:
    1. Templates для основной структуры (бесплатно)
    2. AI (Claude-3-Haiku) для reasoning (дёшево)
    """
    
    # ==================== SIGNAL TEMPLATES ====================
    
    SIGNAL_TEMPLATE = """
{direction_emoji} <b>СИГНАЛ: {direction} {symbol}</b>

⏰ <b>Время:</b> {timestamp}
💰 <b>Текущая цена:</b> ${current_price:,.2f}

📊 <b>Диапазон входа:</b> ${entry_min:,.2f} - ${entry_max:,.2f}
🎯 <b>Take Profit:</b> ${take_profit:,.2f} ({tp_percent:+.1f}%)
🛑 <b>Stop Loss:</b> ${stop_loss:,.2f} ({sl_percent:+.1f}%)

📈 <b>Голоса стратегий:</b>
{strategy_votes}

🎯 <b>Консенсус:</b> {consensus_label}
📊 <b>Режим рынка:</b> {market_regime}
💪 <b>Уверенность:</b> {confidence:.0%}
📈 <b>Ист. успешность:</b> {winrate:.0%}

💡 <b>Анализ:</b>
{reasoning}
"""

    SIGNAL_SHORT_TEMPLATE = """
{direction_emoji} <b>{direction} {symbol}</b> @ ${current_price:,.2f}

📊 Вход: ${entry_min:,.2f}-${entry_max:,.2f}
🎯 TP: ${take_profit:,.2f} ({tp_percent:+.1f}%)
🛑 SL: ${stop_loss:,.2f} ({sl_percent:+.1f}%)

{consensus_emoji} {consensus_label} | 💪 {confidence:.0%}
"""

    # ==================== TRADE TEMPLATES ====================
    
    TRADE_OPEN_TEMPLATE = """
{direction_emoji} <b>ОТКРЫТА ПОЗИЦИЯ: {direction} {symbol}</b>

⏰ {timestamp}
💰 <b>Цена входа:</b> ${entry_price:,.2f}
📊 <b>Размер:</b> ${position_size:,.2f} ({position_percent:.1f}% депозита)

🎯 <b>TP:</b> ${take_profit:,.2f} | 🛑 <b>SL:</b> ${stop_loss:,.2f}
📈 <b>Стратегия:</b> {strategy_name}
💪 <b>Уверенность:</b> {confidence:.0%}

💡 {reasoning}
"""

    TRADE_CLOSE_WIN_TEMPLATE = """
🎉 <b>ЗАКРЫТА ПОЗИЦИЯ: {direction} {symbol}</b>

⏰ <b>Открыта:</b> {open_time}
⏰ <b>Закрыта:</b> {close_time}
⏱️ <b>Длительность:</b> {duration}

💰 <b>Вход:</b> ${entry_price:,.2f}
💰 <b>Выход:</b> ${exit_price:,.2f}

✅ <b>ПРИБЫЛЬ:</b> +${pnl:,.2f} ({pnl_percent:+.2f}%)
📊 <b>Причина:</b> {close_reason}

📈 <b>Статистика сегодня:</b>
Сделок: {daily_trades} | ✅ {daily_wins} | ❌ {daily_losses} | PnL: ${daily_pnl:+,.2f}

💡 {reasoning}
"""

    TRADE_CLOSE_LOSS_TEMPLATE = """
❌ <b>ЗАКРЫТА ПОЗИЦИЯ: {direction} {symbol}</b>

⏰ <b>Открыта:</b> {open_time}
⏰ <b>Закрыта:</b> {close_time}
⏱️ <b>Длительность:</b> {duration}

💰 <b>Вход:</b> ${entry_price:,.2f}
💰 <b>Выход:</b> ${exit_price:,.2f}

❌ <b>УБЫТОК:</b> -${pnl_abs:,.2f} ({pnl_percent:+.2f}%)
📊 <b>Причина:</b> {close_reason}

📈 <b>Статистика сегодня:</b>
Сделок: {daily_trades} | ✅ {daily_wins} | ❌ {daily_losses} | PnL: ${daily_pnl:+,.2f}

💡 {reasoning}
"""

    # ==================== AI PROMPTS ====================
    
    SIGNAL_REASONING_PROMPT = """Ты - крипто-аналитик. Объясни торговый сигнал кратко (2-3 предложения).

Сигнал: {direction} {symbol}
Цена: ${price}
Режим рынка: {regime}
Консенсус: {consensus} ({votes_for}/5 стратегий)
Уверенность: {confidence}%

Ключевые факторы:
{factors}

Напиши краткое объяснение на русском языке, почему этот сигнал имеет смысл.
Максимум 2-3 предложения. Без заголовков."""

    TRADE_CLOSE_REASONING_PROMPT = """Ты - крипто-аналитик. Объясни результат сделки кратко (2 предложения).

Сделка: {direction} {symbol}
Результат: {result} ({pnl_percent}%)
Причина закрытия: {reason}
Длительность: {duration}
Режим рынка при входе: {regime}

Напиши краткий анализ на русском: почему сделка завершилась так и что можно улучшить.
Максимум 2 предложения."""

    def __init__(self, use_ai_reasoning: bool = True):
        self.use_ai_reasoning = use_ai_reasoning
        self.ai_client = None
    
    async def _get_ai_client(self):
        """Получить AI клиент (Haiku - дешёвая модель)"""
        if not self.ai_client:
            try:
                from app.services.ai.openrouter import OpenRouterClient
                self.ai_client = OpenRouterClient()
            except Exception as e:
                logger.error(f"Failed to init AI client: {e}")
                return None
        return self.ai_client
    
    # ==================== SIGNAL FORMATTING ====================
    
    async def format_signal(
        self, 
        data: SignalMessage,
        short_format: bool = False
    ) -> str:
        """Форматировать сообщение о сигнале"""
        
        # ===== ИСПРАВЛЕНИЕ: Очистка direction от префиксов =====
        direction = data.direction
        if hasattr(direction, 'value'):
            direction = direction.value
        direction = str(direction).replace("Direction.", "").replace("SignalDirection.", "")
        
        # Direction emoji
        direction_emoji = "🟢" if direction == "LONG" else "🔴"
        
        # Calculate percentages
        tp_percent = ((data.take_profit - data.current_price) / data.current_price) * 100
        sl_percent = ((data.stop_loss - data.current_price) / data.current_price) * 100
        
        if direction == "SHORT":
            tp_percent = -tp_percent
            sl_percent = -sl_percent
        
        # Format strategy votes
        strategy_votes_str = self._format_strategy_votes(data.strategy_votes)
        
        # Consensus label
        consensus_labels = {
            "strong_consensus": "СИЛЬНЫЙ (4-5/5)",
            "moderate_consensus": "УМЕРЕННЫЙ (3/5)",
            "weak_consensus": "СЛАБЫЙ (2/5)",
            "conflict": "КОНФЛИКТ ⚠️",
            "no_signal": "НЕТ"
        }
        consensus_label = consensus_labels.get(data.consensus_type, data.consensus_type)
        
        consensus_emoji = "🟢" if "strong" in data.consensus_type else (
            "🟡" if "moderate" in data.consensus_type else "🔴"
        )
        
        # Get AI reasoning if enabled
        reasoning = data.reasoning
        if self.use_ai_reasoning and not reasoning:
            reasoning = await self._generate_signal_reasoning(data)
        
        if not reasoning:
            reasoning = "Сигнал на основе консенсуса стратегий."
        
        # Format template
        if short_format:
            template = self.SIGNAL_SHORT_TEMPLATE
        else:
            template = self.SIGNAL_TEMPLATE
        
        return template.format(
            direction_emoji=direction_emoji,
            direction=direction,  # Очищенный direction
            symbol=data.symbol,
            timestamp=datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            current_price=data.current_price,
            entry_min=data.entry_range[0],
            entry_max=data.entry_range[1],
            take_profit=data.take_profit,
            stop_loss=data.stop_loss,
            tp_percent=tp_percent,
            sl_percent=sl_percent,
            strategy_votes=strategy_votes_str,
            consensus_label=consensus_label,
            consensus_emoji=consensus_emoji,
            market_regime=data.market_regime.upper(),
            confidence=data.confidence,
            winrate=data.historical_winrate,
            reasoning=reasoning
        ).strip()
    
    def _format_strategy_votes(self, votes: Dict[str, str]) -> str:
        """Форматировать голоса стратегий"""
        lines = []
        
        strategy_names = {
            "ScalpingStrategy": "Scalping",
            "SwingStrategy": "Swing",
            "HoldStrategy": "Hold",
            "SmartMoneyStrategy": "SMC",
            "DivergenceStrategy": "Divergence"
        }
        
        for strategy, vote_direction in votes.items():
            name = strategy_names.get(strategy, strategy.replace("Strategy", ""))
            
            # Очистка direction от префиксов
            direction = str(vote_direction)
            if hasattr(vote_direction, 'value'):
                direction = vote_direction.value
            direction = direction.replace("Direction.", "").replace("SignalDirection.", "")
            
            if direction == "LONG":
                emoji = "✅"
                text = "LONG"
            elif direction == "SHORT":
                emoji = "🔻"
                text = "SHORT"
            else:
                emoji = "⚪"
                text = "NEUTRAL"
            
            lines.append(f"  • {name}: {text} {emoji}")
        
        return "\n".join(lines)
    
    async def _generate_signal_reasoning(self, data: SignalMessage) -> str:
        """Генерировать AI reasoning для сигнала"""
        
        try:
            ai_client = await self._get_ai_client()
            if not ai_client:
                return ""
            
            # Count votes
            votes_for = sum(1 for v in data.strategy_votes.values() if v == data.direction)
            
            # Format factors
            factors = []
            for strategy, direction in data.strategy_votes.items():
                if direction == data.direction:
                    factors.append(f"- {strategy.replace('Strategy', '')} подтверждает {direction}")
            
            prompt = self.SIGNAL_REASONING_PROMPT.format(
                direction=data.direction,
                symbol=data.symbol,
                price=f"{data.current_price:,.2f}",
                regime=data.market_regime,
                consensus=data.consensus_type,
                votes_for=votes_for,
                confidence=int(data.confidence * 100),
                factors="\n".join(factors) or "Консенсус стратегий"
            )
            
            response = await ai_client.complete(
                prompt=prompt,
                max_tokens=150,
                temperature=0.7,
                model="anthropic/claude-3-haiku"
            )
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"AI reasoning error: {e}")
            return ""
    
    # ==================== TRADE OPEN FORMATTING ====================
    
    async def format_trade_open(self, data: TradeOpenMessage) -> str:
        """Форматировать сообщение об открытии сделки"""
        
        direction_emoji = "🟢" if data.direction == "LONG" else "🔴"
        
        reasoning = data.reasoning
        if not reasoning:
            reasoning = f"Открыто на основе {data.strategy_name} с уверенностью {data.confidence:.0%}."
        
        return self.TRADE_OPEN_TEMPLATE.format(
            direction_emoji=direction_emoji,
            direction=data.direction,
            symbol=data.symbol,
            timestamp=datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            entry_price=data.entry_price,
            position_size=data.position_size,
            position_percent=data.position_size_percent,
            take_profit=data.take_profit,
            stop_loss=data.stop_loss,
            strategy_name=data.strategy_name,
            confidence=data.confidence,
            reasoning=reasoning
        ).strip()
    
    # ==================== TRADE CLOSE FORMATTING ====================
    
    async def format_trade_close(self, data: TradeCloseMessage) -> str:
        """Форматировать сообщение о закрытии сделки"""
        
        # Duration formatting
        hours = data.duration_minutes // 60
        minutes = data.duration_minutes % 60
        if hours > 0:
            duration = f"{hours}ч {minutes}м"
        else:
            duration = f"{minutes}м"
        
        # Close reason label
        reason_labels = {
            "tp": "Take Profit 🎯",
            "sl": "Stop Loss 🛑",
            "manual": "Ручное закрытие",
            "trailing": "Trailing Stop"
        }
        close_reason = reason_labels.get(data.close_reason, data.close_reason)
        
        # Get AI reasoning if enabled
        reasoning = data.reasoning
        if self.use_ai_reasoning and not reasoning:
            reasoning = await self._generate_close_reasoning(data)
        
        if not reasoning:
            if data.is_winner:
                reasoning = "Сделка закрыта в прибыль согласно плану."
            else:
                reasoning = "Сделка закрыта по стопу. Рынок пошёл против позиции."
        
        # Choose template
        if data.is_winner:
            template = self.TRADE_CLOSE_WIN_TEMPLATE
            pnl_value = data.pnl
        else:
            template = self.TRADE_CLOSE_LOSS_TEMPLATE
            pnl_value = abs(data.pnl)
        
        return template.format(
            direction=data.direction,
            symbol=data.symbol,
            open_time="-",
            close_time=datetime.utcnow().strftime("%H:%M UTC"),
            duration=duration,
            entry_price=data.entry_price,
            exit_price=data.exit_price,
            pnl=pnl_value,
            pnl_abs=abs(data.pnl),
            pnl_percent=data.pnl_percent,
            close_reason=close_reason,
            daily_trades=data.daily_trades,
            daily_wins=data.daily_wins,
            daily_losses=data.daily_losses,
            daily_pnl=data.daily_pnl,
            reasoning=reasoning
        ).strip()
    
    async def _generate_close_reasoning(self, data: TradeCloseMessage) -> str:
        """Генерировать AI reasoning для закрытия"""
        
        try:
            ai_client = await self._get_ai_client()
            if not ai_client:
                return ""
            
            result = "ПРИБЫЛЬ" if data.is_winner else "УБЫТОК"
            
            prompt = self.TRADE_CLOSE_REASONING_PROMPT.format(
                direction=data.direction,
                symbol=data.symbol,
                result=result,
                pnl_percent=f"{data.pnl_percent:+.2f}%",
                reason=data.close_reason,
                duration=f"{data.duration_minutes} минут",
                regime="N/A"
            )
            
            response = await ai_client.complete(
                prompt=prompt,
                max_tokens=100,
                temperature=0.7,
                model="anthropic/claude-3-haiku"
            )
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"AI close reasoning error: {e}")
            return ""
    
    # ==================== DAILY SUMMARY ====================
    
    async def format_daily_summary(
        self,
        total_trades: int,
        wins: int,
        losses: int,
        total_pnl: float,
        best_trade: Dict,
        worst_trade: Dict
    ) -> str:
        """Форматировать дневную сводку"""
        
        win_rate = wins / total_trades if total_trades > 0 else 0
        
        pnl_emoji = "📈" if total_pnl >= 0 else "📉"
        result_emoji = "✅" if total_pnl >= 0 else "❌"
        
        return f"""
📊 <b>ДНЕВНАЯ СВОДКА</b>

{pnl_emoji} <b>Общий PnL:</b> {result_emoji} ${total_pnl:+,.2f}

📈 <b>Сделок:</b> {total_trades}
✅ <b>Прибыльных:</b> {wins}
❌ <b>Убыточных:</b> {losses}
🎯 <b>Win Rate:</b> {win_rate:.1%}

⭐ <b>Лучшая:</b> {best_trade.get('symbol', 'N/A')} {best_trade.get('pnl', 0):+.2f}%
💔 <b>Худшая:</b> {worst_trade.get('symbol', 'N/A')} {worst_trade.get('pnl', 0):+.2f}%
""".strip()


# Глобальный instance
message_formatter = MessageFormatter(use_ai_reasoning=True)
