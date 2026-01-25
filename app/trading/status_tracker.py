"""
Status Tracker
Отслеживание и отправка промежуточных статусов
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class VoteStatus(Enum):
    """Статус голоса стратегии"""
    LONG = "LONG"
    SHORT = "SHORT"
    NEUTRAL = "NEUTRAL"


@dataclass
class StrategyVoteState:
    """Состояние голоса одной стратегии"""
    strategy_name: str
    direction: VoteStatus
    score: float
    updated_at: datetime


@dataclass
class SymbolState:
    """Состояние анализа одного символа"""
    symbol: str
    votes: Dict[str, StrategyVoteState] = field(default_factory=dict)
    last_signal_sent: Optional[datetime] = None
    signal_direction: Optional[str] = None
    
    def get_vote_summary(self) -> Dict[str, int]:
        """Получить сводку голосов"""
        summary = {"LONG": 0, "SHORT": 0, "NEUTRAL": 0}
        for vote in self.votes.values():
            summary[vote.direction.value] += 1
        return summary
    
    def get_active_votes(self) -> List[StrategyVoteState]:
        """Получить не-нейтральные голоса"""
        return [v for v in self.votes.values() if v.direction != VoteStatus.NEUTRAL]
    
    def has_consensus(self) -> bool:
        """Проверить есть ли консенсус (3+ в одном направлении)"""
        summary = self.get_vote_summary()
        return summary["LONG"] >= 3 or summary["SHORT"] >= 3


@dataclass
class StatusChange:
    """Изменение статуса для отправки"""
    symbol: str
    strategy_name: str
    new_direction: VoteStatus
    score: float
    total_votes: Dict[str, int]
    waiting_for: int  # Сколько ещё нужно подтверждений


class StatusTracker:
    """
    Трекер статусов анализа
    
    Отслеживает:
    - Голоса каждой стратегии по каждой монете
    - Изменения в голосах
    - Отправляет промежуточные статусы при изменениях
    """
    
    # Минимальный интервал между статусами (секунды)
    MIN_STATUS_INTERVAL = 30
    
    # Названия стратегий для отображения
    STRATEGY_NAMES = {
        "ScalpingStrategy": ("⚡", "Scalping"),
        "SwingStrategy": ("📊", "Swing"),
        "SmartMoneyStrategy": ("🎯", "SMC"),
        "DivergenceStrategy": ("📉", "Divergence"),
        "HoldStrategy": ("💎", "Hold")
    }
    
    def __init__(self, bot: Any):
        self.bot = bot
        
        # Состояния по пользователям и символам
        # {user_id: {symbol: SymbolState}}
        self._states: Dict[int, Dict[str, SymbolState]] = defaultdict(dict)
        
        # Активные пользователи (кто запустил мониторинг)
        self._active_users: Set[int] = set()
        
        # Последняя отправка статуса по пользователю
        self._last_status_sent: Dict[int, datetime] = {}
        
        # Накопленные изменения для группировки
        self._pending_changes: Dict[int, List[StatusChange]] = defaultdict(list)
        
        # Lock для thread-safety
        self._lock = asyncio.Lock()
    
    async def start_tracking(self, user_id: int, symbols: List[str]):
        """
        Начать отслеживание для пользователя
        """
        async with self._lock:
            self._active_users.add(user_id)
            
            # Инициализируем состояния для всех символов
            for symbol in symbols:
                if symbol not in self._states[user_id]:
                    self._states[user_id][symbol] = SymbolState(symbol=symbol)
            
            self._last_status_sent[user_id] = datetime.min
            self._pending_changes[user_id] = []
        
        # Отправляем стартовое сообщение
        await self._send_start_message(user_id, symbols)
        
        logger.info(f"Status tracking started for user {user_id}, symbols: {symbols}")
    
    async def stop_tracking(self, user_id: int):
        """
        Остановить отслеживание для пользователя
        """
        async with self._lock:
            self._active_users.discard(user_id)
            
            if user_id in self._states:
                del self._states[user_id]
            
            if user_id in self._pending_changes:
                del self._pending_changes[user_id]
        
        # Отправляем сообщение об остановке
        await self._send_stop_message(user_id)
        
        logger.info(f"Status tracking stopped for user {user_id}")
    
    async def update_vote(
        self,
        user_id: int,
        symbol: str,
        strategy_name: str,
        direction: str,
        score: float
    ):
        """
        Обновить голос стратегии
        
        Вызывается из Decision Brain при получении голоса от стратегии
        """
        if user_id not in self._active_users:
            return
        
        async with self._lock:
            # Получаем или создаём состояние символа
            if symbol not in self._states[user_id]:
                self._states[user_id][symbol] = SymbolState(symbol=symbol)
            
            state = self._states[user_id][symbol]
            
            # Предыдущий голос
            prev_vote = state.votes.get(strategy_name)
            prev_direction = prev_vote.direction if prev_vote else VoteStatus.NEUTRAL
            
            # Новый голос
            try:
                new_direction = VoteStatus[direction] if direction in ["LONG", "SHORT"] else VoteStatus.NEUTRAL
            except (KeyError, ValueError):
                new_direction = VoteStatus.NEUTRAL
            
            # Проверяем изменился ли голос
            vote_changed = prev_direction != new_direction
            
            # Обновляем голос
            state.votes[strategy_name] = StrategyVoteState(
                strategy_name=strategy_name,
                direction=new_direction,
                score=score,
                updated_at=datetime.utcnow()
            )
            
            # Если голос изменился и он не нейтральный - добавляем в pending
            if vote_changed and new_direction != VoteStatus.NEUTRAL:
                summary = state.get_vote_summary()
                dominant = "LONG" if summary["LONG"] > summary["SHORT"] else "SHORT"
                current_count = max(summary["LONG"], summary["SHORT"])
                waiting = max(0, 3 - current_count)  # Нужно минимум 3 для сигнала
                
                change = StatusChange(
                    symbol=symbol,
                    strategy_name=strategy_name,
                    new_direction=new_direction,
                    score=score,
                    total_votes=summary,
                    waiting_for=waiting
                )
                
                self._pending_changes[user_id].append(change)
        
        # Проверяем нужно ли отправить статус
        await self._maybe_send_status(user_id)
    
    async def _maybe_send_status(self, user_id: int):
        """
        Проверить и отправить статус если нужно
        """
        async with self._lock:
            if not self._pending_changes.get(user_id):
                return
            
            # Проверяем интервал
            last_sent = self._last_status_sent.get(user_id, datetime.min)
            time_since_last = (datetime.utcnow() - last_sent).total_seconds()
            
            if time_since_last < self.MIN_STATUS_INTERVAL:
                # Слишком рано, подождём
                return
            
            # Забираем накопленные изменения
            changes = self._pending_changes[user_id].copy()
            self._pending_changes[user_id] = []
            self._last_status_sent[user_id] = datetime.utcnow()
        
        if changes:
            await self._send_status_message(user_id, changes)
    
    async def force_send_pending(self, user_id: int):
        """
        Принудительно отправить накопленные изменения
        """
        async with self._lock:
            changes = self._pending_changes.get(user_id, []).copy()
            self._pending_changes[user_id] = []
            self._last_status_sent[user_id] = datetime.utcnow()
        
        if changes:
            await self._send_status_message(user_id, changes)
    
    async def _send_start_message(self, user_id: int, symbols: List[str]):
        """
        Отправить стартовое сообщение
        """
        symbols_str = ", ".join(symbols)
        
        message = f"""
