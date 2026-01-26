"""
Автоматический оптимизатор стратегий.
Перебирает все комбинации индикаторов и находит лучшие.

Цель:
- Win Rate 60%+
- Минимум 5-6 сделок в день (1800+ в год)
- Протестировать ВСЕ популярные индикаторы
"""

import json
import os
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Callable, Optional
from datetime import datetime


@dataclass
class StrategyResult:
    """Результат тестирования одной стратегии"""
    name: str
    params: Dict = field(default_factory=dict)
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    win_rate: float = 0.0
    total_pnl: float = 0.0
    avg_trade_pnl: float = 0.0
    trades_per_day: float = 0.0
    max_drawdown: float = 0.0
    profit_factor: float = 0.0
    direction: str = "LONG"


class StrategyOptimizer:
    """
    Перебирает все стратегии и параметры.
    Находит лучшие комбинации для скальпинга.
    """
    
    def __init__(self, data_file: str):
        """
        Args:
            data_file: Путь к JSON файлу с данными (5m свечи)
        """
        with open(data_file, "r") as f:
            data = json.load(f)
        
        # Поддержка разных форматов
        if isinstance(data, dict) and "klines" in data:
            self.klines = data["klines"]
        elif isinstance(data, list):
            self.klines = data
        else:
            raise ValueError("Неизвестный формат данных")
        
        self.symbol = data.get("symbol", "UNKNOWN") if isinstance(data, dict) else "UNKNOWN"
        
        print(f"📊 Загружено {len(self.klines):,} свечей для {self.symbol}")
        
        # Параметры тестирования (скальпинг)
        self.tp_percent = 1.0      # Take Profit 1%
        self.sl_percent = 0.5      # Stop Loss 0.5% (R:R = 1:2)
        self.min_candles = 200     # Минимум свечей для индикаторов
        self.max_hold = 60         # Максимум 60 свечей = 5 часов на 5m
        self.cooldown = 3          # Cooldown 3 свечи = 15 минут
        
        # Результаты
        self.results: List[StrategyResult] = []
        
        # Кэш индикаторов для ускорения
        self._cache = {}
    
    def run_all_tests(self) -> List[StrategyResult]:
        """Запускает все тесты"""
        
        print("\n" + "="*70)
        print("🔬 ЗАПУСК ОПТИМИЗАТОРА СТРАТЕГИЙ")
        print("="*70)
        print(f"   TP: {self.tp_percent}% | SL: {self.sl_percent}% | R:R = 1:{self.tp_percent/self.sl_percent:.1f}")
        print(f"   Max hold: {self.max_hold} свечей | Cooldown: {self.cooldown} свечей")
        
        # Очищаем кэш и результаты
        self._cache = {}
        self.results = []
        
        # 1. Тестируем одиночные индикаторы
        print("\n📊 [1/4] Тестирование одиночных индикаторов...")
        self._test_single_indicators()
        print(f"   ✅ Протестировано {len(self.results)} стратегий")
        
        # 2. Тестируем комбинации из 2 индикаторов
        print("\n📊 [2/4] Тестирование комбинаций из 2 индикаторов...")
        count_before = len(self.results)
        self._test_two_indicator_combos()
        print(f"   ✅ Добавлено {len(self.results) - count_before} стратегий")
        
        # 3. Тестируем комбинации из 3 индикаторов
        print("\n📊 [3/4] Тестирование комбинаций из 3 индикаторов...")
        count_before = len(self.results)
        self._test_triple_combos()
        print(f"   ✅ Добавлено {len(self.results) - count_before} стратегий")
        
        # 4. Тестируем паттерны
        print("\n📊 [4/4] Тестирование ценовых паттернов...")
        count_before = len(self.results)
        self._test_patterns()
        print(f"   ✅ Добавлено {len(self.results) - count_before} стратегий")
        
        # Сортируем по Win Rate
        self.results.sort(key=lambda x: (x.win_rate, x.total_pnl), reverse=True)
        
        print(f"\n✅ ВСЕГО ПРОТЕСТИРОВАНО: {len(self.results)} стратегий")
        
        return self.results
    
    def _test_single_indicators(self):
        """Тестирует каждый индикатор отдельно"""
        
        # === RSI ===
        for period in [5, 7, 9, 14, 21]:
            for threshold in [20, 25, 30, 35, 40]:
                # RSI oversold → LONG
                self._add_result(self._backtest(
                    name=f"RSI({period}) < {threshold}",
                    signal_func=lambda i, p=period, t=threshold: self._rsi_oversold(i, p, t),
                    direction="LONG"
                ))
                
                # RSI overbought → SHORT
                self._add_result(self._backtest(
                    name=f"RSI({period}) > {100-threshold}",
                    signal_func=lambda i, p=period, t=100-threshold: self._rsi_overbought(i, p, t),
                    direction="SHORT"
                ))
        
        # === EMA Crossover ===
        for fast, slow in [(5, 13), (8, 21), (9, 21), (12, 26), (20, 50), (9, 50)]:
            self._add_result(self._backtest(
                name=f"EMA({fast}) cross UP EMA({slow})",
                signal_func=lambda i, f=fast, s=slow: self._ema_cross_up(i, f, s),
                direction="LONG"
            ))
            
            self._add_result(self._backtest(
                name=f"EMA({fast}) cross DOWN EMA({slow})",
                signal_func=lambda i, f=fast, s=slow: self._ema_cross_down(i, f, s),
                direction="SHORT"
            ))
        
        # === Bollinger Bands ===
        for period in [20, 30]:
            for std in [1.5, 2.0, 2.5, 3.0]:
                self._add_result(self._backtest(
                    name=f"BB({period},{std}) touch lower",
                    signal_func=lambda i, p=period, s=std: self._bb_lower_touch(i, p, s),
                    direction="LONG"
                ))
                
                self._add_result(self._backtest(
                    name=f"BB({period},{std}) touch upper",
                    signal_func=lambda i, p=period, s=std: self._bb_upper_touch(i, p, s),
                    direction="SHORT"
                ))
        
        # === MACD ===
        for fast, slow, signal in [(12, 26, 9), (8, 17, 9), (5, 13, 8), (5, 35, 5)]:
            self._add_result(self._backtest(
                name=f"MACD({fast},{slow},{signal}) cross UP",
                signal_func=lambda i, f=fast, s=slow, sig=signal: self._macd_cross_up(i, f, s, sig),
                direction="LONG"
            ))
            
            self._add_result(self._backtest(
                name=f"MACD({fast},{slow},{signal}) cross DOWN",
                signal_func=lambda i, f=fast, s=slow, sig=signal: self._macd_cross_down(i, f, s, sig),
                direction="SHORT"
            ))
        
        # === Stochastic ===
        for k, d in [(14, 3), (9, 3), (5, 3), (21, 7)]:
            for threshold in [15, 20, 25, 30]:
                self._add_result(self._backtest(
                    name=f"Stoch({k},{d}) < {threshold}",
                    signal_func=lambda i, kp=k, dp=d, t=threshold: self._stoch_oversold(i, kp, dp, t),
                    direction="LONG"
                ))
                
                self._add_result(self._backtest(
                    name=f"Stoch({k},{d}) > {100-threshold}",
                    signal_func=lambda i, kp=k, dp=d, t=100-threshold: self._stoch_overbought(i, kp, dp, t),
                    direction="SHORT"
                ))
        
        # === Volume Spike ===
        for mult in [1.5, 2.0, 2.5, 3.0]:
            self._add_result(self._backtest(
                name=f"Volume > {mult}x avg + green",
                signal_func=lambda i, m=mult: self._volume_spike_long(i, m),
                direction="LONG"
            ))
            
            self._add_result(self._backtest(
                name=f"Volume > {mult}x avg + red",
                signal_func=lambda i, m=mult: self._volume_spike_short(i, m),
                direction="SHORT"
            ))
        
        # === Price vs EMA ===
        for period in [9, 21, 50, 100, 200]:
            self._add_result(self._backtest(
                name=f"Price touch EMA({period}) bounce UP",
                signal_func=lambda i, p=period: self._price_touch_ema_long(i, p),
                direction="LONG"
            ))
            
            self._add_result(self._backtest(
                name=f"Price touch EMA({period}) bounce DOWN",
                signal_func=lambda i, p=period: self._price_touch_ema_short(i, p),
                direction="SHORT"
            ))
        
        # === Williams %R ===
        for period in [14, 21]:
            for threshold in [80, 85, 90]:
                self._add_result(self._backtest(
                    name=f"Williams%R({period}) < -{threshold}",
                    signal_func=lambda i, p=period, t=-threshold: self._williams_oversold(i, p, t),
                    direction="LONG"
                ))
        
        # === CCI ===
        for period in [14, 20]:
            for threshold in [100, 150, 200]:
                self._add_result(self._backtest(
                    name=f"CCI({period}) < -{threshold}",
                    signal_func=lambda i, p=period, t=-threshold: self._cci_oversold(i, p, t),
                    direction="LONG"
                ))
    
    def _test_two_indicator_combos(self):
        """Тестирует комбинации из 2 индикаторов"""
        
        # === RSI + EMA ===
        for rsi_period in [7, 14]:
            for rsi_thresh in [30, 35, 40]:
                for ema in [21, 50]:
                    self._add_result(self._backtest(
                        name=f"RSI({rsi_period})<{rsi_thresh} + Price>EMA({ema})",
                        signal_func=lambda i, rp=rsi_period, rt=rsi_thresh, e=ema: 
                            self._rsi_oversold(i, rp, rt) and self._price_above_ema(i, e),
                        direction="LONG"
                    ))
        
        # === RSI + Bollinger ===
        for rsi_thresh in [30, 35, 40]:
            for bb_std in [2.0, 2.5]:
                self._add_result(self._backtest(
                    name=f"RSI(14)<{rsi_thresh} + BB(20,{bb_std}) lower",
                    signal_func=lambda i, rt=rsi_thresh, bs=bb_std: 
                        self._rsi_oversold(i, 14, rt) and self._bb_lower_touch(i, 20, bs),
                    direction="LONG"
                ))
        
        # === RSI + Volume ===
        for rsi_thresh in [30, 35, 40]:
            for vol_mult in [1.5, 2.0, 2.5]:
                self._add_result(self._backtest(
                    name=f"RSI(14)<{rsi_thresh} + Vol>{vol_mult}x",
                    signal_func=lambda i, rt=rsi_thresh, vm=vol_mult: 
                        self._rsi_oversold(i, 14, rt) and self._volume_above_avg(i, vm),
                    direction="LONG"
                ))
        
        # === RSI + Stochastic ===
        for rsi_thresh in [35, 40, 45]:
            for stoch_thresh in [20, 25, 30]:
                self._add_result(self._backtest(
                    name=f"RSI(14)<{rsi_thresh} + Stoch(14,3)<{stoch_thresh}",
                    signal_func=lambda i, rt=rsi_thresh, st=stoch_thresh: 
                        self._rsi_oversold(i, 14, rt) and self._stoch_oversold(i, 14, 3, st),
                    direction="LONG"
                ))
        
        # === RSI + MACD ===
        for rsi_thresh in [35, 40]:
            self._add_result(self._backtest(
                name=f"RSI(14)<{rsi_thresh} + MACD turning UP",
                signal_func=lambda i, rt=rsi_thresh: 
                    self._rsi_oversold(i, 14, rt) and self._macd_turning_up(i),
                direction="LONG"
            ))
        
        # === BB + Volume ===
        for bb_std in [2.0, 2.5]:
            for vol_mult in [1.5, 2.0]:
                self._add_result(self._backtest(
                    name=f"BB(20,{bb_std}) lower + Vol>{vol_mult}x",
                    signal_func=lambda i, bs=bb_std, vm=vol_mult: 
                        self._bb_lower_touch(i, 20, bs) and self._volume_above_avg(i, vm),
                    direction="LONG"
                ))
        
        # === EMA Stack ===
        for fast, mid, slow in [(9, 21, 50), (5, 13, 34), (8, 21, 55)]:
            self._add_result(self._backtest(
                name=f"EMA({fast})>EMA({mid})>EMA({slow}) + pullback to EMA{mid}",
                signal_func=lambda i, f=fast, m=mid, s=slow: self._ema_stack_pullback(i, f, m, s),
                direction="LONG"
            ))
        
        # === Stochastic + MACD ===
        for stoch_thresh in [20, 25, 30]:
            self._add_result(self._backtest(
                name=f"Stoch(14,3)<{stoch_thresh} + MACD cross UP",
                signal_func=lambda i, st=stoch_thresh: 
                    self._stoch_oversold(i, 14, 3, st) and self._macd_cross_up(i, 12, 26, 9),
                direction="LONG"
            ))
        
        # === EMA + Volume ===
        for ema_period in [21, 50]:
            for vol_mult in [1.5, 2.0]:
                self._add_result(self._backtest(
                    name=f"Price touch EMA({ema_period}) + Vol>{vol_mult}x",
                    signal_func=lambda i, e=ema_period, vm=vol_mult: 
                        self._price_touch_ema_long(i, e) and self._volume_above_avg(i, vm),
                    direction="LONG"
                ))
    
    def _test_triple_combos(self):
        """Тестирует комбинации из 3 индикаторов"""
        
        # === RSI + BB + Volume ===
        for rsi_thresh in [30, 35, 40]:
            for vol_mult in [1.5, 2.0]:
                self._add_result(self._backtest(
                    name=f"RSI<{rsi_thresh} + BB lower + Vol>{vol_mult}x",
                    signal_func=lambda i, rt=rsi_thresh, vm=vol_mult: 
                        self._rsi_oversold(i, 14, rt) and 
                        self._bb_lower_touch(i, 20, 2.0) and 
                        self._volume_above_avg(i, vm),
                    direction="LONG"
                ))
        
        # === RSI + Stochastic + EMA ===
        for rsi_thresh in [35, 40]:
            for stoch_thresh in [25, 30]:
                self._add_result(self._backtest(
                    name=f"RSI<{rsi_thresh} + Stoch<{stoch_thresh} + Price>EMA50",
                    signal_func=lambda i, rt=rsi_thresh, st=stoch_thresh: 
                        self._rsi_oversold(i, 14, rt) and 
                        self._stoch_oversold(i, 14, 3, st) and 
                        self._price_above_ema(i, 50),
                    direction="LONG"
                ))
        
        # === RSI + MACD + Volume ===
        for rsi_thresh in [35, 40]:
            self._add_result(self._backtest(
                name=f"RSI<{rsi_thresh} + MACD UP + Vol>1.5x",
                signal_func=lambda i, rt=rsi_thresh: 
                    self._rsi_oversold(i, 14, rt) and 
                    self._macd_turning_up(i) and 
                    self._volume_above_avg(i, 1.5),
                direction="LONG"
            ))
        
        # === BB + Stochastic + Green candle ===
        for stoch_thresh in [20, 25, 30]:
            self._add_result(self._backtest(
                name=f"BB lower + Stoch<{stoch_thresh} + green candle",
                signal_func=lambda i, st=stoch_thresh: 
                    self._bb_lower_touch(i, 20, 2.0) and 
                    self._stoch_oversold(i, 14, 3, st) and 
                    self._is_green_candle(i),
                direction="LONG"
            ))
        
        # === EMA trend + RSI + Volume ===
        for rsi_thresh in [35, 40, 45]:
            self._add_result(self._backtest(
                name=f"EMA21>EMA50 + RSI<{rsi_thresh} + Vol>1.5x",
                signal_func=lambda i, rt=rsi_thresh: 
                    self._ema_bullish(i, 21, 50) and 
                    self._rsi_oversold(i, 14, rt) and 
                    self._volume_above_avg(i, 1.5),
                direction="LONG"
            ))
    
    def _test_patterns(self):
        """Тестирует ценовые паттерны"""
        
        # === Pullback to EMA in uptrend ===
        for ema in [21, 50]:
            self._add_result(self._backtest(
                name=f"Pullback to EMA({ema}) in uptrend",
                signal_func=lambda i, e=ema: self._pullback_to_ema(i, e),
                direction="LONG"
            ))
        
        # === Bounce from support ===
        for lookback in [20, 30, 50]:
            self._add_result(self._backtest(
                name=f"Bounce from {lookback}-bar support",
                signal_func=lambda i, l=lookback: self._bounce_from_support(i, l),
                direction="LONG"
            ))
        
        # === Breakout ===
        for period in [20, 50]:
            self._add_result(self._backtest(
                name=f"Breakout above {period}-bar high",
                signal_func=lambda i, p=period: self._breakout_high(i, p),
                direction="LONG"
            ))
            
            self._add_result(self._backtest(
                name=f"Breakdown below {period}-bar low",
                signal_func=lambda i, p=period: self._breakdown_low(i, p),
                direction="SHORT"
            ))
        
        # === RSI Divergence ===
        self._add_result(self._backtest(
            name="Bullish RSI divergence",
            signal_func=lambda i: self._bullish_divergence(i),
            direction="LONG"
        ))
        
        self._add_result(self._backtest(
            name="Bearish RSI divergence",
            signal_func=lambda i: self._bearish_divergence(i),
            direction="SHORT"
        ))
        
        # === Double bottom ===
        self._add_result(self._backtest(
            name="Double bottom pattern",
            signal_func=lambda i: self._double_bottom(i),
            direction="LONG"
        ))
        
        # === Green after N red ===
        for num_reds in [2, 3, 4]:
            self._add_result(self._backtest(
                name=f"Green after {num_reds} red + RSI<40",
                signal_func=lambda i, n=num_reds: self._reversal_after_reds(i, n),
                direction="LONG"
            ))
        
        # === Hammer candle ===
        self._add_result(self._backtest(
            name="Hammer candle + RSI<45",
            signal_func=lambda i: self._hammer_candle(i) and self._rsi_oversold(i, 14, 45),
            direction="LONG"
        ))
        
        # === Engulfing pattern ===
        self._add_result(self._backtest(
            name="Bullish engulfing + RSI<45",
            signal_func=lambda i: self._bullish_engulfing(i) and self._rsi_oversold(i, 14, 45),
            direction="LONG"
        ))
        
        # === Morning star ===
        self._add_result(self._backtest(
            name="Morning star pattern",
            signal_func=lambda i: self._morning_star(i),
            direction="LONG"
        ))
    
    def _add_result(self, result: StrategyResult):
        """Добавляет результат если есть сделки"""
        if result.total_trades > 0:
            self.results.append(result)
    
    def _backtest(self, name: str, signal_func: Callable, direction: str) -> StrategyResult:
        """Прогоняет одну стратегию через все данные"""
        
        trades = []
        in_position = False
        entry_price = 0.0
        entry_index = 0
        cooldown = 0
        
        for i in range(self.min_candles, len(self.klines) - 1):
            
            # Cooldown между сделками
            if cooldown > 0:
                cooldown -= 1
                continue
            
            # Проверяем выход из позиции
            if in_position:
                current_high = self.klines[i]["high"]
                current_low = self.klines[i]["low"]
                current_close = self.klines[i]["close"]
                
                if direction == "LONG":
                    # Проверяем SL (сначала!)
                    sl_price = entry_price * (1 - self.sl_percent / 100)
                    tp_price = entry_price * (1 + self.tp_percent / 100)
                    
                    hit_sl = current_low <= sl_price
                    hit_tp = current_high >= tp_price
                    
                    if hit_sl:
                        pnl = -self.sl_percent
                        trades.append({"pnl": pnl, "result": "LOSS"})
                        in_position = False
                        cooldown = self.cooldown
                        continue
                    
                    if hit_tp:
                        pnl = self.tp_percent
                        trades.append({"pnl": pnl, "result": "WIN"})
                        in_position = False
                        cooldown = self.cooldown
                        continue
                        
                else:  # SHORT
                    sl_price = entry_price * (1 + self.sl_percent / 100)
                    tp_price = entry_price * (1 - self.tp_percent / 100)
                    
                    hit_sl = current_high >= sl_price
                    hit_tp = current_low <= tp_price
                    
                    if hit_sl:
                        pnl = -self.sl_percent
                        trades.append({"pnl": pnl, "result": "LOSS"})
                        in_position = False
                        cooldown = self.cooldown
                        continue
                    
                    if hit_tp:
                        pnl = self.tp_percent
                        trades.append({"pnl": pnl, "result": "WIN"})
                        in_position = False
                        cooldown = self.cooldown
                        continue
                
                # Максимальное время в позиции
                if (i - entry_index) >= self.max_hold:
                    if direction == "LONG":
                        pnl = ((current_close - entry_price) / entry_price) * 100
                    else:
                        pnl = ((entry_price - current_close) / entry_price) * 100
                    
                    trades.append({"pnl": pnl, "result": "WIN" if pnl > 0 else "LOSS"})
                    in_position = False
                    cooldown = self.cooldown
                
                continue
            
            # Проверяем сигнал на вход
            try:
                if signal_func(i):
                    in_position = True
                    entry_price = self.klines[i]["close"]
                    entry_index = i
            except Exception:
                continue
        
        # Считаем статистику
        total = len(trades)
        if total == 0:
            return StrategyResult(name=name, direction=direction)
        
        wins = sum(1 for t in trades if t["result"] == "WIN")
        losses = total - wins
        win_rate = (wins / total) * 100
        total_pnl = sum(t["pnl"] for t in trades)
        avg_pnl = total_pnl / total
        
        # Дней в данных
        days = len(self.klines) / 288  # 288 свечей 5m в дне
        trades_per_day = total / days if days > 0 else 0
        
        # Max drawdown
        cumulative = 0.0
        peak = 0.0
        max_dd = 0.0
        for t in trades:
            cumulative += t["pnl"]
            peak = max(peak, cumulative)
            dd = peak - cumulative
            max_dd = max(max_dd, dd)
        
        # Profit Factor
        gross_profit = sum(t["pnl"] for t in trades if t["pnl"] > 0)
        gross_loss = abs(sum(t["pnl"] for t in trades if t["pnl"] < 0))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        return StrategyResult(
            name=name,
            direction=direction,
            total_trades=total,
            wins=wins,
            losses=losses,
            win_rate=win_rate,
            total_pnl=total_pnl,
            avg_trade_pnl=avg_pnl,
            trades_per_day=trades_per_day,
            max_drawdown=max_dd,
            profit_factor=profit_factor
        )
    
    # ═══════════════════════════════════════════════════════════════════════
    # ИНДИКАТОРЫ
    # ═══════════════════════════════════════════════════════════════════════
    
    def _calc_rsi(self, index: int, period: int = 14) -> float:
        cache_key = f"rsi_{period}_{index}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        if index < period + 1:
            return 50.0
        
        closes = [self.klines[i]["close"] for i in range(index - period, index + 1)]
        deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
        gains = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]
        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period
        
        if avg_loss == 0:
            result = 100.0
        else:
            rs = avg_gain / avg_loss
            result = 100 - (100 / (1 + rs))
        
        self._cache[cache_key] = result
        return result
    
    def _calc_ema(self, index: int, period: int) -> float:
        cache_key = f"ema_{period}_{index}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        if index < period:
            return self.klines[index]["close"]
        
        multiplier = 2 / (period + 1)
        
        # Start with SMA
        closes = [self.klines[i]["close"] for i in range(index - period + 1, index + 1)]
        ema = sum(closes[:period]) / period
        
        for price in closes[period:]:
            ema = (price * multiplier) + (ema * (1 - multiplier))
        
        self._cache[cache_key] = ema
        return ema
    
    def _calc_bb(self, index: int, period: int = 20, std_mult: float = 2.0) -> Tuple[float, float, float]:
        if index < period:
            p = self.klines[index]["close"]
            return p, p, p
        
        closes = [self.klines[i]["close"] for i in range(index - period + 1, index + 1)]
        sma = sum(closes) / period
        variance = sum((x - sma) ** 2 for x in closes) / period
        std = variance ** 0.5
        
        return sma + std * std_mult, sma, sma - std * std_mult
    
    def _calc_macd(self, index: int, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[float, float, float]:
        ema_fast = self._calc_ema(index, fast)
        ema_slow = self._calc_ema(index, slow)
        macd_line = ema_fast - ema_slow
        
        if index < slow + signal:
            return macd_line, macd_line, 0.0
        
        macd_values = []
        for i in range(index - signal + 1, index + 1):
            ef = self._calc_ema(i, fast)
            es = self._calc_ema(i, slow)
            macd_values.append(ef - es)
        
        signal_line = sum(macd_values) / signal
        histogram = macd_line - signal_line
        
        return macd_line, signal_line, histogram
    
    def _calc_stochastic(self, index: int, k_period: int = 14, d_period: int = 3) -> Tuple[float, float]:
        if index < k_period:
            return 50.0, 50.0
        
        highs = [self.klines[i]["high"] for i in range(index - k_period + 1, index + 1)]
        lows = [self.klines[i]["low"] for i in range(index - k_period + 1, index + 1)]
        close = self.klines[index]["close"]
        
        highest = max(highs)
        lowest = min(lows)
        
        if highest == lowest:
            return 50.0, 50.0
        
        k = ((close - lowest) / (highest - lowest)) * 100
        
        if index < k_period + d_period:
            return k, k
        
        k_values = []
        for i in range(index - d_period + 1, index + 1):
            h = [self.klines[j]["high"] for j in range(i - k_period + 1, i + 1)]
            lo = [self.klines[j]["low"] for j in range(i - k_period + 1, i + 1)]
            c = self.klines[i]["close"]
            hh = max(h)
            ll = min(lo)
            if hh != ll:
                k_values.append(((c - ll) / (hh - ll)) * 100)
            else:
                k_values.append(50.0)
        
        d = sum(k_values) / d_period
        return k, d
    
    def _calc_williams_r(self, index: int, period: int = 14) -> float:
        if index < period:
            return -50.0
        
        highs = [self.klines[i]["high"] for i in range(index - period + 1, index + 1)]
        lows = [self.klines[i]["low"] for i in range(index - period + 1, index + 1)]
        close = self.klines[index]["close"]
        
        highest = max(highs)
        lowest = min(lows)
        
        if highest == lowest:
            return -50.0
        
        return ((highest - close) / (highest - lowest)) * -100
    
    def _calc_cci(self, index: int, period: int = 20) -> float:
        if index < period:
            return 0.0
        
        tp_values = []
        for i in range(index - period + 1, index + 1):
            h = self.klines[i]["high"]
            l = self.klines[i]["low"]
            c = self.klines[i]["close"]
            tp_values.append((h + l + c) / 3)
        
        sma = sum(tp_values) / period
        mean_dev = sum(abs(tp - sma) for tp in tp_values) / period
        
        if mean_dev == 0:
            return 0.0
        
        current_tp = (self.klines[index]["high"] + self.klines[index]["low"] + self.klines[index]["close"]) / 3
        
        return (current_tp - sma) / (0.015 * mean_dev)
    
    # ═══════════════════════════════════════════════════════════════════════
    # СИГНАЛЬНЫЕ ФУНКЦИИ
    # ═══════════════════════════════════════════════════════════════════════
    
    def _rsi_oversold(self, index: int, period: int, threshold: int) -> bool:
        return self._calc_rsi(index, period) < threshold
    
    def _rsi_overbought(self, index: int, period: int, threshold: int) -> bool:
        return self._calc_rsi(index, period) > threshold
    
    def _ema_cross_up(self, index: int, fast: int, slow: int) -> bool:
        if index < 2:
            return False
        fast_now = self._calc_ema(index, fast)
        slow_now = self._calc_ema(index, slow)
        fast_prev = self._calc_ema(index - 1, fast)
        slow_prev = self._calc_ema(index - 1, slow)
        return fast_prev <= slow_prev and fast_now > slow_now
    
    def _ema_cross_down(self, index: int, fast: int, slow: int) -> bool:
        if index < 2:
            return False
        fast_now = self._calc_ema(index, fast)
        slow_now = self._calc_ema(index, slow)
        fast_prev = self._calc_ema(index - 1, fast)
        slow_prev = self._calc_ema(index - 1, slow)
        return fast_prev >= slow_prev and fast_now < slow_now
    
    def _ema_bullish(self, index: int, fast: int, slow: int) -> bool:
        return self._calc_ema(index, fast) > self._calc_ema(index, slow)
    
    def _bb_lower_touch(self, index: int, period: int, std: float) -> bool:
        _, _, lower = self._calc_bb(index, period, std)
        price = self.klines[index]["close"]
        low = self.klines[index]["low"]
        return low <= lower * 1.002 or price <= lower * 1.005
    
    def _bb_upper_touch(self, index: int, period: int, std: float) -> bool:
        upper, _, _ = self._calc_bb(index, period, std)
        price = self.klines[index]["close"]
        high = self.klines[index]["high"]
        return high >= upper * 0.998 or price >= upper * 0.995
    
    def _macd_cross_up(self, index: int, fast: int, slow: int, signal: int) -> bool:
        if index < 2:
            return False
        _, _, hist_now = self._calc_macd(index, fast, slow, signal)
        _, _, hist_prev = self._calc_macd(index - 1, fast, slow, signal)
        return hist_prev <= 0 and hist_now > 0
    
    def _macd_cross_down(self, index: int, fast: int, slow: int, signal: int) -> bool:
        if index < 2:
            return False
        _, _, hist_now = self._calc_macd(index, fast, slow, signal)
        _, _, hist_prev = self._calc_macd(index - 1, fast, slow, signal)
        return hist_prev >= 0 and hist_now < 0
    
    def _macd_turning_up(self, index: int) -> bool:
        if index < 3:
            return False
        _, _, hist_now = self._calc_macd(index)
        _, _, hist_prev = self._calc_macd(index - 1)
        _, _, hist_prev2 = self._calc_macd(index - 2)
        return hist_prev2 > hist_prev and hist_now > hist_prev
    
    def _stoch_oversold(self, index: int, k: int, d: int, threshold: int) -> bool:
        k_val, d_val = self._calc_stochastic(index, k, d)
        return k_val < threshold or d_val < threshold
    
    def _stoch_overbought(self, index: int, k: int, d: int, threshold: int) -> bool:
        k_val, d_val = self._calc_stochastic(index, k, d)
        return k_val > threshold or d_val > threshold
    
    def _volume_spike_long(self, index: int, mult: float) -> bool:
        if index < 21:
            return False
        volumes = [self.klines[i]["volume"] for i in range(index - 20, index)]
        avg_vol = sum(volumes) / 20
        current_vol = self.klines[index]["volume"]
        green = self.klines[index]["close"] > self.klines[index]["open"]
        return current_vol > avg_vol * mult and green
    
    def _volume_spike_short(self, index: int, mult: float) -> bool:
        if index < 21:
            return False
        volumes = [self.klines[i]["volume"] for i in range(index - 20, index)]
        avg_vol = sum(volumes) / 20
        current_vol = self.klines[index]["volume"]
        red = self.klines[index]["close"] < self.klines[index]["open"]
        return current_vol > avg_vol * mult and red
    
    def _volume_above_avg(self, index: int, mult: float) -> bool:
        if index < 21:
            return False
        volumes = [self.klines[i]["volume"] for i in range(index - 20, index)]
        avg_vol = sum(volumes) / 20
        return self.klines[index]["volume"] > avg_vol * mult
    
    def _price_above_ema(self, index: int, period: int) -> bool:
        return self.klines[index]["close"] > self._calc_ema(index, period)
    
    def _price_touch_ema_long(self, index: int, period: int) -> bool:
        if index < 2:
            return False
        ema = self._calc_ema(index, period)
        low = self.klines[index]["low"]
        close = self.klines[index]["close"]
        prev_close = self.klines[index - 1]["close"]
        touched = low <= ema * 1.003
        bounced = close > ema and close > prev_close
        return touched and bounced
    
    def _price_touch_ema_short(self, index: int, period: int) -> bool:
        if index < 2:
            return False
        ema = self._calc_ema(index, period)
        high = self.klines[index]["high"]
        close = self.klines[index]["close"]
        prev_close = self.klines[index - 1]["close"]
        touched = high >= ema * 0.997
        rejected = close < ema and close < prev_close
        return touched and rejected
    
    def _williams_oversold(self, index: int, period: int, threshold: float) -> bool:
        return self._calc_williams_r(index, period) < threshold
    
    def _cci_oversold(self, index: int, period: int, threshold: float) -> bool:
        return self._calc_cci(index, period) < threshold
    
    def _is_green_candle(self, index: int) -> bool:
        return self.klines[index]["close"] > self.klines[index]["open"]
    
    def _ema_stack_pullback(self, index: int, fast: int, mid: int, slow: int) -> bool:
        if index < slow + 1:
            return False
        
        ema_fast = self._calc_ema(index, fast)
        ema_mid = self._calc_ema(index, mid)
        ema_slow = self._calc_ema(index, slow)
        price = self.klines[index]["close"]
        
        stack_ok = ema_fast > ema_mid > ema_slow
        pullback = ema_mid * 0.995 <= price <= ema_mid * 1.005
        
        return stack_ok and pullback
    
    def _pullback_to_ema(self, index: int, ema_period: int) -> bool:
        if index < ema_period + 10:
            return False
        
        ema = self._calc_ema(index, ema_period)
        ema_10_ago = self._calc_ema(index - 10, ema_period)
        price = self.klines[index]["close"]
        low = self.klines[index]["low"]
        
        uptrend = ema > ema_10_ago
        touched = low <= ema * 1.003
        green = price > self.klines[index]["open"]
        
        return uptrend and touched and green
    
    def _bounce_from_support(self, index: int, lookback: int) -> bool:
        if index < lookback + 1:
            return False
        
        lows = [self.klines[i]["low"] for i in range(index - lookback, index)]
        support = min(lows)
        current_low = self.klines[index]["low"]
        current_close = self.klines[index]["close"]
        
        near_support = current_low <= support * 1.005
        bouncing = current_close > current_low
        green = current_close > self.klines[index]["open"]
        
        return near_support and bouncing and green
    
    def _breakout_high(self, index: int, lookback: int) -> bool:
        if index < lookback + 1:
            return False
        
        highs = [self.klines[i]["high"] for i in range(index - lookback, index)]
        resistance = max(highs)
        current_close = self.klines[index]["close"]
        
        return current_close > resistance * 1.001
    
    def _breakdown_low(self, index: int, lookback: int) -> bool:
        if index < lookback + 1:
            return False
        
        lows = [self.klines[i]["low"] for i in range(index - lookback, index)]
        support = min(lows)
        current_close = self.klines[index]["close"]
        
        return current_close < support * 0.999
    
    def _bullish_divergence(self, index: int) -> bool:
        if index < 20:
            return False
        
        price_now = self.klines[index]["close"]
        price_10_ago = self.klines[index - 10]["close"]
        rsi_now = self._calc_rsi(index, 14)
        rsi_10_ago = self._calc_rsi(index - 10, 14)
        
        price_lower = price_now < price_10_ago
        rsi_higher = rsi_now > rsi_10_ago
        rsi_oversold = rsi_now < 45
        
        return price_lower and rsi_higher and rsi_oversold
    
    def _bearish_divergence(self, index: int) -> bool:
        if index < 20:
            return False
        
        price_now = self.klines[index]["close"]
        price_10_ago = self.klines[index - 10]["close"]
        rsi_now = self._calc_rsi(index, 14)
        rsi_10_ago = self._calc_rsi(index - 10, 14)
        
        price_higher = price_now > price_10_ago
        rsi_lower = rsi_now < rsi_10_ago
        rsi_overbought = rsi_now > 55
        
        return price_higher and rsi_lower and rsi_overbought
    
    def _double_bottom(self, index: int) -> bool:
        if index < 30:
            return False
        
        lows = [self.klines[i]["low"] for i in range(index - 30, index + 1)]
        
        min1_idx = lows.index(min(lows))
        lows_copy = lows.copy()
        lows_copy[min1_idx] = float('inf')
        min2_idx = lows_copy.index(min(lows_copy))
        
        similar = abs(lows[min1_idx] - lows[min2_idx]) / lows[min1_idx] < 0.015
        separated = abs(min1_idx - min2_idx) > 5
        recent = max(min1_idx, min2_idx) > 20
        bouncing = self.klines[index]["close"] > self.klines[index - 1]["close"]
        
        return similar and separated and recent and bouncing
    
    def _reversal_after_reds(self, index: int, num_reds: int) -> bool:
        if index < num_reds + 1:
            return False
        
        all_red = all(
            self.klines[index - i - 1]["close"] < self.klines[index - i - 1]["open"]
            for i in range(num_reds)
        )
        
        green = self.klines[index]["close"] > self.klines[index]["open"]
        rsi_low = self._calc_rsi(index, 14) < 40
        
        return all_red and green and rsi_low
    
    def _hammer_candle(self, index: int) -> bool:
        if index < 1:
            return False
        
        o = self.klines[index]["open"]
        h = self.klines[index]["high"]
        l = self.klines[index]["low"]
        c = self.klines[index]["close"]
        
        body = abs(c - o)
        total_range = h - l
        lower_wick = min(o, c) - l
        upper_wick = h - max(o, c)
        
        if total_range == 0:
            return False
        
        body_pct = body / total_range
        lower_wick_pct = lower_wick / total_range
        
        is_hammer = body_pct < 0.3 and lower_wick_pct > 0.6 and c >= o
        
        prev_red = self.klines[index - 1]["close"] < self.klines[index - 1]["open"]
        
        return is_hammer and prev_red
    
    def _bullish_engulfing(self, index: int) -> bool:
        if index < 1:
            return False
        
        prev_o = self.klines[index - 1]["open"]
        prev_c = self.klines[index - 1]["close"]
        curr_o = self.klines[index]["open"]
        curr_c = self.klines[index]["close"]
        
        prev_red = prev_c < prev_o
        curr_green = curr_c > curr_o
        engulfs = curr_o < prev_c and curr_c > prev_o
        
        return prev_red and curr_green and engulfs
    
    def _morning_star(self, index: int) -> bool:
        if index < 2:
            return False
        
        c0 = self.klines[index - 2]
        c1 = self.klines[index - 1]
        c2 = self.klines[index]
        
        first_red = c0["close"] < c0["open"]
        second_small = abs(c1["close"] - c1["open"]) < abs(c0["close"] - c0["open"]) * 0.3
        third_green = c2["close"] > c2["open"]
        gap_down = c1["high"] < c0["low"]
        closes_above = c2["close"] > (c0["open"] + c0["close"]) / 2
        
        return first_red and second_small and third_green and closes_above
    
    # ═══════════════════════════════════════════════════════════════════════
    # ВЫВОД РЕЗУЛЬТАТОВ
    # ═══════════════════════════════════════════════════════════════════════
    
    def print_top_results(self, top_n: int = 20, min_trades_per_day: float = 1.0):
        """Выводит топ стратегий"""
        
        filtered = [r for r in self.results if r.trades_per_day >= min_trades_per_day]
        
        print("\n" + "="*90)
        print(f"🏆 ТОП-{top_n} СТРАТЕГИЙ для {self.symbol} (минимум {min_trades_per_day} сделок/день)")
        print("="*90)
        print(f"{'Стратегия':<50} {'Dir':<6} {'Trades':<8} {'WR%':<8} {'PnL%':<10} {'Tr/day':<8}")
        print("-"*90)
        
        for r in filtered[:top_n]:
            wr_icon = "🟢" if r.win_rate >= 60 else "🟡" if r.win_rate >= 50 else "🔴"
            pnl_icon = "🟢" if r.total_pnl > 0 else "🔴"
            print(f"{r.name:<50} {r.direction:<6} {r.total_trades:<8} {wr_icon}{r.win_rate:<6.1f} {pnl_icon}{r.total_pnl:<+8.1f} {r.trades_per_day:<8.1f}")
        
        print("="*90)
        
        # Стратегии с высоким WR
        high_wr = [r for r in self.results if r.win_rate >= 55 and r.total_trades >= 100]
        high_wr.sort(key=lambda x: x.win_rate, reverse=True)
        
        if high_wr:
            print(f"\n🎯 СТРАТЕГИИ С WR >= 55% (минимум 100 сделок):")
            print("-"*90)
            for r in high_wr[:15]:
                pnl_icon = "🟢" if r.total_pnl > 0 else "🔴"
                print(f"{r.name:<50} {r.direction:<6} {r.total_trades:<8} 🟢{r.win_rate:<6.1f} {pnl_icon}{r.total_pnl:<+8.1f} {r.trades_per_day:<8.1f}")
        
        # Самые прибыльные
        profitable = [r for r in self.results if r.total_pnl > 0 and r.total_trades >= 50]
        profitable.sort(key=lambda x: x.total_pnl, reverse=True)
        
        if profitable:
            print(f"\n💰 САМЫЕ ПРИБЫЛЬНЫЕ СТРАТЕГИИ (минимум 50 сделок):")
            print("-"*90)
            for r in profitable[:15]:
                wr_icon = "🟢" if r.win_rate >= 50 else "🔴"
                print(f"{r.name:<50} {r.direction:<6} {r.total_trades:<8} {wr_icon}{r.win_rate:<6.1f} 🟢{r.total_pnl:<+8.1f} {r.trades_per_day:<8.1f}")
    
    def get_best_strategies(self, min_win_rate: float = 50.0, min_trades: int = 100) -> List[StrategyResult]:
        """Возвращает лучшие стратегии"""
        return [
            r for r in self.results 
            if r.win_rate >= min_win_rate and r.total_trades >= min_trades
        ]


# === ЗАПУСК ===
if __name__ == "__main__":
    import sys
    
    data_file = sys.argv[1] if len(sys.argv) > 1 else "data/BTC_2024_5m.json"
    
    if not os.path.exists(data_file):
        print(f"❌ Файл не найден: {data_file}")
        sys.exit(1)
    
    optimizer = StrategyOptimizer(data_file)
    optimizer.run_all_tests()
    
    optimizer.print_top_results(top_n=20, min_trades_per_day=3.0)
    optimizer.print_top_results(top_n=20, min_trades_per_day=1.0)
