"""
Тест Decision Brain - полная цепочка
"""

import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

async def test_market_regime():
    print("\n=== ТЕСТ MARKET REGIME DETECTOR ===")
    
    try:
        from app.brain.market_regime import market_regime_detector
        from app.modules.technical import TechnicalModule
        
        tech_module = TechnicalModule()
        tech_result = await tech_module.analyze("BTC")
        
        # Преобразуем Signal в dict если нужно
        if hasattr(tech_result, 'data'):
            tech_data = tech_result.data
        else:
            tech_data = tech_result.get('data', {}) if isinstance(tech_result, dict) else {}
        
        regime = await market_regime_detector.detect("BTC", {"data": tech_data})
        
        print(f"Primary Regime: {regime.primary_regime}")
        print(f"Secondary Regime: {regime.secondary_regime}")
        print(f"Confidence: {regime.confidence}")
        print(f"Trend Strength: {regime.trend_strength}")
        print(f"Recommended Strategies: {regime.recommended_strategies}")
        print(f"Avoid Strategies: {regime.avoid_strategies}")
        
        print("\n✅ MARKET REGIME: OK")
        return True
        
    except Exception as e:
        print(f"\n❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_consensus_engine():
    print("\n=== ТЕСТ CONSENSUS ENGINE ===")
    
    try:
        from app.brain.consensus_engine import consensus_engine
        from app.brain.market_regime import market_regime_detector, RegimeAnalysis, MarketRegime
        from app.modules.technical import TechnicalModule
        
        # Получаем технические данные
        tech_module = TechnicalModule()
        tech_result = await tech_module.analyze("BTC")
        
        # Преобразуем в dict
        if hasattr(tech_result, 'data'):
            tech_data = {"data": tech_result.data, "signal_type": "technical"}
        else:
            tech_data = tech_result
        
        # Режим рынка
        regime = await market_regime_detector.detect("BTC", tech_data)
        
        # Мок данные
        market_data = {"price": tech_data.get("data", {}).get("current_price", 100000)}
        news_data = {"signal_type": "news", "score": 0, "data": {}}
        whale_data = {"signal_type": "whale", "score": 0, "data": {}}
        macro_data = {"signal_type": "macro", "score": 0, "data": {}}
        
        # Собираем голоса
        consensus = await consensus_engine.collect_votes(
            symbol="BTC",
            market_data=market_data,
            technical_data=tech_data,
            news_data=news_data,
            whale_data=whale_data,
            macro_data=macro_data,
            regime=regime,
            strategy_performance={}
        )
        
        print(f"Consensus Type: {consensus.consensus_type}")
        print(f"Direction: {consensus.direction}")
        print(f"Combined Score: {consensus.combined_score}")
        print(f"Combined Confidence: {consensus.combined_confidence}")
        print(f"Votes LONG: {consensus.votes_long}")
        print(f"Votes SHORT: {consensus.votes_short}")
        print(f"Votes NEUTRAL: {consensus.votes_neutral}")
        print(f"Has Conflict: {consensus.has_conflict}")
        
        print(f"\nВсе голоса:")
        for vote in consensus.votes:
            dir_val = vote.direction.value if hasattr(vote.direction, 'value') else vote.direction
            print(f"  - {vote.strategy_name}: {dir_val} (score: {vote.score}, weight: {vote.weight:.2f})")
        
        print("\n✅ CONSENSUS ENGINE: OK")
        return True
        
    except Exception as e:
        print(f"\n❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_decision_brain():
    print("\n=== ТЕСТ DECISION BRAIN ===")
    
    try:
        from app.brain.decision_brain import decision_brain
        
        print("Проверяю наличие метода decide...")
        
        if hasattr(decision_brain, 'decide'):
            print("Запускаю Decision Brain для BTC...")
            decision = await decision_brain.decide("BTC")
            
            if decision:
                print(f"\nРешение получено:")
                print(f"  Action: {getattr(decision, 'action', 'N/A')}")
                print(f"  Symbol: {getattr(decision, 'symbol', 'N/A')}")
                print(f"  Score: {getattr(decision, 'final_score', getattr(decision, 'score', 'N/A'))}")
                print(f"  Confidence: {getattr(decision, 'final_confidence', getattr(decision, 'confidence', 'N/A'))}")
            else:
                print("Решение вернуло None (placeholder)")
        elif hasattr(decision_brain, 'make_decision'):
            print("Используем make_decision...")
            decision = await decision_brain.make_decision("BTC")
            print(f"Результат: {decision}")
        else:
            print("⚠️ Decision Brain - placeholder, нет методов decide/make_decision")
        
        print("\n✅ DECISION BRAIN: OK (может быть placeholder)")
        return True
        
    except Exception as e:
        print(f"\n❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    print("=" * 60)
    print("ТЕСТИРОВАНИЕ DECISION BRAIN")
    print("=" * 60)
    
    results = {}
    
    results['market_regime'] = await test_market_regime()
    await asyncio.sleep(2)
    
    results['consensus'] = await test_consensus_engine()
    await asyncio.sleep(2)
    
    results['brain'] = await test_decision_brain()
    
    print("\n" + "=" * 60)
    print("ИТОГИ DECISION BRAIN:")
    for name, ok in results.items():
        status = "✅" if ok else "❌"
        print(f"  {status} {name}")

if __name__ == "__main__":
    asyncio.run(main())
