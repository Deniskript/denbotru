# test_strategies_part2.py
import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

async def test():
    from app.trading.strategies.scalping import ScalpingStrategy
    from app.trading.strategies.divergence import DivergenceStrategy
    from app.modules.technical import TechnicalModule
    
    tech = TechnicalModule()
    tech_result = await tech.deep_analyze("BTC", "SWING")
    
    # Подготовка данных
    market_data = {"price": tech_result["data"].get("current_price", 100000)}
    technical_data = tech_result
    news_data = {"data": {}}
    whale_data = {"data": {"funding_rate": {"current": 0.0001}}}
    macro_data = {"data": {}}
    
    print("=" * 50)
    print("ТЕСТ SCALPING STRATEGY")
    print("=" * 50)
    
    scalping = ScalpingStrategy()
    signal = await scalping.analyze("BTC", market_data, technical_data, news_data, whale_data, macro_data)
    
    if signal:
        print(f"✅ Signal: {signal.direction.value}")
        print(f"   Score: {signal.score}")
        print(f"   Confidence: {signal.confidence:.2f}")
        print(f"   Reasoning: {signal.reasoning[:100]}")
    else:
        print("⚪ No signal (это нормально если нет условий)")
    
    print("\n" + "=" * 50)
    print("ТЕСТ DIVERGENCE STRATEGY")
    print("=" * 50)
    
    divergence = DivergenceStrategy()
    signal = await divergence.analyze("BTC", market_data, technical_data, news_data, whale_data, macro_data)
    
    if signal:
        print(f"✅ Signal: {signal.direction.value}")
        print(f"   Score: {signal.score}")
        print(f"   Confidence: {signal.confidence:.2f}")
        print(f"   Reasoning: {signal.reasoning[:100]}")
    else:
        print("⚪ No signal (это нормально если нет дивергенций)")
    
    print("\n✅ Обе стратегии работают без ошибок!")

if __name__ == "__main__":
    asyncio.run(test())
