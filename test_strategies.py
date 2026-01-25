"""
Тест всех торговых стратегий
"""

import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

SYMBOL = "BTC"

# Мок данные для тестирования стратегий
MOCK_MARKET_DATA = {
    "price": 100000,
    "spread_percent": 0.05,
    "price_change_1m": 0.5,
    "ath": 110000,
    "change_30d": 5.0
}

MOCK_TECHNICAL_DATA = {
    "signal_type": "technical",
    "score": 30,
    "confidence": 0.7,
    "data": {
        "trend": "bullish",
        "trend_strength": 60,
        "rsi_14": 55,
        "macd_signal": "bullish",
        "ema_21": 99000,
        "ema_50": 98000,
        "ema_200": 95000,
        "atr": 1500,
        "atr_percent": 1.5,
        "support_levels": [98000, 96000],
        "resistance_levels": [102000, 105000],
        "swing_high": 102000,
        "swing_low": 97000,
        "volume_ratio": 1.2,
        "bb_width": 3000,
        "current_price": 100000
    }
}

MOCK_NEWS_DATA = {
    "signal_type": "news",
    "score": 10,
    "confidence": 0.6,
    "data": {
        "important_news": [],
        "overall_sentiment": 0.1
    }
}

MOCK_WHALE_DATA = {
    "signal_type": "whale",
    "score": 20,
    "confidence": 0.7,
    "data": {
        "funding_rate": {"current": 0.0001},
        "open_interest": {"current": 1000000, "change_24h": 5},
        "long_short_ratio": {"ratio": 1.1},
        "whale_sentiment": "neutral"
    }
}

MOCK_MACRO_DATA = {
    "signal_type": "macro",
    "score": 5,
    "confidence": 0.5,
    "data": {
        "sentiment": "neutral",
        "vix_level": 15,
        "dxy_trend": "down"
    }
}

async def test_strategy(strategy_class, name):
    print(f"\n=== ТЕСТ {name.upper()} ===")
    
    try:
        strategy = strategy_class()
        
        print(f"Название: {strategy.name}")
        print(f"Описание: {getattr(strategy, 'description', 'N/A')[:50]}...")
        
        # Запускаем анализ
        signal = await strategy.analyze(
            symbol=SYMBOL,
            market_data=MOCK_MARKET_DATA,
            technical_data=MOCK_TECHNICAL_DATA,
            news_data=MOCK_NEWS_DATA,
            whale_data=MOCK_WHALE_DATA,
            macro_data=MOCK_MACRO_DATA
        )
        
        if signal:
            direction = signal.direction.value if hasattr(signal.direction, 'value') else signal.direction
            print(f"\n📊 СИГНАЛ ПОЛУЧЕН:")
            print(f"  - Direction: {direction}")
            print(f"  - Score: {signal.score}")
            print(f"  - Confidence: {signal.confidence}")
            print(f"  - Entry: {signal.entry_price}")
            print(f"  - SL: {signal.stop_loss}")
            print(f"  - TP: {signal.take_profit}")
        else:
            print(f"\n⚪ Нет сигнала (это нормально)")
        
        print(f"\n✅ {name}: OK")
        return True
        
    except Exception as e:
        print(f"\n❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    print("=" * 60)
    print("ТЕСТИРОВАНИЕ СТРАТЕГИЙ")
    print("=" * 60)
    
    from app.trading.strategies.scalping import ScalpingStrategy
    from app.trading.strategies.swing import SwingStrategy
    from app.trading.strategies.hold import HoldStrategy
    from app.trading.strategies.smart_money import SmartMoneyStrategy
    from app.trading.strategies.divergence import DivergenceStrategy
    
    strategies = [
        (ScalpingStrategy, "Scalping"),
        (SwingStrategy, "Swing"),
        (HoldStrategy, "Hold"),
        (SmartMoneyStrategy, "Smart Money"),
        (DivergenceStrategy, "Divergence"),
    ]
    
    results = {}
    
    for strategy_class, name in strategies:
        results[name] = await test_strategy(strategy_class, name)
        await asyncio.sleep(0.5)
    
    print("\n" + "=" * 60)
    print("ИТОГИ СТРАТЕГИЙ:")
    for name, ok in results.items():
        status = "✅" if ok else "❌"
        print(f"  {status} {name}")

if __name__ == "__main__":
    asyncio.run(main())
