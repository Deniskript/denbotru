#!/usr/bin/env python3
"""
Запуск оптимизатора стратегий.

Тестирует ВСЕ популярные индикаторы и их комбинации
для поиска стратегий с Win Rate 60%+

Использование:
    python run_optimizer.py
    python run_optimizer.py --symbol BTC
    python run_optimizer.py --tp 1.5 --sl 0.75
"""

import sys
import os
import argparse

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.backtesting.optimizer import StrategyOptimizer


def main():
    parser = argparse.ArgumentParser(description="🔬 Оптимизатор стратегий")
    
    parser.add_argument(
        "--symbol", "-s",
        type=str,
        default="BTC",
        help="Символ для тестирования (по умолчанию: BTC)"
    )
    
    parser.add_argument(
        "--year", "-y",
        type=int,
        default=2024,
        help="Год данных (по умолчанию: 2024)"
    )
    
    parser.add_argument(
        "--tp",
        type=float,
        default=1.0,
        help="Take Profit в %% (по умолчанию: 1.0)"
    )
    
    parser.add_argument(
        "--sl",
        type=float,
        default=0.5,
        help="Stop Loss в %% (по умолчанию: 0.5)"
    )
    
    parser.add_argument(
        "--multi",
        action="store_true",
        help="Тестировать BTC, ETH, SOL"
    )
    
    parser.add_argument(
        "--min-trades",
        type=float,
        default=1.0,
        help="Минимум сделок в день для отображения (по умолчанию: 1.0)"
    )
    
    args = parser.parse_args()
    
    print("="*70)
    print("🔬 ОПТИМИЗАТОР СТРАТЕГИЙ - ПОИСК ЛУЧШИХ КОМБИНАЦИЙ")
    print("="*70)
    print(f"   Take Profit: {args.tp}%")
    print(f"   Stop Loss: {args.sl}%")
    print(f"   Risk:Reward = 1:{args.tp/args.sl:.1f}")
    
    symbols = ["BTC", "ETH", "SOL"] if args.multi else [args.symbol]
    
    all_results = {}
    
    for symbol in symbols:
        data_file = f"data/{symbol}_{args.year}_5m.json"
        
        if not os.path.exists(data_file):
            print(f"\n⚠️ Файл {data_file} не найден, пропускаю {symbol}")
            continue
        
        print(f"\n{'='*70}")
        print(f"📊 Анализ {symbol} {args.year}")
        print(f"{'='*70}")
        
        optimizer = StrategyOptimizer(data_file)
        optimizer.tp_percent = args.tp
        optimizer.sl_percent = args.sl
        
        optimizer.run_all_tests()
        optimizer.print_top_results(top_n=20, min_trades_per_day=args.min_trades)
        
        all_results[symbol] = optimizer.get_best_strategies(min_win_rate=50.0, min_trades=50)
    
    # Общая сводка
    if len(symbols) > 1:
        print("\n" + "="*70)
        print("📋 ОБЩАЯ СВОДКА ПО ВСЕМ СИМВОЛАМ")
        print("="*70)
        
        for symbol, results in all_results.items():
            if results:
                best = results[0]
                print(f"\n{symbol} - Лучшая стратегия:")
                print(f"   {best.name}")
                print(f"   WR: {best.win_rate:.1f}% | PnL: {best.total_pnl:+.1f}% | Trades: {best.total_trades}")
    
    print("\n✅ Оптимизация завершена!")


if __name__ == "__main__":
    main()
