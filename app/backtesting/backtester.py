"""
Backtester - главный движок бэктестинга
"""

import asyncio
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum

from .market_simulator import MarketSimulator

logger = logging.getLogger(__name__)


class TradeResult(str, Enum):
    """Результат сделки"""
    WIN = "WIN"
    LOSS = "LOSS"
    BREAKEVEN = "BREAKEVEN"
    TIMEOUT = "TIMEOUT"


@dataclass
class BacktestTrade:
    """Сделка в бэктесте"""
    id: int
    timestamp: datetime
    symbol: str
    direction: str  # LONG / SHORT
    entry_price: float
    stop_loss: float
    take_profit: float
    score: float
    confidence: float
    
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
            "trades": [t.to_dict() for t in self.trades]
        }


class Backtester:
    """
    Главный движок бэктестинга
    
    Использует существующие модули анализа для генерации сигналов
    и проверяет их на исторических данных.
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
        min_score: int = 25
    ):
        """
        Args:
            symbol: Символ для тестирования
            data_file: Путь к файлу с данными
            start_date: Начало периода тестирования
            end_date: Конец периода тестирования
            check_interval_hours: Интервал проверки (каждые N часов)
            max_hold_hours: Максимальное время удержания позиции
            sl_percent: Stop Loss в процентах
            tp_percent: Take Profit в процентах
            min_score: Минимальный score для открытия сделки
        """
        self.symbol = symbol.upper()
        self.data_file = data_file
        
        # Параметры
        self.check_interval_hours = check_interval_hours
        self.max_hold_hours = max_hold_hours
        self.sl_percent = sl_percent
        self.tp_percent = tp_percent
        self.min_score = min_score
        
        # Инициализируем симулятор
        self.simulator = MarketSimulator(symbol, data_file)
        
        # Даты
        self.start_date = start_date or self.simulator.start_date
        self.end_date = end_date or self.simulator.end_date
        
        # Для анализа
        self._technical_module = None
        
        # Результаты
        self.results: Optional[BacktestResults] = None
        self._trade_counter = 0
    
    async def _get_technical_module(self):
        """Ленивая загрузка TechnicalModule"""
        if self._technical_module is None:
            try:
                from app.modules.technical import TechnicalModule
                self._technical_module = TechnicalModule()
            except ImportError:
                logger.warning("TechnicalModule не найден, используем упрощённый анализ")
                self._technical_module = None
        return self._technical_module
    
    async def _analyze(self, closes: List[float], highs: List[float], lows: List[float], volumes: List[float]) -> Dict[str, Any]:
        """
        Анализ рынка
        
        Args:
            closes, highs, lows, volumes: Ценовые данные
            
        Returns:
            Dict с score, confidence, direction
        """
        technical = await self._get_technical_module()
        
        if technical is not None:
            try:
                # Используем TechnicalModule
                signal = await technical.analyze_raw(
                    symbol=self.symbol,
                    closes=closes,
                    highs=highs,
                    lows=lows,
                    volumes=volumes
                )
                
                return {
                    "score": signal.get("score", 0),
                    "confidence": signal.get("confidence", 0.5),
                    "direction": "LONG" if signal.get("score", 0) > 0 else "SHORT"
                }
            except Exception as e:
                logger.debug(f"TechnicalModule error: {e}")
        
        # Упрощённый анализ если модуль недоступен
        return await self._simple_analysis(closes, highs, lows, volumes)
    
    async def _simple_analysis(self, closes: List[float], highs: List[float], lows: List[float], volumes: List[float]) -> Dict[str, Any]:
        """
        Упрощённый технический анализ
        
        Использует RSI и скользящие средние
        """
        if len(closes) < 50:
            return {"score": 0, "confidence": 0.3, "direction": "NEUTRAL"}
        
        # RSI (14)
        rsi = self._calculate_rsi(closes, 14)
        
        # EMAs
        ema_9 = self._calculate_ema(closes, 9)
        ema_21 = self._calculate_ema(closes, 21)
        ema_50 = self._calculate_ema(closes, 50)
        
        current_price = closes[-1]
        
        score = 0
        
        # RSI сигналы
        if rsi < 30:
            score += 30  # Перепроданность - бычий
        elif rsi < 40:
            score += 15
        elif rsi > 70:
            score -= 30  # Перекупленность - медвежий
        elif rsi > 60:
            score -= 15
        
        # EMA тренд
        if ema_9 > ema_21 > ema_50:
            score += 25  # Бычий тренд
        elif ema_9 < ema_21 < ema_50:
            score -= 25  # Медвежий тренд
        
        # Позиция цены относительно EMA
        if current_price > ema_21:
            score += 10
        else:
            score -= 10
        
        # Momentum (сравнение с ценой 10 свечей назад)
        if len(closes) > 10:
            momentum = (current_price - closes[-10]) / closes[-10] * 100
            if momentum > 2:
                score += 15
            elif momentum < -2:
                score -= 15
        
        # Ограничиваем score
        score = max(-100, min(100, score))
        
        # Confidence на основе RSI экстремумов
        confidence = 0.5
        if rsi < 20 or rsi > 80:
            confidence = 0.75
        elif rsi < 30 or rsi > 70:
            confidence = 0.65
        
        direction = "LONG" if score > 0 else "SHORT" if score < 0 else "NEUTRAL"
        
        return {
            "score": score,
            "confidence": confidence,
            "direction": direction,
            "rsi": rsi,
            "ema_9": ema_9,
            "ema_21": ema_21
        }
    
    def _calculate_rsi(self, closes: List[float], period: int = 14) -> float:
        """Рассчитать RSI"""
        if len(closes) < period + 1:
            return 50.0
        
        deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
        
        gains = [d if d > 0 else 0 for d in deltas[-period:]]
        losses = [-d if d < 0 else 0 for d in deltas[-period:]]
        
        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    def _calculate_ema(self, data: List[float], period: int) -> float:
        """Рассчитать EMA"""
        if len(data) < period:
            return data[-1] if data else 0
        
        multiplier = 2 / (period + 1)
        ema = sum(data[:period]) / period  # SMA для начала
        
        for price in data[period:]:
            ema = (price - ema) * multiplier + ema
        
        return ema
    
    async def _execute_and_check(self, analysis: Dict, entry_time: datetime) -> Optional[BacktestTrade]:
        """
        Выполнить сделку и проверить результат
        
        Args:
            analysis: Результат анализа
            entry_time: Время входа
            
        Returns:
            BacktestTrade или None
        """
        score = analysis.get("score", 0)
        direction = analysis.get("direction", "NEUTRAL")
        confidence = analysis.get("confidence", 0.5)
        
        # Проверяем минимальный score
        if abs(score) < self.min_score:
            return None
        
        if direction == "NEUTRAL":
            return None
        
        entry_price = self.simulator.get_current_price()
        
        # Рассчитываем SL и TP
        if direction == "LONG":
            stop_loss = entry_price * (1 - self.sl_percent / 100)
            take_profit = entry_price * (1 + self.tp_percent / 100)
        else:  # SHORT
            stop_loss = entry_price * (1 + self.sl_percent / 100)
            take_profit = entry_price * (1 - self.tp_percent / 100)
        
        # Создаём сделку
        self._trade_counter += 1
        trade = BacktestTrade(
            id=self._trade_counter,
            timestamp=entry_time,
            symbol=self.symbol,
            direction=direction,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            score=score,
            confidence=confidence
        )
        
        # Проверяем результат
        price_range = self.simulator.get_price_range(self.max_hold_hours)
        
        if price_range is None:
            # Нет данных о будущем - пропускаем
            return None
        
        min_price = price_range["min"]
        max_price = price_range["max"]
        final_price = price_range["close"]
        
        # Проверяем SL/TP
        if direction == "LONG":
            if min_price <= stop_loss:
                # Сработал SL
                trade.exit_price = stop_loss
                trade.pnl_percent = -self.sl_percent
                trade.result = TradeResult.LOSS
                trade.exit_reason = "Stop Loss"
            elif max_price >= take_profit:
                # Сработал TP
                trade.exit_price = take_profit
                trade.pnl_percent = self.tp_percent
                trade.result = TradeResult.WIN
                trade.exit_reason = "Take Profit"
            else:
                # Таймаут - закрываем по текущей цене
                trade.exit_price = final_price
                trade.pnl_percent = ((final_price - entry_price) / entry_price) * 100
                trade.result = TradeResult.TIMEOUT if abs(trade.pnl_percent) > 0.1 else TradeResult.BREAKEVEN
                trade.exit_reason = "Timeout"
        else:  # SHORT
            if max_price >= stop_loss:
                # Сработал SL
                trade.exit_price = stop_loss
                trade.pnl_percent = -self.sl_percent
                trade.result = TradeResult.LOSS
                trade.exit_reason = "Stop Loss"
            elif min_price <= take_profit:
                # Сработал TP
                trade.exit_price = take_profit
                trade.pnl_percent = self.tp_percent
                trade.result = TradeResult.WIN
                trade.exit_reason = "Take Profit"
            else:
                # Таймаут
                trade.exit_price = final_price
                trade.pnl_percent = ((entry_price - final_price) / entry_price) * 100
                trade.result = TradeResult.TIMEOUT if abs(trade.pnl_percent) > 0.1 else TradeResult.BREAKEVEN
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
            print(f"\n🚀 Запуск бэктеста {self.symbol}")
            print(f"   Период: {self.start_date.date()} → {self.end_date.date()}")
            print(f"   Параметры: check={self.check_interval_hours}h, hold={self.max_hold_hours}h, SL={self.sl_percent}%, TP={self.tp_percent}%")
            print()
        
        # Устанавливаем начальное время
        self.simulator.set_time(self.start_date)
        
        # Определяем шаг (в свечах)
        interval_minutes = {
            "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440
        }
        candles_per_check = (self.check_interval_hours * 60) // interval_minutes.get(self.simulator.interval, 60)
        candles_per_check = max(1, candles_per_check)
        
        iteration = 0
        
        while self.simulator.has_more_data():
            iteration += 1
            current_time = self.simulator.get_current_time()
            
            if current_time and current_time > self.end_date:
                break
            
            # Получаем данные для анализа
            ohlcv = self.simulator.get_ohlcv(200)
            
            if len(ohlcv["close"]) < 50:
                self.simulator.advance(candles_per_check)
                continue
            
            # Анализируем
            analysis = await self._analyze(
                ohlcv["close"],
                ohlcv["high"],
                ohlcv["low"],
                ohlcv["volume"]
            )
            
            # Пробуем открыть сделку
            if current_time:
                trade = await self._execute_and_check(analysis, current_time)
                
                if trade:
                    results.trades.append(trade)
                    
                    if verbose:
                        emoji = "✅" if trade.result == TradeResult.WIN else "❌" if trade.result == TradeResult.LOSS else "⏱️"
                        print(
                            f"{emoji} #{trade.id:3d} | {trade.timestamp.strftime('%Y-%m-%d %H:%M')} | "
                            f"{trade.direction:5s} | ${trade.entry_price:,.0f} → ${trade.exit_price:,.0f} | "
                            f"{trade.pnl_percent:+.2f}% | {trade.exit_reason}"
                        )
            
            # Продвигаем время
            if not self.simulator.advance(candles_per_check):
                break
        
        # Рассчитываем итоговые метрики
        results.calculate()
        self.results = results
        
        return results


# Упрощённый анализ для standalone использования
async def run_simple_backtest(
    symbol: str,
    data_file: str,
    **kwargs
) -> BacktestResults:
    """
    Запустить простой бэктест
    
    Args:
        symbol: Символ
        data_file: Путь к данным
        **kwargs: Параметры для Backtester
        
    Returns:
        BacktestResults
    """
    backtester = Backtester(symbol, data_file, **kwargs)
    return await backtester.run()