🚀 <b>АНАЛИЗ ЗАПУЩЕН</b>

📊 <b>Отслеживаю:</b> {symbols_str}
🤖 <b>Стратегии:</b> Scalping, Swing, SMC, Divergence, Hold

━━━━━━━━━━━━━━━━━━━━━━

⚠️ <b>ВАЖНО - ПРОЧИТАЙТЕ:</b>

📊 <b>Промежуточные статусы</b> - показывают процесс анализа
   • Помечены как "📊 ПРОМЕЖУТОЧНЫЙ СТАТУС"
   • ❌ <b>НЕ РЕАГИРУЙТЕ</b> на них
   • Только информация о ходе анализа

✅ <b>СИГНАЛЫ</b> - готовые к действию сигналы
   • Помечены как "🟢 СИГНАЛ" или "🔴 СИГНАЛ"
   • ✅ <b>РЕАГИРУЙТЕ</b> только на них
   • Содержат Entry, SL, TP

━━━━━━━━━━━━━━━━━━━━━━

🔍 Ожидайте сигналы...

<i>Для остановки: /stop_signals или /stop_auto</i>
"""
        
        try:
            await self.bot.send_message(
                chat_id=user_id,
                text=message.strip(),
                parse_mode="HTML"
            )
            logger.info(f"✅ Start message sent to user {user_id}")
        except Exception as e:
            logger.error(f"Failed to send start message to {user_id}: {e}")
    
    async def _send_stop_message(self, user_id: int):
        """
        Отправить сообщение об остановке
        """
        message = """
