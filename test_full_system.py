#!/usr/bin/env python3
"""
ПОЛНЫЙ ИНТЕГРАЦИОННЫЙ ТЕСТ СИСТЕМЫ
Проверяет всю цепочку: данные → стратегии → консенсус → сигнал
"""

import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

async def test_full_pipeline():
    print("=" * 70)
    print("ПОЛНЫЙ ИНТЕГРАЦИОННЫЙ ТЕСТ CRYPTO BOT")
    print("=" * 70)
    
    results = {
        "technical_module": False,
        "strategies": {},
        "consensus": False,
        "brain": False,
        "signal_generator": False
    }
    
    # ============ ТЕСТ 1: Technical Module ============
    print("\n" + "=" * 50)
    print("1. TECHNICAL MODULE")
    print("=" * 50)
    
    tech_result = None
    data = {}
    
    try:
        from app.modules.technical import TechnicalModule
        
        tech = TechnicalModule()
        tech_result = await tech.deep_analyze("BTC", "SWING")
        
        data = tech_result.get("data", {})
        
        # Проверяем ключевые поля
        required_fields = [
            "current_price", "trend", "rsi_14", "rsi_14_prev",
            "macd_histogram", "macd_histogram_prev", "obv_trend",
            "ema_21", "ema_50", "swing_high", "swing_low", "atr"
        ]
        
        missing = [f for f in required_fields if f not in data or data.get(f) is None]
        
        if not missing:
            print(f"✅ Все {len(required_fields)} ключевых полей присутствуют")
            results["technical_module"] = True
        else:
            print(f"⚠️ Отсутствуют поля: {missing}")
        
        print(f"   Price: ${data.get('current_price', 0):,.2f}")
        print(f"   Trend: {data.get('trend')}")
        print(f"   RSI: {data.get('rsi_14', 0):.1f}")
        print(f"   OBV Trend: {data.get('obv_trend')} (тип: {type(data.get('obv_trend')).__name__})")
        
    except Exception as e:
        print(f"❌ Technical Module ERROR: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # ============ ТЕСТ 2: Все стратегии ============
    print("\n" + "=" * 50)
    print("2. СТРАТЕГИИ (5 штук)")
    print("=" * 50)
    
    market_data = {"price": data.get("current_price", 100000)}
    technical_data = tech_result
    news_data = {"data": {}}
    whale_data = {"data": {"funding_rate": {"current": 0.0001}, "whale_sentiment": ""}}
    macro_data = {"data": {}}
    
    try:
        from app.trading.strategies.scalping import ScalpingStrategy
        from app.trading.strategies.swing import SwingStrategy
        from app.trading.strategies.hold import HoldStrategy
        from app.trading.strategies.smart_money import SmartMoneyStrategy
        from app.trading.strategies.divergence import DivergenceStrategy
        
        strategies = [
            ("Scalping", ScalpingStrategy()),
            ("Swing", SwingStrategy()),
            ("Hold", HoldStrategy()),
            ("SmartMoney", SmartMoneyStrategy()),
            ("Divergence", DivergenceStrategy()),
        ]
        
        votes = {"LONG": 0, "SHORT": 0, "NEUTRAL": 0}
        
        for name, strategy in strategies:
            try:
                signal = await strategy.analyze(
                    "BTC", market_data, technical_data, 
                    news_data, whale_data, macro_data
                )
                
                if signal:
                    direction = signal.direction.value
                    votes[direction] += 1
                    results["strategies"][name] = {
                        "status": "OK",
                        "direction": direction,
                        "score": signal.score,
                        "confidence": signal.confidence
                    }
                    print(f"✅ {name:15} → {direction:6} (score={signal.score:+.0f}, conf={signal.confidence:.2f})")
                else:
                    votes["NEUTRAL"] += 1
                    results["strategies"][name] = {"status": "OK", "direction": "NEUTRAL", "score": 0}
                    print(f"⚪ {name:15} → NEUTRAL")
                    
            except Exception as e:
                results["strategies"][name] = {"status": "ERROR", "error": str(e)}
                print(f"❌ {name:15} → ERROR: {e}")
        
        print(f"\n   Голоса: LONG={votes['LONG']}, SHORT={votes['SHORT']}, NEUTRAL={votes['NEUTRAL']}")
        
        # Считаем сколько стратегий отработали без ошибок
        ok_count = sum(1 for s in results["strategies"].values() if s["status"] == "OK")
        print(f"   Работают: {ok_count}/5")
        
    except Exception as e:
        print(f"❌ Strategies ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    # ============ ТЕСТ 3: Consensus Engine ============
    print("\n" + "=" * 50)
    print("3. CONSENSUS ENGINE")
    print("=" * 50)
    
    try:
        from app.brain.consensus_engine import consensus_engine
        from app.brain.market_regime import market_regime_detector
        
        # Определяем режим рынка
        regime = await market_regime_detector.detect("BTC", tech_result)
        print(f"   Market Regime: {regime.primary_regime.value} (conf={regime.confidence:.2f})")
        
        # Собираем голоса
        consensus = await consensus_engine.collect_votes(
            symbol="BTC",
            market_data=market_data,
            technical_data=tech_result,
            news_data=news_data,
            whale_data=whale_data,
            macro_data=macro_data,
            regime=regime,
            strategy_performance={}
        )
        
        print(f"\n   Consensus Type: {consensus.consensus_type.value}")
        print(f"   Direction: {consensus.direction.value}")
        print(f"   Combined Score: {consensus.combined_score:+.0f}")
        print(f"   Combined Confidence: {consensus.combined_confidence:.2f}")
        print(f"   Votes: LONG={consensus.votes_long}, SHORT={consensus.votes_short}, NEUTRAL={consensus.votes_neutral}")
        print(f"   Has Conflict: {consensus.has_conflict}")
        
        if consensus.votes:
            print(f"\n   Детальные голоса:")
            for vote in consensus.votes:
                print(f"      • {vote.strategy_name:20} → {vote.direction.value:8} (score={vote.score:+.0f}, weight={vote.weight:.2f})")
        
        results["consensus"] = True
        
    except Exception as e:
        print(f"❌ Consensus ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    # ============ ТЕСТ 4: Decision Brain ============
    print("\n" + "=" * 50)
    print("4. DECISION BRAIN")
    print("=" * 50)
    
    try:
        from app.brain.decision_brain import decision_brain
        
        decision = await decision_brain.decide("BTC")
        
        print(f"   Action: {decision.action}")
        print(f"   Score: {decision.final_score:+.0f}")
        print(f"   Confidence: {decision.final_confidence:.2f}")
        print(f"   Market Regime: {decision.market_regime.value}")
        print(f"   Consensus Type: {decision.consensus_type.value}")
        
        if decision.action != "SKIP":
            print(f"\n   Entry: ${decision.entry_price:,.2f}")
            print(f"   SL: ${decision.stop_loss:,.2f}")
            print(f"   TP: ${decision.take_profit:,.2f}")
        
        print(f"\n   Strategy Votes:")
        for strategy, vote in decision.strategy_votes.items():
            print(f"      • {strategy:20} → {vote}")
        
        if decision.risk_warnings:
            print(f"\n   ⚠️ Warnings:")
            for w in decision.risk_warnings:
                print(f"      - {w}")
        
        results["brain"] = True
        
    except Exception as e:
        print(f"❌ Decision Brain ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    # ============ ТЕСТ 5: Signal Generator ============
    print("\n" + "=" * 50)
    print("5. SIGNAL GENERATOR")
    print("=" * 50)
    
    try:
        from app.trading.signal_generator import signal_generator
        
        signal = await signal_generator.generate_signal_via_brain("BTC")
        
        if signal:
            print(f"✅ Signal Generated!")
            print(f"   Direction: {signal.direction}")
            print(f"   Score: {signal.score}")
            print(f"   Confidence: {signal.confidence:.2f}")
            print(f"   Entry: ${signal.entry_price:,.2f}")
            print(f"   SL: ${signal.stop_loss:,.2f}")
            print(f"   TP: ${signal.take_profit:,.2f}")
            print(f"   RR: {signal.risk_reward:.2f}")
            print(f"   Reasoning: {signal.reasoning[:80]}...")
            results["signal_generator"] = True
        else:
            print(f"⚪ No signal generated (фильтры не пройдены)")
            # Это не ошибка - просто условия не подходят
            results["signal_generator"] = True
        
    except Exception as e:
        print(f"❌ Signal Generator ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    # ============ ИТОГИ ============
    print("\n" + "=" * 70)
    print("РЕЗУЛЬТАТ")
    print("=" * 70)
    
    components = {
        "Technical Module": results["technical_module"],
        "Strategies (5)": all(s["status"] == "OK" for s in results["strategies"].values()) if results["strategies"] else False,
        "Consensus Engine": results["consensus"],
        "Decision Brain": results["brain"],
        "Signal Generator": results["signal_generator"]
    }
    
    passed = sum(1 for v in components.values() if v)
    total = len(components)
    
    for name, status in components.items():
        icon = "✅" if status else "❌"
        print(f"   {icon} {name}")
    
    print(f"\n   ИТОГО: {passed}/{total} компонентов работают")
    
    if passed == total:
        print("\n🎉 СИСТЕМА ПОЛНОСТЬЮ РАБОТОСПОСОБНА!")
    elif passed >= 3:
        print("\n⚠️ Система частично работает, есть проблемы")
    else:
        print("\n❌ Система требует исправлений")
    
    return passed == total


if __name__ == "__main__":
    success = asyncio.run(test_full_pipeline())
    sys.exit(0 if success else 1)
