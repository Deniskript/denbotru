#!/usr/bin/env python3
"""
МОНИТОРИНГ СИГНАЛОВ В РЕАЛЬНОМ ВРЕМЕНИ
Отслеживает работу всех стратегий и консенсуса
"""

import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

from datetime import datetime
import logging

# Настраиваем логирование
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# Отключаем лишние логи
logging.getLogger('aiohttp').setLevel(logging.WARNING)
logging.getLogger('asyncio').setLevel(logging.WARNING)


async def monitor_once():
    """Один цикл мониторинга"""
    from app.modules.technical import TechnicalModule
    from app.trading.strategies.scalping import ScalpingStrategy
    from app.trading.strategies.swing import SwingStrategy
    from app.trading.strategies.hold import HoldStrategy
    from app.trading.strategies.smart_money import SmartMoneyStrategy
    from app.trading.strategies.divergence import DivergenceStrategy
    from app.brain.market_regime import market_regime_detector
    from app.brain.consensus_engine import consensus_engine
    
    symbol = "BTC"
    
    # Получаем данные
    tech = TechnicalModule()
    tech_result = await tech.deep_analyze(symbol, "SWING")
    data = tech_result.get("data", {})
    
    current_price = data.get("current_price", 0)
    rsi = data.get("rsi_14", 50)
    trend = data.get("trend", "neutral")
    
    # Режим рынка
    regime = await market_regime_detector.detect(symbol, tech_result)
    
    print("\n" + "=" * 70)
    print(f"📊 {symbol} MONITOR | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    print(f"\n💰 Price: ${current_price:,.2f}")
    print(f"📈 Trend: {trend} | RSI: {rsi:.1f} | Regime: {regime.primary_regime.value}")
    
    # Подготовка данных
    market_data = {"price": current_price}
    technical_data = tech_result
    news_data = {"data": {}}
    whale_data = {"data": {"funding_rate": {"current": 0}, "whale_sentiment": ""}}
    macro_data = {"data": {}}
    
    # Тестируем стратегии
    strategies = [
        ("Scalping", ScalpingStrategy()),
        ("Swing", SwingStrategy()),
        ("Hold", HoldStrategy()),
        ("SmartMoney", SmartMoneyStrategy()),
        ("Divergence", DivergenceStrategy()),
    ]
    
    print("\n🎯 СТРАТЕГИИ:")
    print("-" * 50)
    
    votes = {"LONG": 0, "SHORT": 0, "NEUTRAL": 0}
    
    for name, strategy in strategies:
        try:
            signal = await strategy.analyze(
                symbol, market_data, technical_data,
                news_data, whale_data, macro_data
            )
            
            if signal:
                direction = signal.direction.value
                votes[direction] += 1
                icon = "🟢" if direction == "LONG" else "🔴"
                print(f"   {icon} {name:15} → {direction:6} | score={signal.score:+.0f} | conf={signal.confidence:.2f}")
                if signal.reasoning:
                    print(f"      └─ {signal.reasoning[:60]}...")
            else:
                votes["NEUTRAL"] += 1
                print(f"   ⚪ {name:15} → NEUTRAL")
                
        except Exception as e:
            print(f"   ❌ {name:15} → ERROR: {str(e)[:40]}")
    
    # Консенсус
    print("\n🗳️ КОНСЕНСУС:")
    print("-" * 50)
    
    try:
        consensus = await consensus_engine.collect_votes(
            symbol=symbol,
            market_data=market_data,
            technical_data=tech_result,
            news_data=news_data,
            whale_data=whale_data,
            macro_data=macro_data,
            regime=regime,
            strategy_performance={}
        )
        
        direction_icon = "🟢" if consensus.direction.value == "LONG" else "🔴" if consensus.direction.value == "SHORT" else "⚪"
        
        print(f"   Type: {consensus.consensus_type.value}")
        print(f"   {direction_icon} Direction: {consensus.direction.value}")
        print(f"   Score: {consensus.combined_score:+.0f} | Confidence: {consensus.combined_confidence:.2f}")
        print(f"   Votes: 🟢 LONG={consensus.votes_long} | 🔴 SHORT={consensus.votes_short} | ⚪ NEUTRAL={consensus.votes_neutral}")
        
        if consensus.has_conflict:
            print("   ⚠️ CONFLICT DETECTED!")
            
    except Exception as e:
        print(f"   ❌ ERROR: {e}")
    
    print("\n" + "=" * 70)


async def monitor_loop(interval: int = 60):
    """Непрерывный мониторинг"""
    print("\n🚀 ЗАПУСК МОНИТОРИНГА СИГНАЛОВ")
    print(f"   Интервал: {interval} секунд")
    print("   Нажмите Ctrl+C для остановки\n")
    
    while True:
        try:
            await monitor_once()
            print(f"\n⏳ Следующая проверка через {interval} секунд...")
            await asyncio.sleep(interval)
        except KeyboardInterrupt:
            print("\n\n👋 Мониторинг остановлен")
            break
        except Exception as e:
            print(f"\n❌ Ошибка: {e}")
            print(f"⏳ Повтор через {interval} секунд...")
            await asyncio.sleep(interval)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Мониторинг сигналов")
    parser.add_argument("--once", action="store_true", help="Выполнить один раз")
    parser.add_argument("--interval", type=int, default=60, help="Интервал в секундах (default: 60)")
    
    args = parser.parse_args()
    
    if args.once:
        asyncio.run(monitor_once())
    else:
        asyncio.run(monitor_loop(args.interval))
