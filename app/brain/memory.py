"""
Trading Memory
Память бота: паттерны, ошибки, успехи
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import json

logger = logging.getLogger(__name__)


@dataclass
class TradeRecord:
    """Запись о сделке"""
    id: str
    symbol: str
    direction: str  # LONG/SHORT
    strategy_name: str
    regime: str  # Режим рынка при входе
    
    entry_price: float
    exit_price: float
    stop_loss: float
    take_profit: float
    
    pnl: float
    pnl_percent: float
    is_winner: bool
    
    # Контекст при входе
    entry_score: float
    entry_confidence: float
    consensus_type: str
    had_conflict: bool
    
    # Индикаторы при входе
    rsi_at_entry: float
    funding_at_entry: float
    fear_greed_at_entry: int
    
    # Время
    opened_at: datetime
    closed_at: datetime
    duration_minutes: int
    
    # Причина закрытия
    close_reason: str  # tp, sl, manual, trailing


@dataclass
class PatternRecord:
    """Запись о паттерне"""
    pattern_id: str
    description: str
    conditions: Dict  # Условия паттерна
    
    total_occurrences: int
    wins: int
    losses: int
    win_rate: float
    
    avg_pnl: float
    best_pnl: float
    worst_pnl: float
    
    last_seen: datetime
    
    # Контекст где работает лучше
    best_regime: str
    best_symbol: str
    best_session: str  # asian, london, ny


@dataclass 
class MistakeRecord:
    """Запись об ошибке"""
    mistake_id: str
    mistake_type: str  # "wrong_direction", "bad_timing", "ignored_manipulation", etc.
    description: str
    
    occurrences: int
    total_loss: float
    
    # Когда происходит
    typical_conditions: Dict
    
    # Как избежать
    prevention_rule: str
    
    last_occurred: datetime


class TradingMemory:
    """
    Память торгового бота
    
    Хранит и анализирует:
    1. История всех сделок
    2. Успешные паттерны
    3. Повторяющиеся ошибки
    4. Статистику по стратегиям/символам/режимам
    """
    
    def __init__(self):
        self.trades: List[TradeRecord] = []
        self.patterns: Dict[str, PatternRecord] = {}
        self.mistakes: Dict[str, MistakeRecord] = {}
        
        # Кэш статистики
        self._stats_cache = {}
        self._cache_time = None
        self._cache_ttl = 300  # 5 минут
        
        # Предопределённые паттерны для отслеживания
        self._pattern_definitions = self._define_patterns()
    
    def _define_patterns(self) -> Dict[str, Dict]:
        """Определить паттерны для отслеживания"""
        return {
            "oversold_whale_long": {
                "description": "RSI < 30 + Киты покупают",
                "conditions": {
                    "rsi_max": 30,
                    "whale_signal": "bullish",
                    "direction": "LONG"
                }
            },
            "overbought_whale_short": {
                "description": "RSI > 70 + Киты продают",
                "conditions": {
                    "rsi_min": 70,
                    "whale_signal": "bearish", 
                    "direction": "SHORT"
                }
            },
            "extreme_fear_long": {
                "description": "Fear & Greed < 20 + LONG",
                "conditions": {
                    "fear_greed_max": 20,
                    "direction": "LONG"
                }
            },
            "extreme_greed_short": {
                "description": "Fear & Greed > 80 + SHORT",
                "conditions": {
                    "fear_greed_min": 80,
                    "direction": "SHORT"
                }
            },
            "funding_extreme_contrarian": {
                "description": "Funding > 0.05% + SHORT (или наоборот)",
                "conditions": {
                    "funding_extreme": True,
                    "contrarian": True
                }
            },
            "strong_consensus_entry": {
                "description": "4-5 стратегий согласны",
                "conditions": {
                    "consensus_type": "strong_consensus"
                }
            },
            "conflict_resolution_win": {
                "description": "AI разрешил конфликт правильно",
                "conditions": {
                    "had_conflict": True
                }
            },
            "manipulation_detected_skip": {
                "description": "Пропустили сделку из-за манипуляции",
                "conditions": {
                    "manipulation_detected": True,
                    "action": "skip"
                }
            }
        }
    
    async def record_trade(self, trade: TradeRecord):
        """Записать сделку"""
        self.trades.append(trade)
        
        # Обновляем паттерны
        await self._update_patterns(trade)
        
        # Проверяем на ошибки
        await self._check_for_mistakes(trade)
        
        # Сбрасываем кэш
        self._cache_time = None
        
        logger.info(f"Trade recorded: {trade.symbol} {trade.direction} "
                   f"PnL: {trade.pnl_percent:+.2f}% ({'WIN' if trade.is_winner else 'LOSS'})")
    
    async def _update_patterns(self, trade: TradeRecord):
        """Обновить статистику паттернов"""
        
        for pattern_id, definition in self._pattern_definitions.items():
            if self._matches_pattern(trade, definition["conditions"]):
                if pattern_id not in self.patterns:
                    self.patterns[pattern_id] = PatternRecord(
                        pattern_id=pattern_id,
                        description=definition["description"],
                        conditions=definition["conditions"],
                        total_occurrences=0,
                        wins=0,
                        losses=0,
                        win_rate=0,
                        avg_pnl=0,
                        best_pnl=float('-inf'),
                        worst_pnl=float('inf'),
                        last_seen=datetime.utcnow(),
                        best_regime="",
                        best_symbol="",
                        best_session=""
                    )
                
                pattern = self.patterns[pattern_id]
                pattern.total_occurrences += 1
                pattern.last_seen = datetime.utcnow()
                
                if trade.is_winner:
                    pattern.wins += 1
                else:
                    pattern.losses += 1
                
                pattern.win_rate = pattern.wins / pattern.total_occurrences
                
                # Обновляем PnL статистику
                all_pnls = [t.pnl_percent for t in self.trades 
                          if self._matches_pattern(t, definition["conditions"])]
                
                if all_pnls:
                    pattern.avg_pnl = sum(all_pnls) / len(all_pnls)
                    pattern.best_pnl = max(all_pnls)
                    pattern.worst_pnl = min(all_pnls)
    
    def _matches_pattern(self, trade: TradeRecord, conditions: Dict) -> bool:
        """Проверить соответствие сделки паттерну"""
        
        for key, value in conditions.items():
            if key == "rsi_max" and trade.rsi_at_entry > value:
                return False
            if key == "rsi_min" and trade.rsi_at_entry < value:
                return False
            if key == "fear_greed_max" and trade.fear_greed_at_entry > value:
                return False
            if key == "fear_greed_min" and trade.fear_greed_at_entry < value:
                return False
            if key == "direction" and trade.direction != value:
                return False
            if key == "consensus_type" and trade.consensus_type != value:
                return False
            if key == "had_conflict" and trade.had_conflict != value:
                return False
        
        return True
    
    async def _check_for_mistakes(self, trade: TradeRecord):
        """Проверить сделку на типичные ошибки"""
        
        if trade.is_winner:
            return  # Выигрышные сделки не ошибки
        
        # Определяем тип ошибки
        mistake_type = None
        description = ""
        prevention = ""
        
        # Ошибка: торговля против тренда
        if trade.regime in ["strong_uptrend", "uptrend"] and trade.direction == "SHORT":
            mistake_type = "against_trend"
            description = f"SHORT в {trade.regime} режиме"
            prevention = "Не открывать SHORT при сильном/умеренном uptrend"
        
        elif trade.regime in ["strong_downtrend", "downtrend"] and trade.direction == "LONG":
            mistake_type = "against_trend"
            description = f"LONG в {trade.regime} режиме"
            prevention = "Не открывать LONG при сильном/умеренном downtrend"
        
        # Ошибка: игнорирование конфликта
        elif trade.had_conflict and trade.consensus_type == "conflict":
            mistake_type = "ignored_conflict"
            description = "Вход при сильном конфликте стратегий"
            prevention = "При conflict severity > 0.7 лучше пропустить сделку"
        
        # Ошибка: низкая confidence
        elif trade.entry_confidence < 0.5:
            mistake_type = "low_confidence_entry"
            description = f"Вход с confidence {trade.entry_confidence:.2f}"
            prevention = "Не входить при confidence < 0.6"
        
        # Ошибка: вход против экстремального funding
        elif abs(trade.funding_at_entry) > 0.05:
            if (trade.funding_at_entry > 0 and trade.direction == "LONG") or \
               (trade.funding_at_entry < 0 and trade.direction == "SHORT"):
                mistake_type = "against_funding"
                description = f"{trade.direction} при funding {trade.funding_at_entry*100:.3f}%"
                prevention = "При экстремальном funding торговать контр-направление или пропустить"
        
        # Ошибка: слишком быстрое закрытие по SL
        elif trade.close_reason == "sl" and trade.duration_minutes < 5:
            mistake_type = "quick_stop_out"
            description = f"SL за {trade.duration_minutes} минут"
            prevention = "Возможно SL слишком близко, увеличить ATR multiplier"
        
        if mistake_type:
            await self._record_mistake(mistake_type, description, prevention, trade)
    
    async def _record_mistake(
        self, 
        mistake_type: str, 
        description: str, 
        prevention: str,
        trade: TradeRecord
    ):
        """Записать ошибку"""
        
        if mistake_type not in self.mistakes:
            self.mistakes[mistake_type] = MistakeRecord(
                mistake_id=mistake_type,
                mistake_type=mistake_type,
                description=description,
                occurrences=0,
                total_loss=0,
                typical_conditions={},
                prevention_rule=prevention,
                last_occurred=datetime.utcnow()
            )
        
        mistake = self.mistakes[mistake_type]
        mistake.occurrences += 1
        mistake.total_loss += abs(trade.pnl)
        mistake.last_occurred = datetime.utcnow()
        
        # Обновляем типичные условия
        mistake.typical_conditions = {
            "regime": trade.regime,
            "strategy": trade.strategy_name,
            "avg_rsi": trade.rsi_at_entry,
            "avg_funding": trade.funding_at_entry
        }
        
        logger.warning(f"Mistake recorded: {mistake_type} - {description}")
    
    # ==================== МЕТОДЫ ПОЛУЧЕНИЯ ДАННЫХ ====================
    
    def get_strategy_performance(self, days: int = 30) -> Dict[str, float]:
        """Получить win rate по стратегиям"""
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent_trades = [t for t in self.trades if t.opened_at >= cutoff]
        
        performance = {}
        
        strategies = set(t.strategy_name for t in recent_trades)
        
        for strategy in strategies:
            strategy_trades = [t for t in recent_trades if t.strategy_name == strategy]
            if strategy_trades:
                wins = sum(1 for t in strategy_trades if t.is_winner)
                performance[strategy] = wins / len(strategy_trades)
            else:
                performance[strategy] = 0.5  # Нет данных - 50%
        
        # Добавляем дефолтные стратегии если нет данных
        default_strategies = [
            "ScalpingStrategy", "SwingStrategy", "HoldStrategy",
            "SmartMoneyStrategy", "DivergenceStrategy"
        ]
        for s in default_strategies:
            if s not in performance:
                performance[s] = 0.5
        
        return performance
    
    def get_symbol_performance(self, days: int = 30) -> Dict[str, Dict]:
        """Получить статистику по символам"""
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent_trades = [t for t in self.trades if t.opened_at >= cutoff]
        
        stats = {}
        
        symbols = set(t.symbol for t in recent_trades)
        
        for symbol in symbols:
            symbol_trades = [t for t in recent_trades if t.symbol == symbol]
            if symbol_trades:
                wins = sum(1 for t in symbol_trades if t.is_winner)
                total_pnl = sum(t.pnl for t in symbol_trades)
                
                stats[symbol] = {
                    "total_trades": len(symbol_trades),
                    "wins": wins,
                    "win_rate": wins / len(symbol_trades),
                    "total_pnl": total_pnl,
                    "avg_pnl": total_pnl / len(symbol_trades)
                }
        
        return stats
    
    def get_regime_performance(self, days: int = 30) -> Dict[str, Dict]:
        """Получить статистику по режимам рынка"""
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent_trades = [t for t in self.trades if t.opened_at >= cutoff]
        
        stats = {}
        
        regimes = set(t.regime for t in recent_trades)
        
        for regime in regimes:
            regime_trades = [t for t in recent_trades if t.regime == regime]
            if regime_trades:
                wins = sum(1 for t in regime_trades if t.is_winner)
                
                stats[regime] = {
                    "total_trades": len(regime_trades),
                    "win_rate": wins / len(regime_trades),
                    "avg_pnl": sum(t.pnl_percent for t in regime_trades) / len(regime_trades)
                }
        
        return stats
    
    def get_best_patterns(self, min_occurrences: int = 5) -> List[PatternRecord]:
        """Получить лучшие паттерны"""
        
        patterns = [p for p in self.patterns.values() 
                   if p.total_occurrences >= min_occurrences]
        
        return sorted(patterns, key=lambda p: p.win_rate, reverse=True)
    
    def get_worst_mistakes(self, limit: int = 5) -> List[MistakeRecord]:
        """Получить худшие ошибки"""
        
        return sorted(
            self.mistakes.values(), 
            key=lambda m: m.total_loss, 
            reverse=True
        )[:limit]
    
    def get_recent_performance(self, trades_count: int = 10) -> Dict:
        """Получить производительность последних N сделок"""
        
        recent = self.trades[-trades_count:] if len(self.trades) >= trades_count else self.trades
        
        if not recent:
            return {"win_rate": 0.5, "avg_pnl": 0, "streak": 0, "total_trades": 0}
        
        wins = sum(1 for t in recent if t.is_winner)
        
        # Текущая серия
        streak = 0
        streak_type = None
        
        for trade in reversed(recent):
            if streak_type is None:
                streak_type = trade.is_winner
                streak = 1
            elif trade.is_winner == streak_type:
                streak += 1
            else:
                break
        
        return {
            "win_rate": wins / len(recent),
            "avg_pnl": sum(t.pnl_percent for t in recent) / len(recent),
            "streak": streak if streak_type else -streak,
            "total_trades": len(recent)
        }
    
    def should_avoid_setup(
        self, 
        symbol: str, 
        direction: str, 
        regime: str,
        strategy: str
    ) -> Tuple[bool, str]:
        """
        Проверить, стоит ли избегать этот setup на основе памяти
        
        Returns:
            (should_avoid, reason)
        """
        
        # Проверяем серию убытков
        recent_perf = self.get_recent_performance(5)
        if recent_perf["streak"] <= -3:
            return True, f"Серия из {abs(recent_perf['streak'])} убытков подряд"
        
        # Проверяем частые ошибки
        for mistake in self.mistakes.values():
            if mistake.occurrences >= 3:
                conditions = mistake.typical_conditions
                
                # Если текущий setup похож на типичную ошибку
                if conditions.get("regime") == regime and \
                   conditions.get("strategy") == strategy:
                    return True, f"Паттерн ошибки '{mistake.mistake_type}': {mistake.prevention_rule}"
        
        # Проверяем статистику символа
        symbol_stats = self.get_symbol_performance(14)
        if symbol in symbol_stats:
            stats = symbol_stats[symbol]
            if stats["total_trades"] >= 5 and stats["win_rate"] < 0.3:
                return True, f"Низкий win rate на {symbol}: {stats['win_rate']*100:.0f}%"
        
        # Проверяем статистику режима
        regime_stats = self.get_regime_performance(14)
        if regime in regime_stats:
            stats = regime_stats[regime]
            if stats["total_trades"] >= 5 and stats["win_rate"] < 0.35:
                return True, f"Низкий win rate в режиме {regime}: {stats['win_rate']*100:.0f}%"
        
        return False, ""
    
    def get_memory_insights(self) -> Dict:
        """Получить инсайты из памяти для AI"""
        
        strategy_perf = self.get_strategy_performance(30)
        best_patterns = self.get_best_patterns(3)
        worst_mistakes = self.get_worst_mistakes(3)
        recent = self.get_recent_performance(10)
        
        return {
            "strategy_performance": strategy_perf,
            "best_patterns": [
                {
                    "description": p.description,
                    "win_rate": p.win_rate,
                    "occurrences": p.total_occurrences,
                    "avg_pnl": p.avg_pnl
                }
                for p in best_patterns
            ],
            "common_mistakes": [
                {
                    "type": m.mistake_type,
                    "description": m.description,
                    "occurrences": m.occurrences,
                    "prevention": m.prevention_rule
                }
                for m in worst_mistakes
            ],
            "recent_performance": recent,
            "total_trades": len(self.trades),
            "overall_win_rate": sum(1 for t in self.trades if t.is_winner) / len(self.trades) if self.trades else 0.5
        }
    
    def get_overall_stats(self, days: int = 30) -> Dict:
        """Получить общую статистику"""
        if not self.trades:
            return {
                "total_trades": 0,
                "win_rate": 0,
                "wins": 0,
                "losses": 0,
                "total_pnl": 0,
                "avg_pnl": 0,
                "best_trade": None,
                "worst_trade": None
            }
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent_trades = [t for t in self.trades if t.closed_at > cutoff]
        
        if not recent_trades:
            return {
                "total_trades": 0,
                "win_rate": 0,
                "wins": 0,
                "losses": 0,
                "total_pnl": 0,
                "avg_pnl": 0,
                "best_trade": None,
                "worst_trade": None
            }
        
        wins = sum(1 for t in recent_trades if t.is_winner)
        total_pnl = sum(t.pnl_percent for t in recent_trades)
        
        best = max(recent_trades, key=lambda t: t.pnl_percent)
        worst = min(recent_trades, key=lambda t: t.pnl_percent)
        
        return {
            "total_trades": len(recent_trades),
            "win_rate": wins / len(recent_trades),
            "wins": wins,
            "losses": len(recent_trades) - wins,
            "total_pnl": total_pnl,
            "avg_pnl": total_pnl / len(recent_trades),
            "best_trade": {
                "symbol": best.symbol,
                "pnl": best.pnl_percent
            },
            "worst_trade": {
                "symbol": worst.symbol,
                "pnl": worst.pnl_percent
            }
        }
    
    def get_consensus_performance(self, days: int = 30) -> Dict[str, float]:
        """Получить performance по типам консенсуса"""
        if not self.trades:
            return {}
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent_trades = [t for t in self.trades if t.closed_at > cutoff]
        
        consensus_stats: Dict[str, Dict] = {}
        
        for trade in recent_trades:
            consensus = trade.consensus_type
            
            if consensus not in consensus_stats:
                consensus_stats[consensus] = {"wins": 0, "total": 0}
            
            consensus_stats[consensus]["total"] += 1
            if trade.is_winner:
                consensus_stats[consensus]["wins"] += 1
        
        result = {}
        for consensus, stats in consensus_stats.items():
            if stats["total"] > 0:
                result[consensus] = stats["wins"] / stats["total"]
        
        return result
    
    async def load(self):
        """Загрузить историю (placeholder - данные в памяти)"""
        logger.debug("TradingMemory load called")
        pass
    
    async def save(self):
        """Сохранить историю (placeholder)"""
        logger.debug("TradingMemory save called")
        pass


# Глобальный instance
trading_memory = TradingMemory()
