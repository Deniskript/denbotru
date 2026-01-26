"""
Backtest Reporter - генерация детальных отчётов

Включает анализ:
- Общая статистика
- Breakdown по стратегиям
- Breakdown по режимам рынка
- Статистика Brain Adapter
"""

import json
import csv
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

from .backtester import BacktestResults, TradeResult, BacktestTrade


class BacktestReporter:
    """
    Генератор отчётов для бэктестинга с поддержкой
    детального анализа стратегий и режимов рынка
    """
    
    def __init__(self, reports_dir: str = "reports"):
        """
        Args:
            reports_dir: Директория для сохранения отчётов
        """
        self.reports_dir = Path(reports_dir)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
    
    def print_results(self, results: BacktestResults):
        """
        Вывести полные результаты в консоль
        
        Args:
            results: Результаты бэктеста
        """
        self._print_header(results)
        self._print_parameters(results)
        self._print_trade_stats(results)
        self._print_financial_metrics(results)
        self._print_streaks(results)
        self._print_win_rate_bar(results)
        
        # Новые секции
        if results.strategy_stats:
            self._print_strategy_breakdown(results)
        
        if results.regime_stats:
            self._print_regime_breakdown(results)
        
        if results.brain_stats:
            self._print_brain_stats(results)
        
        self._print_equity_curve(results)
        self._print_footer()
    
    def _print_header(self, results: BacktestResults):
        """Заголовок отчёта"""
        print("\n" + "=" * 70)
        print(f"📊 РЕЗУЛЬТАТЫ БЭКТЕСТА: {results.symbol} (Decision Brain)")
        print("=" * 70)
        print(f"\n📅 Период: {results.start_date.date()} → {results.end_date.date()}")
        print(f"⏱️  Интервал: {results.interval}")
    
    def _print_parameters(self, results: BacktestResults):
        """Параметры теста"""
        print(f"\n📋 Параметры:")
        print(f"   • Проверка каждые: {results.check_interval_hours} часов")
        print(f"   • Макс. удержание: {results.max_hold_hours} часов")
        print(f"   • Stop Loss: {results.sl_percent}%")
        print(f"   • Take Profit: {results.tp_percent}%")
        print(f"   • Мин. Score: ±{results.min_score}")
    
    def _print_trade_stats(self, results: BacktestResults):
        """Статистика сделок"""
        print(f"\n📈 Статистика сделок:")
        print(f"   • Всего сделок: {results.total_trades}")
        print(f"   • Прибыльных: {results.wins} ✅")
        print(f"   • Убыточных: {results.losses} ❌")
        print(f"   • Таймаут: {results.timeout} ⏱️")
        print(f"   • Безубыток: {results.breakeven} 🔄")
    
    def _print_financial_metrics(self, results: BacktestResults):
        """Финансовые показатели"""
        print(f"\n💰 Финансовые показатели:")
        print(f"   • Win Rate: {results.win_rate:.1f}%")
        
        pf_display = f"{results.profit_factor:.2f}" if results.profit_factor != float('inf') else "∞"
        print(f"   • Profit Factor: {pf_display}")
        
        pnl_emoji = "🟢" if results.total_pnl_percent > 0 else "🔴" if results.total_pnl_percent < 0 else "⚪"
        print(f"   • Общий PnL: {pnl_emoji} {results.total_pnl_percent:+.2f}%")
        print(f"   • Средний PnL: {results.avg_pnl_percent:+.2f}%")
        print(f"   • Лучшая сделка: {results.best_trade_pnl:+.2f}%")
        print(f"   • Худшая сделка: {results.worst_trade_pnl:+.2f}%")
    
    def _print_streaks(self, results: BacktestResults):
        """Серии"""
        print(f"\n📊 Серии:")
        print(f"   • Макс. серия побед: {results.max_win_streak}")
        print(f"   • Макс. серия поражений: {results.max_loss_streak}")
    
    def _print_win_rate_bar(self, results: BacktestResults):
        """Визуализация Win Rate"""
        print(f"\n📊 Win Rate визуализация:")
        bar_length = 50
        win_bars = int((results.win_rate / 100) * bar_length)
        loss_bars = bar_length - win_bars
        bar = "█" * win_bars + "░" * loss_bars
        print(f"   [{bar}] {results.win_rate:.1f}%")
    
    def _print_strategy_breakdown(self, results: BacktestResults):
        """Breakdown по стратегиям"""
        print(f"\n🎯 ЭФФЕКТИВНОСТЬ СТРАТЕГИЙ:")
        print("-" * 60)
        
        # Сортируем по accuracy
        sorted_strategies = sorted(
            results.strategy_stats.items(),
            key=lambda x: x[1].get("accuracy", 0),
            reverse=True
        )
        
        print(f"{'Стратегия':<25} {'Голосов':>8} {'Точность':>10} {'Правильно':>10}")
        print("-" * 60)
        
        for strategy_name, stats in sorted_strategies:
            name_short = strategy_name.replace("Strategy", "")
            total = stats.get("total_votes", 0)
            accuracy = stats.get("accuracy", 0)
            correct = stats.get("correct_direction", 0)
            
            # Эмодзи по точности
            if accuracy >= 60:
                emoji = "🟢"
            elif accuracy >= 45:
                emoji = "🟡"
            else:
                emoji = "🔴"
            
            print(f"{emoji} {name_short:<22} {total:>8} {accuracy:>9.1f}% {correct:>10}")
        
        print("-" * 60)
        
        # Дополнительный анализ
        if results.trades:
            self._print_strategy_correlations(results)
    
    def _print_strategy_correlations(self, results: BacktestResults):
        """Анализ корреляции стратегий с победами"""
        print(f"\n   📈 Корреляция с WIN сделками:")
        
        strategy_win_rate = {}
        
        for trade in results.trades:
            if trade.result == TradeResult.WIN:
                for strategy, vote in trade.strategy_votes.items():
                    if vote == trade.direction:
                        if strategy not in strategy_win_rate:
                            strategy_win_rate[strategy] = {"correct": 0, "total": 0}
                        strategy_win_rate[strategy]["correct"] += 1
                        strategy_win_rate[strategy]["total"] += 1
        
        for strategy, vote in trade.strategy_votes.items():
            if vote == trade.direction:
                if strategy not in strategy_win_rate:
                    strategy_win_rate[strategy] = {"correct": 0, "total": 0}
                strategy_win_rate[strategy]["total"] += 1
        
        for strategy, stats in sorted(strategy_win_rate.items(), key=lambda x: x[1].get("correct", 0) / max(x[1].get("total", 1), 1), reverse=True):
            if stats["total"] > 0:
                rate = (stats["correct"] / stats["total"]) * 100
                name_short = strategy.replace("Strategy", "")
                print(f"      {name_short}: {rate:.1f}% ({stats['correct']}/{stats['total']})")
    
    def _print_regime_breakdown(self, results: BacktestResults):
        """Breakdown по режимам рынка"""
        print(f"\n🌐 РЕЗУЛЬТАТЫ ПО РЕЖИМАМ РЫНКА:")
        print("-" * 70)
        
        print(f"{'Режим':<20} {'Сделок':>8} {'Побед':>8} {'Win Rate':>10} {'PnL':>12}")
        print("-" * 70)
        
        # Сортируем по количеству сделок
        sorted_regimes = sorted(
            results.regime_stats.items(),
            key=lambda x: x[1].get("total", 0),
            reverse=True
        )
        
        for regime, stats in sorted_regimes:
            total = stats.get("total", 0)
            wins = stats.get("wins", 0)
            win_rate = stats.get("win_rate", 0)
            pnl = stats.get("pnl", 0)
            
            # Эмодзи по результату
            if win_rate >= 55 and pnl > 0:
                emoji = "🟢"
            elif win_rate >= 45 or pnl >= 0:
                emoji = "🟡"
            else:
                emoji = "🔴"
            
            regime_display = regime[:18] if len(regime) > 18 else regime
            print(f"{emoji} {regime_display:<18} {total:>8} {wins:>8} {win_rate:>9.1f}% {pnl:>+11.2f}%")
        
        print("-" * 70)
        
        # Рекомендации
        print(f"\n   💡 Рекомендации по режимам:")
        
        best_regime = max(results.regime_stats.items(), key=lambda x: x[1].get("win_rate", 0)) if results.regime_stats else None
        worst_regime = min(results.regime_stats.items(), key=lambda x: x[1].get("win_rate", 100)) if results.regime_stats else None
        
        if best_regime and best_regime[1].get("total", 0) >= 3:
            print(f"      ✅ Лучший режим: {best_regime[0]} ({best_regime[1].get('win_rate', 0):.1f}% WR)")
        
        if worst_regime and worst_regime[1].get("total", 0) >= 3:
            print(f"      ❌ Худший режим: {worst_regime[0]} ({worst_regime[1].get('win_rate', 0):.1f}% WR)")
    
    def _print_brain_stats(self, results: BacktestResults):
        """Статистика Brain Adapter"""
        stats = results.brain_stats
        
        print(f"\n🧠 СТАТИСТИКА BRAIN ADAPTER:")
        print("-" * 50)
        print(f"   • Всего анализов: {stats.get('total_analyses', 0)}")
        print(f"   • Сгенерировано сигналов: {stats.get('signals_generated', 0)}")
        
        signal_rate = stats.get("signal_rate", 0) * 100
        print(f"   • Частота сигналов: {signal_rate:.1f}%")
        
        error_rate = stats.get("error_rate", 0) * 100
        if error_rate > 0:
            print(f"   • Ошибок модулей: {error_rate:.1f}%")
        
        fallback_rate = stats.get("fallback_rate", 0) * 100
        if fallback_rate > 0:
            print(f"   • Использование fallback: {fallback_rate:.1f}%")
    
    def _print_equity_curve(self, results: BacktestResults):
        """Кривая equity"""
        if not results.trades:
            return
        
        print(f"\n📈 Equity Curve (кумулятивный PnL):")
        
        cumulative = 0
        points = []
        for trade in results.trades:
            cumulative += trade.pnl_percent
            points.append(cumulative)
        
        if not points:
            return
        
        # Показываем 10 точек
        step = max(1, len(points) // 10)
        mini_curve = points[::step][-10:]
        
        max_val = max(abs(min(points)), abs(max(points)), 1)
        
        for i, val in enumerate(mini_curve):
            bar_pos = int((val / max_val) * 20) + 20
            bar_pos = max(0, min(40, bar_pos))
            
            line = " " * 20 + "│" + " " * 20
            line = line[:bar_pos] + ("█" if val >= 0 else "▓") + line[bar_pos+1:]
            
            print(f"   {line} {val:+.1f}%")
    
    def _print_footer(self):
        """Футер"""
        print("\n" + "=" * 70)
    
    def print_strategy_breakdown(self, results: BacktestResults):
        """
        Отдельный детальный отчёт по стратегиям
        
        Args:
            results: Результаты бэктеста
        """
        if not results.strategy_stats:
            print("⚠️ Нет данных по стратегиям")
            return
        
        print("\n" + "=" * 70)
        print("🎯 ДЕТАЛЬНЫЙ АНАЛИЗ СТРАТЕГИЙ")
        print("=" * 70)
        
        for strategy_name, stats in results.strategy_stats.items():
            name_short = strategy_name.replace("Strategy", "")
            print(f"\n📌 {name_short}:")
            print(f"   • Всего голосов: {stats.get('total_votes', 0)}")
            print(f"   • Правильных направлений: {stats.get('correct_direction', 0)}")
            print(f"   • Неправильных направлений: {stats.get('wrong_direction', 0)}")
            print(f"   • Нейтральных голосов: {stats.get('neutral_votes', 0)}")
            print(f"   • Точность: {stats.get('accuracy', 0):.1f}%")
            
            # Анализ когда стратегия права
            correct_trades = [
                t for t in results.trades 
                if t.strategy_votes.get(strategy_name) == t.direction 
                and t.result == TradeResult.WIN
            ]
            
            if correct_trades:
                avg_pnl = sum(t.pnl_percent for t in correct_trades) / len(correct_trades)
                print(f"   • Средний PnL при правильном голосе: +{avg_pnl:.2f}%")
        
        print("\n" + "=" * 70)
    
    def print_regime_breakdown(self, results: BacktestResults):
        """
        Отдельный детальный отчёт по режимам рынка
        
        Args:
            results: Результаты бэктеста
        """
        if not results.regime_stats:
            print("⚠️ Нет данных по режимам рынка")
            return
        
        print("\n" + "=" * 70)
        print("🌐 ДЕТАЛЬНЫЙ АНАЛИЗ РЕЖИМОВ РЫНКА")
        print("=" * 70)
        
        for regime, stats in results.regime_stats.items():
            print(f"\n📊 {regime}:")
            print(f"   • Всего сделок: {stats.get('total', 0)}")
            print(f"   • Побед: {stats.get('wins', 0)}")
            print(f"   • Поражений: {stats.get('losses', 0)}")
            print(f"   • Win Rate: {stats.get('win_rate', 0):.1f}%")
            print(f"   • Общий PnL: {stats.get('pnl', 0):+.2f}%")
            
            # Средний PnL в этом режиме
            regime_trades = [t for t in results.trades if t.market_regime == regime]
            if regime_trades:
                avg_pnl = sum(t.pnl_percent for t in regime_trades) / len(regime_trades)
                print(f"   • Средний PnL/сделку: {avg_pnl:+.2f}%")
        
        print("\n" + "=" * 70)
    
    def save_json(self, results: BacktestResults, filename: Optional[str] = None) -> str:
        """
        Сохранить результаты в JSON
        
        Args:
            results: Результаты
            filename: Имя файла (автогенерируется если не указано)
            
        Returns:
            Путь к файлу
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{results.symbol}_{results.start_date.year}_brain_backtest_{timestamp}.json"
        
        filepath = self.reports_dir / filename
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(results.to_dict(), f, indent=2, ensure_ascii=False)
        
        print(f"💾 JSON отчёт сохранён: {filepath}")
        return str(filepath)
    
    def save_csv(self, results: BacktestResults, filename: Optional[str] = None) -> str:
        """
        Сохранить сделки в CSV
        
        Args:
            results: Результаты
            filename: Имя файла
            
        Returns:
            Путь к файлу
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{results.symbol}_{results.start_date.year}_brain_trades_{timestamp}.csv"
        
        filepath = self.reports_dir / filename
        
        if not results.trades:
            print("⚠️ Нет сделок для сохранения")
            return ""
        
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            fieldnames = [
                "id", "timestamp", "symbol", "direction", 
                "entry_price", "stop_loss", "take_profit",
                "score", "confidence", 
                "market_regime", "consensus_type",
                "exit_price", "exit_timestamp", 
                "pnl_percent", "result",
                "hold_hours", "exit_reason"
            ]
            
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for trade in results.trades:
                row = {
                    "id": trade.id,
                    "timestamp": trade.timestamp.isoformat(),
                    "symbol": trade.symbol,
                    "direction": trade.direction,
                    "entry_price": trade.entry_price,
                    "stop_loss": trade.stop_loss,
                    "take_profit": trade.take_profit,
                    "score": trade.score,
                    "confidence": trade.confidence,
                    "market_regime": trade.market_regime,
                    "consensus_type": trade.consensus_type,
                    "exit_price": trade.exit_price,
                    "exit_timestamp": trade.exit_timestamp.isoformat() if trade.exit_timestamp else "",
                    "pnl_percent": round(trade.pnl_percent, 2),
                    "result": trade.result.value,
                    "hold_hours": round(trade.hold_hours, 1),
                    "exit_reason": trade.exit_reason
                }
                writer.writerow(row)
        
        print(f"💾 CSV отчёт сохранён: {filepath}")
        return str(filepath)
    
    def generate_summary(self, results: BacktestResults) -> str:
        """
        Сгенерировать текстовый отчёт
        
        Args:
            results: Результаты
            
        Returns:
            Текст отчёта
        """
        pf_display = f"{results.profit_factor:.2f}" if results.profit_factor != float('inf') else "∞"
        
        # Топ стратегия
        top_strategy = ""
        if results.strategy_stats:
            best = max(results.strategy_stats.items(), key=lambda x: x[1].get("accuracy", 0))
            top_strategy = f"{best[0].replace('Strategy', '')}: {best[1].get('accuracy', 0):.1f}%"
        
        # Лучший режим
        top_regime = ""
        if results.regime_stats:
            best = max(results.regime_stats.items(), key=lambda x: x[1].get("win_rate", 0))
            if best[1].get("total", 0) >= 3:
                top_regime = f"{best[0]}: {best[1].get('win_rate', 0):.1f}%"
        
        summary = f"""
╔══════════════════════════════════════════════════════════════════════╗
║           BACKTEST REPORT: {results.symbol:^10} (Decision Brain)         ║
╠══════════════════════════════════════════════════════════════════════╣
║ Period: {results.start_date.strftime('%Y-%m-%d')} → {results.end_date.strftime('%Y-%m-%d'):>20}            ║
║ Interval: {results.interval:>10}                                          ║
╠══════════════════════════════════════════════════════════════════════╣
║ PARAMETERS:                                                          ║
║   Check Interval: {results.check_interval_hours:>3} hours                                     ║
║   Max Hold Time:  {results.max_hold_hours:>3} hours                                     ║
║   Stop Loss:     {results.sl_percent:>5.1f}%                                        ║
║   Take Profit:   {results.tp_percent:>5.1f}%                                        ║
║   Min Score:       ±{results.min_score:<3}                                         ║
╠══════════════════════════════════════════════════════════════════════╣
║ RESULTS:                                                             ║
║   Total Trades:     {results.total_trades:>5}                                       ║
║   Winning:          {results.wins:>5} ({results.wins/results.total_trades*100 if results.total_trades else 0:>5.1f}%)                              ║
║   Losing:           {results.losses:>5} ({results.losses/results.total_trades*100 if results.total_trades else 0:>5.1f}%)                              ║
║   Timeout:          {results.timeout:>5}                                       ║
╠══════════════════════════════════════════════════════════════════════╣
║ METRICS:                                                             ║
║   Win Rate:       {results.win_rate:>6.1f}%                                      ║
║   Profit Factor:  {pf_display:>6}                                       ║
║   Total PnL:      {results.total_pnl_percent:>+7.2f}%                                     ║
║   Avg PnL/Trade:  {results.avg_pnl_percent:>+7.2f}%                                     ║
║   Best Trade:     {results.best_trade_pnl:>+7.2f}%                                     ║
║   Worst Trade:    {results.worst_trade_pnl:>+7.2f}%                                     ║
╠══════════════════════════════════════════════════════════════════════╣
║ STREAKS:                                                             ║
║   Max Win Streak:    {results.max_win_streak:>3}                                         ║
║   Max Loss Streak:   {results.max_loss_streak:>3}                                         ║
╠══════════════════════════════════════════════════════════════════════╣
║ BRAIN INSIGHTS:                                                      ║
║   Top Strategy:    {top_strategy:<30}                  ║
║   Best Regime:     {top_regime:<30}                  ║
╚══════════════════════════════════════════════════════════════════════╝
"""
        return summary
    
    def save_summary(self, results: BacktestResults, filename: Optional[str] = None) -> str:
        """
        Сохранить текстовый отчёт
        
        Args:
            results: Результаты
            filename: Имя файла
            
        Returns:
            Путь к файлу
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{results.symbol}_{results.start_date.year}_brain_summary_{timestamp}.txt"
        
        filepath = self.reports_dir / filename
        
        summary = self.generate_summary(results)
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(summary)
        
        print(f"💾 Текстовый отчёт сохранён: {filepath}")
        return str(filepath)
    
    def compare_results(self, results_list: List[BacktestResults]) -> None:
        """
        Сравнить несколько результатов бэктеста
        
        Args:
            results_list: Список BacktestResults
        """
        if not results_list:
            print("Нет результатов для сравнения")
            return
        
        print("\n" + "=" * 90)
        print("📊 СРАВНЕНИЕ РЕЗУЛЬТАТОВ БЭКТЕСТОВ")
        print("=" * 90)
        
        # Заголовок
        print(f"\n{'Symbol':<10} {'Period':<15} {'Trades':>8} {'Win%':>8} {'PF':>8} {'PnL%':>10} {'TopStrat':>15}")
        print("-" * 90)
        
        for r in results_list:
            pf = f"{r.profit_factor:.2f}" if r.profit_factor != float('inf') else "∞"
            period = f"{r.start_date.year}"
            
            # Топ стратегия
            top_strat = "-"
            if r.strategy_stats:
                best = max(r.strategy_stats.items(), key=lambda x: x[1].get("accuracy", 0))
                top_strat = best[0].replace("Strategy", "")[:12]
            
            print(f"{r.symbol:<10} {period:<15} {r.total_trades:>8} {r.win_rate:>7.1f}% {pf:>8} {r.total_pnl_percent:>+9.2f}% {top_strat:>15}")
        
        print("-" * 90)
        
        # Итоги
        total_trades = sum(r.total_trades for r in results_list)
        avg_win_rate = sum(r.win_rate for r in results_list) / len(results_list)
        total_pnl = sum(r.total_pnl_percent for r in results_list)
        
        print(f"{'TOTAL':<10} {'':<15} {total_trades:>8} {avg_win_rate:>7.1f}% {'-':>8} {total_pnl:>+9.2f}%")
        
        print("=" * 90)
