"""
Trading Notifier - ОБНОВЛЁННЫЙ
Отправка уведомлений + интеграция со Status Tracker
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Any
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class NotifierConfig:
    """Конфигурация уведомлений"""
    signals_enabled: bool = False
    auto_trading_enabled: bool = False
    
    # Фильтры для сигналов (снижены для совместимости с SCALPING режимом)
    min_confidence: float = 0.4
    min_score: int = 25
    symbols: List[str] = field(default_factory=lambda: ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "LINK", "ADA", "AVAX"])
    
    # Режим сообщений
    short_messages: bool = False
    ai_reasoning: bool = True
    
    # Промежуточные статусы
    show_intermediate_status: bool = True


class TradingNotifier:
    """
    Отправщик торговых уведомлений
    
    ОБНОВЛЕНО: Интеграция со Status Tracker для промежуточных статусов
    """
    
    def __init__(self, bot: Any):
        self.bot = bot
        self.formatter = None
        
        # Инициализируем Status Tracker
        from app.trading.status_tracker import init_status_tracker
        init_status_tracker(bot)
        
        # Конфигурации по пользователям
        self._user_configs: Dict[int, NotifierConfig] = {}
        
        # Активные подписки
        self._active_users: Dict[int, NotifierConfig] = {}
        
        # Статистика за день
        self._daily_stats: Dict[int, Dict] = {}
    
    async def _get_formatter(self):
        """Ленивая загрузка formatter"""
        if not self.formatter:
            from app.services.message_formatter import message_formatter
            self.formatter = message_formatter
        return self.formatter
    
    def get_user_config(self, user_id: int) -> NotifierConfig:
        """Получить конфигурацию пользователя"""
        if user_id not in self._user_configs:
            self._user_configs[user_id] = NotifierConfig()
        return self._user_configs[user_id]
    
    async def start_signals_mode(self, user_id: int, config: NotifierConfig = None):
        """Запустить режим сигналов"""
        if config:
            self._user_configs[user_id] = config
        
        cfg = self.get_user_config(user_id)
        cfg.signals_enabled = True
        cfg.auto_trading_enabled = False
        
        # Принудительно применяем актуальные настройки для SCALPING режима
        cfg.min_score = 25
        cfg.min_confidence = 0.4
        cfg.symbols = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "LINK", "ADA", "AVAX"]
        
        self._active_users[user_id] = cfg
        self._init_daily_stats(user_id)
        
        logger.info(f"User {user_id} config: min_score={cfg.min_score}, min_conf={cfg.min_confidence}, symbols={cfg.symbols}")
        
        # Запускаем Status Tracker
        if cfg.show_intermediate_status:
            from app.trading.status_tracker import get_status_tracker
            tracker = get_status_tracker()
            if tracker:
                await tracker.start_tracking(user_id, cfg.symbols)
        
        logger.info(f"Signals mode started for user {user_id}")
    
    async def start_auto_mode(self, user_id: int, config: NotifierConfig = None):
        """Запустить авто-режим"""
        if config:
            self._user_configs[user_id] = config
        
        cfg = self.get_user_config(user_id)
        cfg.auto_trading_enabled = True
        cfg.signals_enabled = False
        
        self._active_users[user_id] = cfg
        self._init_daily_stats(user_id)
        
        # Запускаем Status Tracker
        if cfg.show_intermediate_status:
            from app.trading.status_tracker import get_status_tracker
            tracker = get_status_tracker()
            if tracker:
                await tracker.start_tracking(user_id, cfg.symbols)
        
        logger.info(f"Auto mode started for user {user_id}")
    
    async def stop_all_modes(self, user_id: int):
        """Остановить все режимы для пользователя"""
        if user_id in self._active_users:
            del self._active_users[user_id]
        
        cfg = self.get_user_config(user_id)
        cfg.signals_enabled = False
        cfg.auto_trading_enabled = False
        
        # Останавливаем Status Tracker
        from app.trading.status_tracker import get_status_tracker
        tracker = get_status_tracker()
        if tracker:
            await tracker.stop_tracking(user_id)
        
        logger.info(f"All modes stopped for user {user_id}")
    
    def _init_daily_stats(self, user_id: int):
        """Инициализировать дневную статистику"""
        self._daily_stats[user_id] = {
            "trades": 0,
            "wins": 0,
            "losses": 0,
            "pnl": 0.0,
            "best": {"symbol": None, "pnl": 0},
            "worst": {"symbol": None, "pnl": 0},
            "date": datetime.utcnow().date()
        }
    
    def _get_daily_stats(self, user_id: int) -> Dict:
        """Получить дневную статистику"""
        if user_id not in self._daily_stats:
            self._init_daily_stats(user_id)
        
        stats = self._daily_stats[user_id]
        if stats["date"] != datetime.utcnow().date():
            self._init_daily_stats(user_id)
            stats = self._daily_stats[user_id]
        
        return stats
    
    def _update_daily_stats(self, user_id: int, pnl: float, pnl_percent: float, symbol: str, is_winner: bool):
        """Обновить дневную статистику"""
        stats = self._get_daily_stats(user_id)
        
        stats["trades"] += 1
        stats["pnl"] += pnl
        
        if is_winner:
            stats["wins"] += 1
        else:
            stats["losses"] += 1
        
        if pnl_percent > stats["best"]["pnl"]:
            stats["best"] = {"symbol": symbol, "pnl": pnl_percent}
        
        if pnl_percent < stats["worst"]["pnl"]:
            stats["worst"] = {"symbol": symbol, "pnl": pnl_percent}
    
    # ==================== STRATEGY VOTE UPDATE ====================
    
    async def update_strategy_vote(
        self,
        user_id: int,
        symbol: str,
        strategy_name: str,
        direction: str,
        score: float
    ):
        """
        Обновить голос стратегии (для промежуточных статусов)
        
        Вызывается из Consensus Engine при получении голоса
        """
        from app.trading.status_tracker import get_status_tracker
        tracker = get_status_tracker()
        if tracker and tracker.is_tracking(user_id):
            await tracker.update_vote(
                user_id=user_id,
                symbol=symbol,
                strategy_name=strategy_name,
                direction=direction,
                score=score
            )
    
    # ==================== SIGNAL NOTIFICATIONS ====================
    
    async def notify_signal(
        self,
        user_id: int,
        decision: Any,
        historical_winrate: float = 0.5
    ):
        """Отправить уведомление о ФИНАЛЬНОМ сигнале"""
        config = self._active_users.get(user_id)
        
        if not config or not config.signals_enabled:
            logger.warning(f"notify_signal: no config for user {user_id}")
            return
        
        # Получаем атрибуты decision
        symbol = getattr(decision, 'symbol', 'BTC')
        
        if hasattr(decision, 'final_confidence'):
            confidence = decision.final_confidence
        else:
            confidence = getattr(decision, 'confidence', 0.5)
        
        if confidence < config.min_confidence:
            logger.info(f"Signal {symbol} filtered: confidence {confidence:.2f} < {config.min_confidence}")
            return
        
        if hasattr(decision, 'final_score'):
            score = decision.final_score
        else:
            score = getattr(decision, 'score', 0)
        
        if abs(score) < config.min_score:
            logger.info(f"Signal {symbol} filtered: score {abs(score)} < {config.min_score}")
            return
        
        if symbol not in config.symbols:
            logger.info(f"Signal {symbol} filtered: not in {config.symbols}")
            return
        
        logger.info(f"Signal {symbol} passed filters, sending to {user_id}...")
        
        try:
            from app.services.message_formatter import SignalMessage
            
            action = getattr(decision, 'action', getattr(decision, 'direction', 'SKIP'))
            
            strategy_votes = getattr(decision, 'strategy_votes', {})
            if not strategy_votes:
                strategy_votes = {
                    "ScalpingStrategy": "NEUTRAL",
                    "SwingStrategy": action,
                    "HoldStrategy": "NEUTRAL",
                    "SmartMoneyStrategy": action,
                    "DivergenceStrategy": "NEUTRAL"
                }
            
            signal_data = SignalMessage(
                symbol=symbol,
                direction=action,
                current_price=getattr(decision, 'entry_price', 0),
                entry_range=(
                    getattr(decision, 'entry_price', 0) * 0.998,
                    getattr(decision, 'entry_price', 0) * 1.002
                ),
                take_profit=getattr(decision, 'take_profit', 0),
                stop_loss=getattr(decision, 'stop_loss', 0),
                confidence=confidence,
                score=score,
                market_regime=str(getattr(decision, 'market_regime', 'uncertain')),
                consensus_type=str(getattr(decision, 'consensus_type', 'no_signal')),
                strategy_votes=strategy_votes,
                reasoning=getattr(decision, 'reasoning', ''),
                historical_winrate=historical_winrate
            )
            
            formatter = await self._get_formatter()
            message = await formatter.format_signal(
                signal_data,
                short_format=config.short_messages
            )
            
            # Добавляем заголовок что это СИГНАЛ
            direction_emoji = "🟢" if action == "LONG" else "🔴"
            header = f"{direction_emoji} <b>═══ СИГНАЛ К ДЕЙСТВИЮ ═══</b> {direction_emoji}\n\n"
            footer = "\n\n✅ <b>Это готовый сигнал - можно действовать!</b>"
            
            full_message = header + message + footer
            
            await self.bot.send_message(
                chat_id=user_id,
                text=full_message,
                parse_mode="HTML"
            )
            
            # Отмечаем что сигнал отправлен
            from app.trading.status_tracker import get_status_tracker
            tracker = get_status_tracker()
            if tracker:
                await tracker.mark_signal_sent(user_id, symbol, action)
            
            logger.info(f"Signal notification sent to {user_id}: {symbol} {action}")
            
        except Exception as e:
            logger.error(f"Failed to send signal notification: {e}")
    
    async def notify_brain_signal(
        self,
        user_id: int,
        signal  # TradeSignal с modules_data от Brain
    ):
        """
        Отправить уведомление о сигнале от Decision Brain
        Использует реальные голоса стратегий и данные Brain
        """
        config = self._active_users.get(user_id)
        
        if not config or not config.signals_enabled:
            logger.warning(f"notify_brain_signal: no config for user {user_id}")
            return
        
        symbol = signal.symbol
        
        # Проверяем фильтры
        if signal.confidence < config.min_confidence:
            logger.info(f"Brain signal {symbol} filtered: confidence {signal.confidence:.2f} < {config.min_confidence}")
            return
        
        if abs(signal.score) < config.min_score:
            logger.info(f"Brain signal {symbol} filtered: score {abs(signal.score)} < {config.min_score}")
            return
        
        if symbol not in config.symbols:
            logger.info(f"Brain signal {symbol} filtered: not in {config.symbols}")
            return
        
        try:
            # ✅ ИСПРАВЛЕНО: Берём голоса напрямую из signal
            strategy_votes = getattr(signal, 'strategy_votes', {})
            market_regime = getattr(signal, 'market_regime', 'uncertain')
            consensus_type = getattr(signal, 'consensus_type', 'no_signal')
            risk_warnings = getattr(signal, 'risk_warnings', [])
            
            # Fallback на modules_data если strategy_votes пустой
            if not strategy_votes:
                brain_data = signal.modules_data.get("brain_decision", {}) if hasattr(signal, 'modules_data') else {}
                strategy_votes = brain_data.get("strategy_votes", {})
                if not market_regime or market_regime == 'uncertain':
                    market_regime = brain_data.get("market_regime", "uncertain")
                if not consensus_type or consensus_type == 'no_signal':
                    consensus_type = brain_data.get("consensus_type", "no_signal")
                if not risk_warnings:
                    risk_warnings = brain_data.get("risk_warnings", [])
            
            # Направление
            direction = signal.direction.value if hasattr(signal.direction, 'value') else str(signal.direction)
            direction_emoji = "🟢" if direction == "LONG" else "🔴"
            
            # Формируем голоса стратегий
            votes_text = ""
            for strategy, vote in strategy_votes.items():
                name = strategy.replace("Strategy", "")
                if vote == "LONG":
                    emoji = "✅"
                elif vote == "SHORT":
                    emoji = "❌"
                else:
                    emoji = "⚪"
                votes_text += f"  • {name}: {vote} {emoji}\n"
            
            if not votes_text:
                votes_text = "  • Нет данных голосования\n"
            
            # Подсчёт голосов
            long_count = sum(1 for v in strategy_votes.values() if v == "LONG")
            short_count = sum(1 for v in strategy_votes.values() if v == "SHORT")
            
            # Консенсус
            consensus_display = consensus_type.upper().replace("_", " ")
            if "STRONG" in consensus_display:
                consensus_emoji = "💪"
            elif "MODERATE" in consensus_display:
                consensus_emoji = "👍"
            elif "WEAK" in consensus_display:
                consensus_emoji = "👌"
            else:
                consensus_emoji = "❓"
            
            # Режим рынка
            regime_display = market_regime.upper().replace("_", " ")
            
            # Формируем сообщение
            message = f"""{direction_emoji} <b>СИГНАЛ: {direction} {symbol}</b>

