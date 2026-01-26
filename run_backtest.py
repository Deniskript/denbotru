#!/usr/bin/env python3
"""
Backtest Runner - запуск бэктестинга для Crypto AI Trader Bot

С использованием Decision Brain для реального анализа стратегий

Использование:
    python run_backtest.py --symbol BTC --year 2024 --download
    python run_backtest.py --symbol ETH --year 2023 --interval 1h
    python run_backtest.py --symbol BTC --year 2024 --check-hours 2 --hold-hours 12
    python run_backtest.py --symbol BTC --year 2024 --no-real-modules  # Использовать fallback
"""

import asyncio
import argparse
import sys
import logging
from datetime import datetime
from pathlib import Path

# Добавляем путь к проекту
sys.path.insert(0, str(Path(__file__).parent))

from app.backtesting import (
    HistoricalDataLoader,
    Backtester,
    BacktestReporter
)

# Настройка логирования
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)


async def download_data(symbol: str, year: int, interval: str = "1h"):
    """Загрузить исторические данные"""
    loader = HistoricalDataLoader()
    
    print(f"\n📥 Загрузка данных {symbol} за {year} ({interval})...")
    
    filepath = await loader.download_year(symbol, year, interval)
    
    if not filepath:
        print(f"❌ Не удалось загрузить данные")
        return None
    
    return filepath


async def run_backtest(
    symbol: str,
    year: int,
    interval: str = "1h",
    check_hours: int = 4,
    hold_hours: int = 24,
    sl_percent: float = 2.0,
    tp_percent: float = 4.0,
    min_score: int = 35,
    min_consensus: int = 3,
    min_confidence: float = 0.5,
    cooldown: int = 6,
    sl_atr: float = 2.0,
    tp_atr: float = 4.0,
    use_real_modules: bool = True,
    use_brain_sl_tp: bool = True,
    download: bool = False,
    verbose: bool = True
):
    """
    Запустить бэктест с Decision Brain + ЖЁСТКИЕ ФИЛЬТРЫ
    
    Args:
        symbol: Символ (BTC, ETH, etc.)
        year: Год для тестирования
        interval: Интервал свечей
        check_hours: Интервал проверки сигналов
        hold_hours: Максимальное время удержания
        sl_percent: Stop Loss % (fallback)
        tp_percent: Take Profit % (fallback)
        min_score: Минимальный score для входа (по умолчанию 35)
        min_consensus: Минимум голосов стратегий (по умолчанию 3)
        min_confidence: Минимальная уверенность (по умолчанию 0.5)
        cooldown: Свечей между сделками (по умолчанию 6)
        sl_atr: Множитель ATR для Stop Loss (по умолчанию 2.0)
        tp_atr: Множитель ATR для Take Profit (по умолчанию 4.0)
        use_real_modules: Использовать реальные модули бота
        use_brain_sl_tp: Использовать SL/TP от Brain
        download: Загрузить данные перед тестом
        verbose: Подробный вывод
    """
    loader = HistoricalDataLoader()
    reporter = BacktestReporter()
    
    # Проверяем/загружаем данные
    data_file = f"data/{symbol.upper()}_{year}_{interval}.json"
    
    if download or not Path(data_file).exists():
        print(f"\n📥 Загрузка данных {symbol} за {year}...")
        filepath = await loader.download_year(symbol, year, interval)
        if not filepath:
            print("❌ Ошибка загрузки данных")
            return
        data_file = filepath
    else:
        print(f"\n📁 Используем существующие данные: {data_file}")
    
    # Загружаем данные для отображения информации
    data = loader.load_data(symbol, year, interval)
    if data:
        print(f"   Свечей: {data['total_candles']}")
        print(f"   Период: {data['start_date'][:10]} → {data['end_date'][:10]}")
    
    # Создаём бэктестер с Decision Brain + ЖЁСТКИЕ ФИЛЬТРЫ
    backtester = Backtester(
        symbol=symbol,
        data_file=data_file,
        check_interval_hours=check_hours,
        max_hold_hours=hold_hours,
        sl_percent=sl_percent,
        tp_percent=tp_percent,
        min_score=min_score,
        min_consensus_votes=min_consensus,
        min_confidence=min_confidence,
        cooldown_candles=cooldown,
        sl_atr=sl_atr,
        tp_atr=tp_atr,
        use_brain_sl_tp=use_brain_sl_tp,
        use_real_modules=use_real_modules
    )
    
    # Запускаем бэктест
    results = await backtester.run(verbose=verbose)
    
    # Выводим полные результаты (включая стратегии и режимы)
    reporter.print_results(results)
    
    # Сохраняем отчёты
    json_file = reporter.save_json(results)
    csv_file = reporter.save_csv(results)
    
    print(f"\n✅ Бэктест завершён!")
    print(f"   JSON: {json_file}")
    if csv_file:
        print(f"   CSV:  {csv_file}")
    
    return results