🛑 <b>АНАЛИЗ ОСТАНОВЛЕН</b>

Мониторинг прекращён.
Открытые позиции остаются активными.

<i>Для запуска: /start_signals или /start_auto</i>
"""
        
        try:
            await self.bot.send_message(
                chat_id=user_id,
                text=message.strip(),
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Failed to send stop message to {user_id}: {e}")
    
    async def _send_status_message(self, user_id: int, changes: List[StatusChange]):
        """
        Отправить промежуточный статус
        """
        # Группируем изменения по символам
        by_symbol: Dict[str, List[StatusChange]] = defaultdict(list)
        for change in changes:
            by_symbol[change.symbol].append(change)
        
        # Формируем сообщение
        timestamp = datetime.utcnow().strftime("%H:%M UTC")
        
        lines = [
            f"📊 <b>ПРОМЕЖУТОЧНЫЙ СТАТУС</b> ({timestamp})",
            "⚠️ <i>Это НЕ сигнал к действию</i>",
            ""
        ]
        
        for symbol, symbol_changes in by_symbol.items():
            # Получаем текущее состояние
            state = self._states.get(user_id, {}).get(symbol)
            if not state:
                continue
            
            summary = state.get_vote_summary()
            active_votes = state.get_active_votes()
            
            # Определяем доминирующее направление
            if summary["LONG"] > summary["SHORT"]:
                dominant = "LONG"
                dominant_emoji = "🟢"
                count = summary["LONG"]
            elif summary["SHORT"] > summary["LONG"]:
                dominant = "SHORT"
                dominant_emoji = "🔴"
                count = summary["SHORT"]
            else:
                dominant = "NEUTRAL"
                dominant_emoji = "⚪"
                count = 0
            
            # Формируем строку для символа
            if count >= 3:
                status_text = f"близко к сигналу! ({count}/5)"
            else:
                waiting = 3 - count
                status_text = f"ждём ещё {waiting} подтверждений"
            
            # Какие стратегии проголосовали
            voted_strategies = []
            for vote in active_votes:
                icon, name = self.STRATEGY_NAMES.get(vote.strategy_name, ("📌", vote.strategy_name))
                dir_emoji = "🟢" if vote.direction == VoteStatus.LONG else "🔴"
                voted_strategies.append(f"{icon} {name} {dir_emoji}")
            
            if voted_strategies:
                strategies_str = " + ".join(voted_strategies)
                lines.append(f"<b>{symbol}:</b> {strategies_str}")
                lines.append(f"       └ {dominant_emoji} {count}/5 {dominant} - {status_text}")
            else:
                lines.append(f"<b>{symbol}:</b> ⚪ нет активных сигналов")
            
            lines.append("")
        
        lines.append("<i>Ожидайте сигнал с пометкой 🟢 или 🔴...</i>")
        
        message = "\n".join(lines)
        
        try:
            await self.bot.send_message(
                chat_id=user_id,
                text=message,
                parse_mode="HTML"
            )
            logger.info(f"Status message sent to {user_id}")
        except Exception as e:
            logger.error(f"Failed to send status message to {user_id}: {e}")
    
    def get_current_state(self, user_id: int, symbol: str) -> Optional[SymbolState]:
        """
        Получить текущее состояние символа
        """
        if user_id in self._states and symbol in self._states[user_id]:
            return self._states[user_id][symbol]
        return None
    
    def is_tracking(self, user_id: int) -> bool:
        """
        Проверить активен ли мониторинг
        """
        return user_id in self._active_users
    
    async def mark_signal_sent(self, user_id: int, symbol: str, direction: str):
        """
        Отметить что сигнал был отправлен (сбросить состояние)
        """
        async with self._lock:
            if user_id in self._states and symbol in self._states[user_id]:
                state = self._states[user_id][symbol]
                state.last_signal_sent = datetime.utcnow()
                state.signal_direction = direction
                
                # Сбрасываем голоса после отправки сигнала
                state.votes.clear()


# Глобальный instance
status_tracker: Optional[StatusTracker] = None


def init_status_tracker(bot: Any) -> StatusTracker:
    """Инициализировать status tracker"""
    global status_tracker
    status_tracker = StatusTracker(bot)
    logger.info("Status Tracker initialized")
    return status_tracker


def get_status_tracker() -> Optional[StatusTracker]:
    """Получить status tracker"""
    return status_tracker