⏰ Время: {signal.created_at.strftime('%Y-%m-%d %H:%M') if hasattr(signal, 'created_at') else 'now'} UTC
💰 Текущая цена: ${signal.entry_price:,.2f}

📊 Диапазон входа: ${signal.entry_price * 0.998:,.2f} - ${signal.entry_price * 1.002:,.2f}
🎯 Take Profit: ${signal.take_profit:,.2f} (+{abs(signal.take_profit - signal.entry_price) / signal.entry_price * 100:.1f}%)
🛑 Stop Loss: ${signal.stop_loss:,.2f} (-{abs(signal.entry_price - signal.stop_loss) / signal.entry_price * 100:.1f}%)

📈 <b>Голоса стратегий:</b>
{votes_text}
🎯 Консенсус: {consensus_display} {consensus_emoji} ({long_count}L/{short_count}S)
📊 Режим рынка: {regime_display}
💪 Уверенность: {signal.confidence:.0%}
📈 Score: {signal.score:+.0f}"""
            
            # Предупреждения
            if risk_warnings:
                message += "\n\n⚠️ <b>Предупреждения:</b>\n"
                for w in risk_warnings[:3]:
                    message += f"• {w}\n"
            
            # AI анализ
            if hasattr(signal, 'ai_reasoning') and signal.ai_reasoning:
                # Берём только часть reasoning
                reasoning_short = signal.ai_reasoning[:300] if len(signal.ai_reasoning) > 300 else signal.ai_reasoning
                message += f"\n\n💡 <b>Анализ:</b>\n{reasoning_short}"
            
            # Заголовок и footer
            header = f"{direction_emoji} <b>═══ СИГНАЛ К ДЕЙСТВИЮ ═══</b> {direction_emoji}\n\n"
            footer = "\n\n✅ <b>Это готовый сигнал - можно действовать!</b>"
            
            full_message = header + message + footer
            
            await self.bot.send_message(
                chat_id=user_id,
                text=full_message,
                parse_mode="HTML"
            )
            
            # Отмечаем что сигнал отправлен
            from app.trading.status_tracker import get_status_tracker
            tracker = get_status_tracker()
            if tracker:
                await tracker.mark_signal_sent(user_id, symbol, direction)
            
            logger.info(f"✅ Brain signal notification sent to {user_id}: {symbol} {direction}")
            
        except Exception as e:
            logger.error(f"Failed to send brain signal notification: {e}")
            import traceback
            traceback.print_exc()
    
    # ==================== TRADE NOTIFICATIONS ====================
    
    async def notify_trade_open(
        self,
        user_id: int,
        symbol: str,
        direction: str,
        entry_price: float,
        position_size: float,
        position_size_percent: float,
        take_profit: float,
        stop_loss: float,
        strategy_name: str,
        confidence: float,
        reasoning: str = ""
    ):
        """Отправить уведомление об открытии сделки"""
        
        config = self._active_users.get(user_id)
        
        if not config or not config.auto_trading_enabled:
            return
        
        try:
            direction_emoji = "🟢" if direction == "LONG" else "🔴"
            
            message = f"""
{direction_emoji} <b>═══ ОТКРЫТА ПОЗИЦИЯ ═══</b> {direction_emoji}