async def run_multi_symbol(
    symbols: list,
    year: int,
    **kwargs
):
    """
    Бэктест нескольких символов
    
    Args:
        symbols: Список символов
        year: Год
        **kwargs: Параметры для backtester
    """
    results = []
    
    for symbol in symbols:
        print(f"\n{'='*70}")
        print(f"🔄 Запуск бэктеста: {symbol}")
        print('='*70)
        
        result = await run_backtest(symbol, year, **kwargs)
        if result:
            results.append(result)
        
        await asyncio.sleep(1)  # Пауза между символами
    
    # Сравнение результатов
    if len(results) > 1:
        reporter = BacktestReporter()
        reporter.compare_results(results)
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="🔬 Crypto AI Trader - Backtest System with Decision Brain",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  python run_backtest.py --symbol BTC --year 2024 --download
  python run_backtest.py --symbol ETH --year 2023 --interval 1h
  python run_backtest.py --symbol BTC --year 2024 --check-hours 2 --hold-hours 12
  python run_backtest.py --symbols BTC,ETH,SOL --year 2024
  python run_backtest.py --symbol BTC --year 2024 --no-real-modules  # Fallback анализ
        """
    )
    
    # Основные параметры
    parser.add_argument(
        "--symbol", "-s",
        type=str,
        default="BTC",
        help="Символ для тестирования (по умолчанию: BTC)"
    )
    
    parser.add_argument(
        "--symbols",
        type=str,
        help="Несколько символов через запятую (BTC,ETH,SOL)"
    )
    
    parser.add_argument(
        "--year", "-y",
        type=int,
        default=2024,
        help="Год для тестирования (по умолчанию: 2024)"
    )
    
    parser.add_argument(
        "--interval", "-i",
        type=str,
        default="1h",
        choices=["5m", "15m", "1h", "4h", "1d"],
        help="Интервал свечей (по умолчанию: 1h)"
    )
    
    # Параметры стратегии
    parser.add_argument(
        "--check-hours",
        type=int,
        default=4,
        help="Интервал проверки сигналов в часах (по умолчанию: 4)"
    )
    
    parser.add_argument(
        "--hold-hours",
        type=int,
        default=24,
        help="Максимальное время удержания позиции (по умолчанию: 24)"
    )
    
    parser.add_argument(
        "--sl",
        type=float,
        default=2.0,
        help="Stop Loss в процентах - fallback (по умолчанию: 2.0)"
    )
    
    parser.add_argument(
        "--tp",
        type=float,
        default=4.0,
        help="Take Profit в процентах - fallback (по умолчанию: 4.0)"
    )
    
    parser.add_argument(
        "--min-score",
        type=int,
        default=35,
        help="Минимальный score для входа (по умолчанию: 35)"
    )
    
    parser.add_argument(
        "--min-consensus",
        type=int,
        default=3,
        help="Минимум голосов стратегий для консенсуса (по умолчанию: 3)"
    )
    
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=0.5,
        help="Минимальная уверенность (по умолчанию: 0.5)"
    )
    
    parser.add_argument(
        "--cooldown",
        type=int,
        default=6,
        help="Минимум свечей между сделками (по умолчанию: 6)"
    )
    
    parser.add_argument(
        "--sl-atr",
        type=float,
        default=2.0,
        help="Множитель ATR для Stop Loss (по умолчанию: 2.0)"
    )
    
    parser.add_argument(
        "--tp-atr",
        type=float,
        default=4.0,
        help="Множитель ATR для Take Profit (по умолчанию: 4.0)"
    )
    
    # Brain параметры
    parser.add_argument(
        "--no-real-modules",
        action="store_true",
        help="Не использовать реальные модули бота (fallback анализ)"
    )
    
    parser.add_argument(
        "--no-brain-sl-tp",
        action="store_true",
        help="Не использовать SL/TP от Brain (использовать --sl/--tp)"
    )
    
    # Флаги
    parser.add_argument(
        "--download", "-d",
        action="store_true",
        help="Загрузить данные перед тестом"
    )
    
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Тихий режим (без вывода сделок)"
    )
    
    parser.add_argument(
        "--list-data",
        action="store_true",
        help="Показать доступные файлы данных"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Включить debug логирование"
    )
    
    args = parser.parse_args()
    
    # Debug mode
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logging.getLogger("app.backtesting").setLevel(logging.DEBUG)
    
    # Показать доступные данные
    if args.list_data:
        loader = HistoricalDataLoader()
        files = loader.get_available_files()
        
        if not files:
            print("\n📁 Нет загруженных данных. Используйте --download для загрузки.")
        else:
            print("\n📁 Доступные файлы данных:")
            print("-" * 50)
            for f in files:
                print(f"   {f['symbol']:>5} | {f['year']} | {f['interval']:>3} | {f['size_mb']:.1f} MB")
            print("-" * 50)
        return
    
    print("""
╔═══════════════════════════════════════════════════════════════════════╗
║     🔬 CRYPTO AI TRADER - BACKTEST SYSTEM with Decision Brain        ║
╚═══════════════════════════════════════════════════════════════════════╝
    """)
    
    # Параметры для бэктеста
    kwargs = {
        "interval": args.interval,
        "check_hours": args.check_hours,
        "hold_hours": args.hold_hours,
        "sl_percent": args.sl,
        "tp_percent": args.tp,
        "min_score": args.min_score,
        "min_consensus": args.min_consensus,
        "min_confidence": args.min_confidence,
        "cooldown": args.cooldown,
        "sl_atr": args.sl_atr,
        "tp_atr": args.tp_atr,
        "use_real_modules": not args.no_real_modules,
        "use_brain_sl_tp": not args.no_brain_sl_tp,
        "download": args.download,
        "verbose": not args.quiet
    }
    
    # Запуск
    if args.symbols:
        # Несколько символов
        symbols = [s.strip().upper() for s in args.symbols.split(",")]
        asyncio.run(run_multi_symbol(symbols, args.year, **kwargs))
    else:
        # Один символ
        asyncio.run(run_backtest(args.symbol.upper(), args.year, **kwargs))


if __name__ == "__main__":
    main()
