"""
Backtester - главный движок бэктестинга

Использует реальную логику Decision Brain через BrainAdapter
"""

import asyncio
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum

from .market_simulator import MarketSimulator
from .data_mocker import HistoricalDataProvider
from .brain_adapter import BrainAdapter, BrainSignal

logger = logging.getLogger(__name__)


class TradeResult(str, Enum):
    """Результат сделки"""
    WIN = "WIN"
    LOSS = "LOSS"
    BREAKEVEN = "BREAKEVEN"
    TIMEOUT = "TIMEOUT"


@dataclass
class BacktestTrade:
    """Сделка в бэктесте с расширенными данными"""
    id: int
    timestamp: datetime
    symbol: str
    direction: str  # LONG / SHORT
    entry_price: float
    stop_loss: float
    take_profit: float
    score: float
    confidence: float
    
    # Данные от Brain
    market_regime: str = ""
    consensus_type: str = ""
    strategy_votes: Dict[str, str] = field(default_factory=dict)
    reasons: List[str] = field(default_factory=list)
    indicators: Dict[str, float] = field(default_factory=dict)
    
    # Результат (заполняется после закрытия)
    exit_price: Optional[float] = None
    exit_timestamp: Optional[datetime] = None
    pnl_percent: float = 0.0
    result: TradeResult = TradeResult.TIMEOUT
    hold_hours: float = 0.0
    exit_reason: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat(),
            "symbol": self.symbol,
            "direction": self.direction,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "score": self.score,
            "confidence": self.confidence,
            "market_regime": self.market_regime,
            "consensus_type": self.consensus_type,
            "strategy_votes": self.strategy_votes,
            "reasons": self.reasons,
            "indicators": self.indicators,
            "exit_price": self.exit_price,
            "exit_timestamp": self.exit_timestamp.isoformat() if self.exit_timestamp else None,
            "pnl_percent": round(self.pnl_percent, 2),
            "result": self.result.value,
            "hold_hours": round(self.hold_hours, 1),
            "exit_reason": self.exit_reason
        }