📊 <b>{direction} {symbol}</b>

⏰ {datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")}
💰 <b>Цена входа:</b> ${entry_price:,.2f}
📊 <b>Размер:</b> ${position_size:,.2f} ({position_size_percent:.1f}%)

🎯 <b>TP:</b> ${take_profit:,.2f}
🛑 <b>SL:</b> ${stop_loss:,.2f}

📈 <b>Стратегия:</b> {strategy_name}
💪 <b>Уверенность:</b> {confidence:.0%}

💡 {reasoning if reasoning else "Открыто на основе консенсуса стратегий."}

✅ <b>Позиция открыта автоматически</b>
"""
            
            await self.bot.send_message(
                chat_id=user_id,
                text=message.strip(),
                parse_mode="HTML"
            )
            
            logger.info(f"Trade open notification sent to {user_id}: {symbol} {direction}")
            
        except Exception as e:
            logger.error(f"Failed to send trade open notification: {e}")
    
    async def notify_trade_close(
        self,
        user_id: int,
        symbol: str,
        direction: str,
        entry_price: float,
        exit_price: float,
        pnl: float,
        pnl_percent: float,
        close_reason: str,
        duration_minutes: int,
        reasoning: str = ""
    ):
        """Отправить уведомление о закрытии сделки"""
        
        config = self._active_users.get(user_id)
        
        if not config or not config.auto_trading_enabled:
            return
        
        try:
            is_winner = pnl >= 0
            
            # Обновляем статистику
            self._update_daily_stats(user_id, pnl, pnl_percent, symbol, is_winner)
            stats = self._get_daily_stats(user_id)
            
            # Duration formatting
            hours = duration_minutes // 60
            minutes = duration_minutes % 60
            duration = f"{hours}ч {minutes}м" if hours > 0 else f"{minutes}м"
            
            # Close reason label
            reason_labels = {
                "tp": "Take Profit 🎯",
                "sl": "Stop Loss 🛑",
                "manual": "Ручное закрытие",
                "trailing": "Trailing Stop"
            }
            close_reason_text = reason_labels.get(close_reason, close_reason)
            
            if is_winner:
                result_emoji = "🎉"
                result_text = "ПРИБЫЛЬ"
                pnl_display = f"+${pnl:,.2f} (+{pnl_percent:.2f}%)"
            else:
                result_emoji = "❌"
                result_text = "УБЫТОК"
                pnl_display = f"-${abs(pnl):,.2f} ({pnl_percent:.2f}%)"
            
            message = f"""
{result_emoji} <b>═══ ЗАКРЫТА ПОЗИЦИЯ ═══</b> {result_emoji}

📊 <b>{direction} {symbol}</b>

⏱️ <b>Длительность:</b> {duration}
💰 <b>Вход:</b> ${entry_price:,.2f}
💰 <b>Выход:</b> ${exit_price:,.2f}

{"✅" if is_winner else "❌"} <b>{result_text}:</b> {pnl_display}
📊 <b>Причина:</b> {close_reason_text}

━━━━━━━━━━━━━━━━━━━━━━

📈 <b>Статистика сегодня:</b>
Сделок: {stats["trades"]} | ✅ {stats["wins"]} | ❌ {stats["losses"]} | PnL: ${stats["pnl"]:+,.2f}

💡 {reasoning if reasoning else ("Сделка закрыта в прибыль!" if is_winner else "Рынок пошёл против позиции.")}
"""
            
            await self.bot.send_message(
                chat_id=user_id,
                text=message.strip(),
                parse_mode="HTML"
            )
            
            logger.info(f"Trade close notification sent to {user_id}: {symbol} {direction} "
                       f"PnL: {pnl_percent:+.2f}%")
            
        except Exception as e:
            logger.error(f"Failed to send trade close notification: {e}")
    
    # ==================== BROADCAST ====================
    
    async def broadcast_signal(self, decision: Any, historical_winrate: float = 0.5):
        """Разослать сигнал всем подписчикам"""
        
        if not self._active_users:
            logger.warning("No active users to broadcast signal")
            return
            
        logger.info(f"Broadcasting signal to {len(self._active_users)} users")
        
        # Проверяем есть ли данные Brain в сигнале
        has_brain_data = hasattr(decision, 'modules_data') and decision.modules_data and "brain_decision" in decision.modules_data
        
        for user_id, config in self._active_users.items():
            if config.signals_enabled:
                logger.info(f"Sending signal to user {user_id}")
                
                if has_brain_data:
                    # Используем новый метод для Brain сигналов
                    await self.notify_brain_signal(user_id, decision)
                else:
                    # Fallback к старому методу
                    await self.notify_signal(user_id, decision, historical_winrate)
                    
                await asyncio.sleep(0.1)  # Rate limiting
    
    async def broadcast_vote_update(
        self,
        symbol: str,
        strategy_name: str,
        direction: str,
        score: float
    ):
        """Разослать обновление голоса всем подписчикам"""
        
        for user_id, config in self._active_users.items():
            if config.signals_enabled or config.auto_trading_enabled:
                if symbol in config.symbols:
                    await self.update_strategy_vote(
                        user_id=user_id,
                        symbol=symbol,
                        strategy_name=strategy_name,
                        direction=direction,
                        score=score
                    )
    
    async def send_daily_summary(self, user_id: int):
        """Отправить дневную сводку"""
        
        stats = self._get_daily_stats(user_id)
        
        if stats["trades"] == 0:
            return
        
        try:
            formatter = await self._get_formatter()
            message = await formatter.format_daily_summary(
                total_trades=stats["trades"],
                wins=stats["wins"],
                losses=stats["losses"],
                total_pnl=stats["pnl"],
                best_trade=stats["best"],
                worst_trade=stats["worst"]
            )
            
            await self.bot.send_message(
                chat_id=user_id,
                text=message,
                parse_mode="HTML"
            )
            
        except Exception as e:
            logger.error(f"Failed to send daily summary: {e}")
    
    def get_active_users_count(self) -> Dict[str, int]:
        """Получить количество активных пользователей"""
        signals_count = sum(1 for c in self._active_users.values() if c.signals_enabled)
        auto_count = sum(1 for c in self._active_users.values() if c.auto_trading_enabled)
        return {
            "signals": signals_count,
            "auto": auto_count,
            "total": len(self._active_users)
        }


# Глобальный instance
trading_notifier: Optional[TradingNotifier] = None


def init_notifier(bot: Any) -> TradingNotifier:
    """Инициализировать notifier с ботом"""
    global trading_notifier
    trading_notifier = TradingNotifier(bot)
    logger.info("Trading Notifier initialized")
    return trading_notifier


def get_notifier() -> Optional[TradingNotifier]:
    """Получить notifier"""
    return trading_notifier
