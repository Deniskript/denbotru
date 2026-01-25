"""
Backtest Reporter - генерация красивых отчётов
"""

import json
import csv
from datetime import datetime
from pathlib import Path
from typing import Optional

from .backtester import BacktestResults, TradeResult


class BacktestReporter:
    """
    Генератор отчётов для бэктестинга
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
        Вывести результаты в консоль
        
        Args:
            results: Результаты бэктеста
        """
        print("\n" + "=" * 60)
        print(f"📊 РЕЗУЛЬТАТЫ БЭКТЕСТА: {results.symbol}")
        print("=" * 60)
        
        print(f"\n📅 Период: {results.start_date.date()} → {results.end_date.date()}")
        print(f"⏱️  Интервал: {results.interval}")
        
        print(f"\n📋 Параметры:")
        print(f"   • Проверка каждые: {results.check_interval_hours} часов")
        print(f"   • Макс. удержание: {results.max_hold_hours} часов")
        print(f"   • Stop Loss: {results.sl_percent}%")
        print(f"   • Take Profit: {results.tp_percent}%")
        print(f"   • Мин. Score: ±{results.min_score}")
        
        print(f"\n📈 Статистика сделок:")
        print(f"   • Всего сделок: {results.total_trades}")
        print(f"   • Прибыльных: {results.wins} ✅")
        print(f"   • Убыточных: {results.losses} ❌")
        print(f"   • Таймаут: {results.timeout} ⏱️")
        print(f"   • Безубыток: {results.breakeven} 🔄")
        
        print(f"\n💰 Финансовые показатели:")
        print(f"   • Win Rate: {results.win_rate:.1f}%")
        
        pf_display = f"{results.profit_factor:.2f}" if results.profit_factor != float('inf') else "∞"
        print(f"   • Profit Factor: {pf_display}")
        
        pnl_emoji = "🟢" if results.total_pnl_percent > 0 else "🔴" if results.total_pnl_percent < 0 else "⚪"
        print(f"   • Общий PnL: {pnl_emoji} {results.total_pnl_percent:+.2f}%")
        print(f"   • Средний PnL: {results.avg_pnl_percent:+.2f}%")
        print(f"   • Лучшая сделка: {results.best_trade_pnl:+.2f}%")
        print(f"   • Худшая сделка: {results.worst_trade_pnl:+.2f}%")
        
        print(f"\n📊 Серии:")
        print(f"   • Макс. серия побед: {results.max_win_streak}")
        print(f"   • Макс. серия поражений: {results.max_loss_streak}")
        
        # Визуализация Win Rate
        print(f"\n📊 Win Rate визуализация:")
        bar_length = 40
        win_bars = int((results.win_rate / 100) * bar_length)
        loss_bars = bar_length - win_bars
        bar = "█" * win_bars + "░" * loss_bars
        print(f"   [{bar}] {results.win_rate:.1f}%")
        
        # Equity curve (упрощённая)
        if results.trades:
            print(f"\n📈 Equity Curve (кумулятивный PnL):")
            cumulative = 0
            points = []
            for i, trade in enumerate(results.trades):
                cumulative += trade.pnl_percent
                points.append(cumulative)
            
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
        
        print("\n" + "=" * 60)
    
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
            filename = f"{results.symbol}_{results.start_date.year}_backtest_{timestamp}.json"
        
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
            filename = f"{results.symbol}_{results.start_date.year}_trades_{timestamp}.csv"
        
        filepath = self.reports_dir / filename
        
        if not results.trades:
            print("⚠️ Нет сделок для сохранения")
            return ""
        
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            fieldnames = [
                "id", "timestamp", "symbol", "direction", 
                "entry_price", "stop_loss", "take_profit",
                "score", "confidence", "exit_price", 
                "exit_timestamp", "pnl_percent", "result",
                "hold_hours", "exit_reason"
            ]
            
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for trade in results.trades:
                writer.writerow(trade.to_dict())
        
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
        
        summary = f"""
╔══════════════════════════════════════════════════════════════╗
║           BACKTEST REPORT: {results.symbol:^10}                    ║
╠══════════════════════════════════════════════════════════════╣
║ Period: {results.start_date.strftime('%Y-%m-%d')} → {results.end_date.strftime('%Y-%m-%d'):>20}      ║
║ Interval: {results.interval:>10}                                    ║
╠══════════════════════════════════════════════════════════════╣
║ PARAMETERS:                                                  ║
║   Check Interval: {results.check_interval_hours:>3} hours                               ║
║   Max Hold Time:  {results.max_hold_hours:>3} hours                               ║
║   Stop Loss:     {results.sl_percent:>5.1f}%                                  ║
║   Take Profit:   {results.tp_percent:>5.1f}%                                  ║
║   Min Score:       ±{results.min_score:<3}                                   ║
╠══════════════════════════════════════════════════════════════╣
║ RESULTS:                                                     ║
║   Total Trades:     {results.total_trades:>5}                                 ║
║   Winning:          {results.wins:>5} ({results.wins/results.total_trades*100 if results.total_trades else 0:>5.1f}%)                        ║
║   Losing:           {results.losses:>5} ({results.losses/results.total_trades*100 if results.total_trades else 0:>5.1f}%)                        ║
║   Timeout:          {results.timeout:>5}                                 ║
╠══════════════════════════════════════════════════════════════╣
║ METRICS:                                                     ║
║   Win Rate:       {results.win_rate:>6.1f}%                                ║
║   Profit Factor:  {pf_display:>6}                                 ║
║   Total PnL:      {results.total_pnl_percent:>+7.2f}%                               ║
║   Avg PnL/Trade:  {results.avg_pnl_percent:>+7.2f}%                               ║
║   Best Trade:     {results.best_trade_pnl:>+7.2f}%                               ║
║   Worst Trade:    {results.worst_trade_pnl:>+7.2f}%                               ║
╠══════════════════════════════════════════════════════════════╣
║ STREAKS:                                                     ║
║   Max Win Streak:    {results.max_win_streak:>3}                                   ║
║   Max Loss Streak:   {results.max_loss_streak:>3}                                   ║
╚══════════════════════════════════════════════════════════════╝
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
            filename = f"{results.symbol}_{results.start_date.year}_summary_{timestamp}.txt"
        
        filepath = self.reports_dir / filename
        
        summary = self.generate_summary(results)
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(summary)
        
        print(f"💾 Текстовый отчёт сохранён: {filepath}")
        return str(filepath)
    
    def compare_results(self, results_list: list) -> None:
        """
        Сравнить несколько результатов бэктеста
        
        Args:
            results_list: Список BacktestResults
        """
        if not results_list:
            print("Нет результатов для сравнения")
            return
        
        print("\n" + "=" * 80)
        print("📊 СРАВНЕНИЕ РЕЗУЛЬТАТОВ БЭКТЕСТОВ")
        print("=" * 80)
        
        # Заголовок
        print(f"\n{'Symbol':<10} {'Period':<15} {'Trades':>8} {'Win%':>8} {'PF':>8} {'PnL%':>10}")
        print("-" * 60)
        
        for r in results_list:
            pf = f"{r.profit_factor:.2f}" if r.profit_factor != float('inf') else "∞"
            period = f"{r.start_date.year}"
            print(f"{r.symbol:<10} {period:<15} {r.total_trades:>8} {r.win_rate:>7.1f}% {pf:>8} {r.total_pnl_percent:>+9.2f}%")
        
        print("-" * 60)
        
        # Итоги
        total_trades = sum(r.total_trades for r in results_list)
        avg_win_rate = sum(r.win_rate for r in results_list) / len(results_list)
        total_pnl = sum(r.total_pnl_percent for r in results_list)
        
        print(f"{'TOTAL':<10} {'':<15} {total_trades:>8} {avg_win_rate:>7.1f}% {'-':>8} {total_pnl:>+9.2f}%")
        
        print("=" * 80)