@dataclass
class BacktestResults:
    """Результаты бэктеста"""
    symbol: str
    start_date: datetime
    end_date: datetime
    interval: str
    
    # Параметры теста
    check_interval_hours: int = 4
    max_hold_hours: int = 24
    sl_percent: float = 2.0
    tp_percent: float = 4.0
    min_score: int = 25
    
    # Результаты
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    breakeven: int = 0
    timeout: int = 0
    
    win_rate: float = 0.0
    profit_factor: float = 0.0
    total_pnl_percent: float = 0.0
    avg_pnl_percent: float = 0.0
    
    best_trade_pnl: float = 0.0
    worst_trade_pnl: float = 0.0
    
    # Сделки
    trades: List[BacktestTrade] = field(default_factory=list)
    
    # Серии
    max_win_streak: int = 0
    max_loss_streak: int = 0
    current_streak: int = 0
    
    # Статистика по режимам рынка
    regime_stats: Dict[str, Dict] = field(default_factory=dict)
    
    # Статистика по стратегиям
    strategy_stats: Dict[str, Dict] = field(default_factory=dict)
    
    # Статистика адаптера
    brain_stats: Dict[str, Any] = field(default_factory=dict)
    
    def calculate(self):
        """Рассчитать метрики"""
        if not self.trades:
            return
        
        self.total_trades = len(self.trades)
        self.wins = sum(1 for t in self.trades if t.result == TradeResult.WIN)
        self.losses = sum(1 for t in self.trades if t.result == TradeResult.LOSS)
        self.breakeven = sum(1 for t in self.trades if t.result == TradeResult.BREAKEVEN)
        self.timeout = sum(1 for t in self.trades if t.result == TradeResult.TIMEOUT)
        
        # Win Rate
        if self.total_trades > 0:
            self.win_rate = (self.wins / self.total_trades) * 100
        
        # PnL
        pnls = [t.pnl_percent for t in self.trades]
        self.total_pnl_percent = sum(pnls)
        self.avg_pnl_percent = self.total_pnl_percent / len(pnls) if pnls else 0
        
        if pnls:
            self.best_trade_pnl = max(pnls)
            self.worst_trade_pnl = min(pnls)
        
        # Profit Factor
        gross_profit = sum(p for p in pnls if p > 0)
        gross_loss = abs(sum(p for p in pnls if p < 0))
        
        if gross_loss > 0:
            self.profit_factor = gross_profit / gross_loss
        elif gross_profit > 0:
            self.profit_factor = float('inf')
        
        # Серии
        self._calculate_streaks()
        
        # Статистика по режимам
        self._calculate_regime_stats()
        
        # Статистика по стратегиям
        self._calculate_strategy_stats()
    
    def _calculate_streaks(self):
        """Рассчитать серии побед/поражений"""
        current_streak = 0
        max_win = 0
        max_loss = 0
        
        for trade in self.trades:
            if trade.result == TradeResult.WIN:
                if current_streak >= 0:
                    current_streak += 1
                else:
                    current_streak = 1
                max_win = max(max_win, current_streak)
            elif trade.result == TradeResult.LOSS:
                if current_streak <= 0:
                    current_streak -= 1
                else:
                    current_streak = -1
                max_loss = max(max_loss, abs(current_streak))
        
        self.max_win_streak = max_win
        self.max_loss_streak = max_loss
        self.current_streak = current_streak
    
    def _calculate_regime_stats(self):
        """Рассчитать статистику по режимам рынка"""
        for trade in self.trades:
            regime = trade.market_regime or "unknown"
            
            if regime not in self.regime_stats:
                self.regime_stats[regime] = {
                    "total": 0,
                    "wins": 0,
                    "losses": 0,
                    "pnl": 0.0,
                    "win_rate": 0.0
                }
            
            self.regime_stats[regime]["total"] += 1
            self.regime_stats[regime]["pnl"] += trade.pnl_percent
            
            if trade.result == TradeResult.WIN:
                self.regime_stats[regime]["wins"] += 1
            elif trade.result == TradeResult.LOSS:
                self.regime_stats[regime]["losses"] += 1
        
        # Рассчитываем win rate
        for regime, stats in self.regime_stats.items():
            if stats["total"] > 0:
                stats["win_rate"] = (stats["wins"] / stats["total"]) * 100
    
    def _calculate_strategy_stats(self):
        """Рассчитать статистику по стратегиям"""
        for trade in self.trades:
            for strategy_name, vote in trade.strategy_votes.items():
                if strategy_name not in self.strategy_stats:
                    self.strategy_stats[strategy_name] = {
                        "total_votes": 0,
                        "correct_direction": 0,
                        "wrong_direction": 0,
                        "neutral_votes": 0,
                        "accuracy": 0.0
                    }
                
                stats = self.strategy_stats[strategy_name]
                stats["total_votes"] += 1
                
                if vote == "NEUTRAL":
                    stats["neutral_votes"] += 1
                elif vote == trade.direction:
                    # Стратегия голосовала в направлении сделки
                    if trade.result == TradeResult.WIN:
                        stats["correct_direction"] += 1
                    else:
                        stats["wrong_direction"] += 1
                else:
                    # Стратегия голосовала против
                    if trade.result == TradeResult.LOSS:
                        stats["correct_direction"] += 1  # Была права что не идти
                    else:
                        stats["wrong_direction"] += 1  # Ошиблась
        
        # Рассчитываем accuracy
        for strategy_name, stats in self.strategy_stats.items():
            directional_votes = stats["correct_direction"] + stats["wrong_direction"]
            if directional_votes > 0:
                stats["accuracy"] = (stats["correct_direction"] / directional_votes) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "interval": self.interval,
            "parameters": {
                "check_interval_hours": self.check_interval_hours,
                "max_hold_hours": self.max_hold_hours,
                "sl_percent": self.sl_percent,
                "tp_percent": self.tp_percent,
                "min_score": self.min_score
            },
            "summary": {
                "total_trades": self.total_trades,
                "wins": self.wins,
                "losses": self.losses,
                "breakeven": self.breakeven,
                "timeout": self.timeout,
                "win_rate": round(self.win_rate, 1),
                "profit_factor": round(self.profit_factor, 2) if self.profit_factor != float('inf') else "∞",
                "total_pnl_percent": round(self.total_pnl_percent, 2),
                "avg_pnl_percent": round(self.avg_pnl_percent, 2),
                "best_trade_pnl": round(self.best_trade_pnl, 2),
                "worst_trade_pnl": round(self.worst_trade_pnl, 2),
                "max_win_streak": self.max_win_streak,
                "max_loss_streak": self.max_loss_streak
            },
            "regime_stats": self.regime_stats,
            "strategy_stats": self.strategy_stats,
            "brain_stats": self.brain_stats,
            "trades": [t.to_dict() for t in self.trades]
        }


class Backtester:
    """
    Главный движок бэктестинга
    
    Использует BrainAdapter для полноценного анализа через
    реальные модули и стратегии бота.
    """
    
    def __init__(
        self,
        symbol: str,
        data_file: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        check_interval_hours: int = 4,
        max_hold_hours: int = 24,
        sl_percent: float = 2.0,
        tp_percent: float = 4.0,
        min_score: int = 35,
        min_consensus_votes: int = 3,
        min_confidence: float = 0.5,
        cooldown_candles: int = 6,
        sl_atr: float = 2.0,
        tp_atr: float = 4.0,
        use_brain_sl_tp: bool = True,
        use_real_modules: bool = True,
        # Скальпинг параметры
        scalping_mode: bool = False,
        min_atr_percent: float = 0.1,
        max_atr_percent: float = 2.0
    ):
        """
        Args:
            symbol: Символ для тестирования
            data_file: Путь к файлу с данными
            start_date: Начало периода тестирования
            end_date: Конец периода тестирования
            check_interval_hours: Интервал проверки (каждые N часов)
            max_hold_hours: Максимальное время удержания позиции
            sl_percent: Stop Loss в процентах (по умолчанию 2.0%)
            tp_percent: Take Profit в процентах (по умолчанию 4.0%)
            min_score: Минимальный score для открытия сделки (по умолчанию 35)
            min_consensus_votes: Минимум голосов стратегий (по умолчанию 3)
            min_confidence: Минимальная уверенность (по умолчанию 0.5)
            cooldown_candles: Минимум свечей между сделками (по умолчанию 6)
            sl_atr: Множитель ATR для Stop Loss (по умолчанию 2.0)
            tp_atr: Множитель ATR для Take Profit (по умолчанию 4.0)
            use_brain_sl_tp: Использовать SL/TP от Brain
            use_real_modules: Использовать реальные модули бота
            scalping_mode: Режим скальпинга (процентные SL/TP)
            min_atr_percent: Минимальная волатильность для входа (%)
            max_atr_percent: Максимальная волатильность для входа (%)
        """
        self.symbol = symbol.upper()
        self.data_file = data_file
        
        # Параметры
        self.check_interval_hours = check_interval_hours
        self.max_hold_hours = max_hold_hours
        self.sl_percent = sl_percent
        self.tp_percent = tp_percent
        self.min_score = min_score
        self.min_consensus_votes = min_consensus_votes
        self.min_confidence = min_confidence
        self.cooldown_candles = cooldown_candles
        self.sl_atr = sl_atr
        self.tp_atr = tp_atr
        self.use_brain_sl_tp = use_brain_sl_tp
        self.use_real_modules = use_real_modules
        self.scalping_mode = scalping_mode
        self.min_atr_percent = min_atr_percent
        self.max_atr_percent = max_atr_percent
        
        # Инициализируем симулятор
        self.simulator = MarketSimulator(symbol, data_file)
        
        # Даты
        self.start_date = start_date or self.simulator.start_date
        self.end_date = end_date or self.simulator.end_date
        
        # Инициализируем провайдер данных и Brain Adapter
        self.data_provider = HistoricalDataProvider(
            klines=self.simulator.klines,
            interval=self.simulator.interval
        )
        
        self.brain = BrainAdapter(
            data_provider=self.data_provider,
            symbol=self.symbol,
            min_score=min_score,
            min_consensus_votes=min_consensus_votes,
            min_confidence=min_confidence,
            cooldown_candles=cooldown_candles,
            sl_atr_multiplier=sl_atr,
            tp_atr_multiplier=tp_atr,
            use_real_modules=use_real_modules,
            # Скальпинг параметры
            scalping_mode=scalping_mode,
            sl_percent=sl_percent,
            tp_percent=tp_percent,
            min_atr_percent=min_atr_percent,
            max_atr_percent=max_atr_percent
        )
        
        # Результаты
        self.results: Optional[BacktestResults] = None
        self._trade_counter = 0
        
        mode_str = "SCALPING" if scalping_mode else "SWING"
        logger.info(
            f"Backtester initialized: {symbol} | {mode_str} | "
            f"{self.start_date.date()} → {self.end_date.date()} | "
            f"min_score={min_score}, min_consensus={min_consensus_votes}, "
            f"cooldown={cooldown_candles}"
        )
    
    async def _analyze(self, current_time: datetime) -> Optional[BrainSignal]:
        """
        Анализ рынка через Brain Adapter с передачей current_index для cooldown
        
        Args:
            current_time: Текущее время симуляции
            
        Returns:
            BrainSignal или None
        """
        try:
            # Передаём current_index для работы cooldown фильтра
            return await self.brain.analyze(
                timestamp=current_time,
                current_index=self.simulator._current_idx
            )
        except Exception as e:
            logger.error(f"Brain analysis error: {e}")
            return None
    
    async def _execute_and_check(self, signal: BrainSignal, entry_time: datetime) -> Optional[BacktestTrade]:
        """
        Выполнить сделку и проверить результат
        
        Args:
            signal: Сигнал от Brain
            entry_time: Время входа
            
        Returns:
            BacktestTrade или None
        """
        if signal is None:
            return None
        
        entry_price = signal.entry_price
        
        # Используем SL/TP от Brain или свои
        if self.use_brain_sl_tp and signal.stop_loss and signal.take_profit:
            stop_loss = signal.stop_loss
            take_profit = signal.take_profit
        else:
            # Fallback SL/TP
            if signal.direction == "LONG":
                stop_loss = entry_price * (1 - self.sl_percent / 100)
                take_profit = entry_price * (1 + self.tp_percent / 100)
            else:
                stop_loss = entry_price * (1 + self.sl_percent / 100)
                take_profit = entry_price * (1 - self.tp_percent / 100)
        
        # Создаём сделку
        self._trade_counter += 1
        trade = BacktestTrade(
            id=self._trade_counter,
            timestamp=entry_time,
            symbol=self.symbol,
            direction=signal.direction,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            score=signal.score,
            confidence=signal.confidence,
            market_regime=signal.market_regime,
            consensus_type=signal.consensus_type,
            strategy_votes=signal.strategies_voted.copy(),
            reasons=signal.reasons.copy(),
            indicators=signal.indicators.copy()
        )
        
        # Проверяем результат
        price_range = self.simulator.get_price_range(self.max_hold_hours)
        
        if price_range is None:
            return None
        
        min_price = price_range["min"]
        max_price = price_range["max"]
        final_price = price_range["close"]
        
        # Проверяем SL/TP
        if signal.direction == "LONG":
            if min_price <= stop_loss:
                trade.exit_price = stop_loss
                trade.pnl_percent = ((stop_loss - entry_price) / entry_price) * 100
                trade.result = TradeResult.LOSS
                trade.exit_reason = "Stop Loss"
            elif max_price >= take_profit:
                trade.exit_price = take_profit
                trade.pnl_percent = ((take_profit - entry_price) / entry_price) * 100
                trade.result = TradeResult.WIN
                trade.exit_reason = "Take Profit"
            else:
                trade.exit_price = final_price
                trade.pnl_percent = ((final_price - entry_price) / entry_price) * 100
                if trade.pnl_percent > 0.5:
                    trade.result = TradeResult.WIN
                elif trade.pnl_percent < -0.5:
                    trade.result = TradeResult.LOSS
                else:
                    trade.result = TradeResult.BREAKEVEN
                trade.exit_reason = "Timeout"
        else:  # SHORT
            if max_price >= stop_loss:
                trade.exit_price = stop_loss
                trade.pnl_percent = ((entry_price - stop_loss) / entry_price) * 100
                trade.result = TradeResult.LOSS
                trade.exit_reason = "Stop Loss"
            elif min_price <= take_profit:
                trade.exit_price = take_profit
                trade.pnl_percent = ((entry_price - take_profit) / entry_price) * 100
                trade.result = TradeResult.WIN
                trade.exit_reason = "Take Profit"
            else:
                trade.exit_price = final_price
                trade.pnl_percent = ((entry_price - final_price) / entry_price) * 100
                if trade.pnl_percent > 0.5:
                    trade.result = TradeResult.WIN
                elif trade.pnl_percent < -0.5:
                    trade.result = TradeResult.LOSS
                else:
                    trade.result = TradeResult.BREAKEVEN
                trade.exit_reason = "Timeout"
        
        trade.exit_timestamp = entry_time + timedelta(hours=self.max_hold_hours)
        trade.hold_hours = self.max_hold_hours
        
        return trade
    
    async def run(self, verbose: bool = True) -> BacktestResults:
        """
        Запустить бэктест
        
        Args:
            verbose: Выводить прогресс
            
        Returns:
            BacktestResults
        """
        results = BacktestResults(
            symbol=self.symbol,
            start_date=self.start_date,
            end_date=self.end_date,
            interval=self.simulator.interval,
            check_interval_hours=self.check_interval_hours,
            max_hold_hours=self.max_hold_hours,
            sl_percent=self.sl_percent,
            tp_percent=self.tp_percent,
            min_score=self.min_score
        )
        
        if verbose:
            print(f"\n🚀 Запуск бэктеста {self.symbol} с Decision Brain + ЖЁСТКИЕ ФИЛЬТРЫ")
            print(f"   Период: {self.start_date.date()} → {self.end_date.date()}")
            print(f"   Параметры: check={self.check_interval_hours}h, hold={self.max_hold_hours}h")
            print(f"   ┌─────────────────────────────────────────────────────")
            print(f"   │ ФИЛЬТРЫ:")
            print(f"   │  • Min Score: ±{self.min_score}")
            print(f"   │  • Min Consensus: {self.min_consensus_votes}/5 стратегий")
            print(f"   │  • Min Confidence: {self.min_confidence}")
            print(f"   │  • Cooldown: {self.cooldown_candles} свечей между сделками")
            print(f"   │  • SL/TP ATR: {self.sl_atr}x / {self.tp_atr}x")
            print(f"   │  • Fallback SL/TP: {self.sl_percent}% / {self.tp_percent}%")
            print(f"   │  • Real Modules: {self.use_real_modules}")
            print(f"   └─────────────────────────────────────────────────────")
            print()
        
        # Устанавливаем начальное время
        self.simulator.set_time(self.start_date)
        
        # Синхронизируем data_provider
        self.data_provider.set_time(self.simulator._current_idx)
        
        # Определяем шаг (в свечах)
        interval_minutes = {
            "1m": 1, "5m": 5, "15m": 15, "30m": 30,
            "1h": 60, "2h": 120, "4h": 240, "6h": 360,
            "12h": 720, "1d": 1440
        }
        minutes = interval_minutes.get(self.simulator.interval, 60)
        candles_per_check = max(1, (self.check_interval_hours * 60) // minutes)
        
        iteration = 0
        last_progress = 0
        
        while self.simulator.has_more_data():
            iteration += 1
            current_time = self.simulator.get_current_time()
            
            if current_time and current_time > self.end_date:
                break
            
            # Синхронизируем data_provider с симулятором
            self.data_provider.set_time(self.simulator._current_idx)
            
            # Показываем прогресс
            progress = self.simulator.get_progress()
            if verbose and progress - last_progress >= 10:
                print(f"   📊 Прогресс: {progress:.0f}% ({len(results.trades)} сделок)")
                last_progress = progress
            
            # Проверяем что достаточно данных
            if self.simulator._current_idx < 50:
                self.simulator.advance(candles_per_check)
                continue
            
            # Анализируем через Brain
            signal = await self._analyze(current_time)
            
            # Пробуем открыть сделку
            if signal is not None and current_time:
                trade = await self._execute_and_check(signal, current_time)
                
                if trade:
                    results.trades.append(trade)
                    
                    if verbose:
                        emoji = "✅" if trade.result == TradeResult.WIN else "❌" if trade.result == TradeResult.LOSS else "⏱️"
                        regime_short = trade.market_regime[:8] if trade.market_regime else "?"
                        print(
                            f"{emoji} #{trade.id:3d} | {trade.timestamp.strftime('%Y-%m-%d %H:%M')} | "
                            f"{trade.direction:5s} | ${trade.entry_price:,.0f} → ${trade.exit_price:,.0f} | "
                            f"{trade.pnl_percent:+.2f}% | {trade.exit_reason:8s} | "
                            f"Score: {trade.score:+.0f} | {regime_short}"
                        )
            
            # Продвигаем время
            if not self.simulator.advance(candles_per_check):
                break
        
        # Сохраняем статистику Brain
        results.brain_stats = self.brain.get_stats()
        
        # Рассчитываем итоговые метрики
        results.calculate()
        self.results = results
        
        if verbose:
            print(f"\n   ✅ Бэктест завершён: {len(results.trades)} сделок")
        
        return results


# Утилита для быстрого запуска
async def run_brain_backtest(
    symbol: str,
    data_file: str,
    **kwargs
) -> BacktestResults:
    """
    Запустить бэктест с Decision Brain
    
    Args:
        symbol: Символ
        data_file: Путь к данным
        **kwargs: Параметры для Backtester
        
    Returns:
        BacktestResults
    """
    backtester = Backtester(symbol, data_file, **kwargs)
    return await backtester.run()
