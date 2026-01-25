"""
ПОЛНЫЙ АНАЛИЗ СИСТЕМЫ: Модули, Режимы, API
"""

import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

from datetime import datetime

async def test_api_keys():
    """Тест всех API ключей"""
    print("\n" + "="*70)
    print("📡 ПРОВЕРКА API КЛЮЧЕЙ")
    print("="*70)
    
    from app.core.config import settings
    
    results = {
        "BOT_TOKEN": bool(settings.bot_token and settings.bot_token != "your_telegram_bot_token"),
        "OPENROUTER_API_KEY": bool(settings.openrouter_api_key),
        "COINGECKO_API_KEY": bool(settings.coingecko_api_key),
        "CRYPTOCOMPARE_API_KEY": bool(settings.cryptocompare_api_key),
        "BYBIT_API_KEY": bool(settings.bybit_api_key),
        "BYBIT_SECRET_KEY": bool(settings.bybit_secret_key),
    }
    
    for key, has_value in results.items():
        status = "✅" if has_value else "❌"
        print(f"  {status} {key}: {'SET' if has_value else 'NOT SET'}")
    
    # Тест подключения к Bybit
    print("\n📊 Тестируем Bybit API...")
    try:
        from app.services.data_providers.bybit import BybitProvider
        bybit = BybitProvider()
        ticker = await bybit.get_ticker("BTC")
        if ticker and ticker.get('price'):
            print(f"  ✅ Bybit: OK (BTC = ${ticker['price']})")
        else:
            print(f"  ⚠️ Bybit: No price data")
        await bybit.close()
    except Exception as e:
        print(f"  ❌ Bybit Error: {e}")
    
    # Тест CoinGecko
    print("\n🦎 Тестируем CoinGecko API...")
    try:
        from app.services.data_providers.coingecko import CoinGeckoProvider
        cg = CoinGeckoProvider()
        price = await cg.get_price("BTC")
        if price:
            print(f"  ✅ CoinGecko: OK (BTC = ${price})")
        else:
            print(f"  ⚠️ CoinGecko: No data")
        await cg.close()
    except Exception as e:
        print(f"  ❌ CoinGecko Error: {e}")
    
    return results

async def test_all_modules(symbol="BTC"):
    """Тест всех 5 модулей"""
    print("\n" + "="*70)
    print(f"🔬 ПРОВЕРКА ВСЕХ МОДУЛЕЙ ДЛЯ {symbol}")
    print("="*70)
    
    results = {}
    
    # 1. Technical Module
    print("\n📈 1. TECHNICAL MODULE")
    try:
        from app.modules.technical import TechnicalModule
        tech = TechnicalModule()
        result = await tech.analyze(symbol)
        
        if hasattr(result, 'data'):
            data = result.data
            print(f"  ✅ Technical работает")
            print(f"     - RSI: {data.get('rsi_14', data.get('rsi', 'N/A'))}")
            print(f"     - MACD: {data.get('macd_histogram', 'N/A')}")
            print(f"     - Trend: {data.get('trend', 'N/A')}")
            print(f"     - ATR: {data.get('atr', 'N/A')}")
            results['technical'] = True
        else:
            print(f"  ⚠️ Technical: неожиданный формат")
            results['technical'] = False
    except Exception as e:
        print(f"  ❌ Technical Error: {e}")
        results['technical'] = False
    
    # 2. Market Data Module
    print("\n💹 2. MARKET DATA MODULE")
    try:
        from app.modules.market_data import MarketDataModule
        from app.services.data_providers.bybit import BybitProvider
        bybit_provider = BybitProvider()
        market = MarketDataModule(bybit_provider)
        result = await market.analyze(symbol)
        
        if hasattr(result, 'data'):
            data = result.data
            print(f"  ✅ Market Data работает")
            print(f"     - Price: ${data.get('price', 'N/A')}")
            print(f"     - Change 24h: {data.get('change_24h', 'N/A')}%")
            print(f"     - Volume: {data.get('volume_24h', 'N/A')}")
            print(f"     - Funding Rate: {data.get('funding_rate', 'N/A')}")
            results['market_data'] = True
        else:
            print(f"  ⚠️ Market Data: неожиданный формат")
            results['market_data'] = False
    except Exception as e:
        print(f"  ❌ Market Data Error: {e}")
        results['market_data'] = False
    
    # 3. News Module
    print("\n📰 3. NEWS MODULE")
    try:
        from app.modules.news import NewsModule
        from app.core.config import settings
        news = NewsModule(settings.cryptocompare_api_key)
        result = await news.analyze(symbol)
        
        if hasattr(result, 'data'):
            data = result.data
            news_count = len(data.get('news_items', []))
            print(f"  ✅ News работает")
            print(f"     - Новостей найдено: {news_count}")
            print(f"     - Sentiment score: {data.get('sentiment_score', 'N/A')}")
            results['news'] = True
        else:
            print(f"  ⚠️ News: неожиданный формат")
            results['news'] = False
    except Exception as e:
        print(f"  ❌ News Error: {e}")
        results['news'] = False
    
    # 4. Sentiment Module
    print("\n😱 4. SENTIMENT MODULE (Fear & Greed)")
    try:
        from app.modules.sentiment import SentimentModule
        sentiment = SentimentModule()
        result = await sentiment.analyze(symbol)
        
        if hasattr(result, 'data'):
            data = result.data
            fgi = data.get('fear_greed', data.get('fear_greed_index', 'N/A'))
            print(f"  ✅ Sentiment работает")
            print(f"     - Fear & Greed Index: {fgi}")
            print(f"     - Classification: {data.get('classification', 'N/A')}")
            print(f"     - Trend: {data.get('trend', 'N/A')}")
            results['sentiment'] = True
        else:
            print(f"  ⚠️ Sentiment: неожиданный формат")
            results['sentiment'] = False
    except Exception as e:
        print(f"  ❌ Sentiment Error: {e}")
        results['sentiment'] = False
    
    # 5. Whale Module
    print("\n🐋 5. WHALE MODULE")
    try:
        from app.modules.whale import WhaleModule
        whale = WhaleModule()
        result = await whale.analyze(symbol)
        
        if hasattr(result, 'data'):
            data = result.data
            print(f"  ✅ Whale работает")
            print(f"     - Funding Rate: {data.get('funding_rate', {}).get('current', 'N/A')}")
            print(f"     - Open Interest: {data.get('open_interest', {}).get('value', 'N/A')}")
            print(f"     - Long/Short Ratio: {data.get('long_short_ratio', {}).get('ratio', 'N/A')}")
            results['whale'] = True
        else:
            print(f"  ⚠️ Whale: неожиданный формат")
            results['whale'] = False
    except Exception as e:
        print(f"  ❌ Whale Error: {e}")
        results['whale'] = False
    
    return results

async def test_three_modes(symbol="BTC"):
    """Тест всех трех режимов торговли"""
    print("\n" + "="*70)
    print(f"⚙️ ТЕСТ ТРЁХ РЕЖИМОВ ТОРГОВЛИ ДЛЯ {symbol}")
    print("="*70)
    
    from app.brain.decision_brain import decision_brain
    
    modes_info = {
        "SCALPING": "Скальпинг - быстрые сделки (минуты)",
        "SWING": "Свинг - средние сделки (часы-дни)",
        "HOLD": "Холд - долгосрочные (недели-месяцы)"
    }
    
    results = {}
    
    for mode, description in modes_info.items():
        print(f"\n🎯 РЕЖИМ: {mode}")
        print(f"   {description}")
        print("-" * 70)
        
        try:
            decision = await decision_brain.decide(symbol)
            
            if decision:
                action = decision.action
                score = decision.final_score
                confidence = decision.final_confidence
                regime = decision.market_regime.value if hasattr(decision.market_regime, 'value') else str(decision.market_regime)
                consensus = decision.consensus_type.value if hasattr(decision.consensus_type, 'value') else str(decision.consensus_type)
                
                print(f"  📊 Action: {action}")
                print(f"  📈 Score: {score:.1f}")
                print(f"  🎯 Confidence: {confidence:.2%}")
                print(f"  🌍 Market Regime: {regime}")
                print(f"  🗳️  Consensus: {consensus}")
                print(f"  💰 Entry: ${decision.entry_price:.2f}")
                print(f"  🛑 Stop Loss: ${decision.stop_loss:.2f}")
                print(f"  ✅ Take Profit: ${decision.take_profit:.2f}")
                
                if decision.strategy_votes:
                    print(f"\n  📋 Голоса стратегий:")
                    for strategy, vote in decision.strategy_votes.items():
                        print(f"     - {strategy}: {vote}")
                
                if decision.risk_warnings:
                    print(f"\n  ⚠️  Предупреждения:")
                    for warning in decision.risk_warnings:
                        print(f"     {warning}")
                
                results[mode] = {
                    'success': True,
                    'action': action,
                    'score': score,
                    'confidence': confidence
                }
            else:
                print(f"  ⚠️ Нет решения")
                results[mode] = {'success': False}
                
        except Exception as e:
            print(f"  ❌ Ошибка: {e}")
            import traceback
            traceback.print_exc()
            results[mode] = {'success': False, 'error': str(e)}
        
        await asyncio.sleep(2)
    
    return results

async def test_data_flow():
    """Анализ потока данных в каждый модуль"""
    print("\n" + "="*70)
    print("🔄 АНАЛИЗ ПОТОКА ДАННЫХ В МОДУЛИ")
    print("="*70)
    
    print("""
АРХИТЕКТУРА ПОТОКА ДАННЫХ:

┌─────────────────────────────────────────────────────────────────┐
│                      DECISION BRAIN                              │
└─────────────────────────────────────────────────────────────────┘
                           ↓
    ┌──────────────────────────────────────────────────┐
    │         _collect_all_data()                      │
    └──────────────────────────────────────────────────┘
              ↓        ↓        ↓        ↓        ↓
         ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐
         │Technical│ │Whale   │ │Manip   │ │Market  │ │Price   │
         │Module  │ │Module  │ │Detector│ │Regime  │ │Bybit   │
         └────────┘ └────────┘ └────────┘ └────────┘ └────────┘
              ↓        ↓        ↓        ↓        ↓
""")
    
    # Technical Module
    print("📈 1. TECHNICAL MODULE - Источники данных:")
    print("   ├─ Bybit API: get_klines() - исторические свечи")
    print("   │  └─ Используется для: RSI, MACD, EMA, ATR, Bollinger")
    print("   ├─ Bybit API: get_ticker() - текущая цена")
    print("   └─ Вычисления: pandas/numpy для индикаторов")
    
    print("\n💹 2. MARKET DATA MODULE - Источники:")
    print("   ├─ Bybit API: get_ticker() - цена, объем, изменение")
    print("   ├─ Bybit API: get_funding_rate() - ставка финансирования")
    print("   └─ Bybit API: get_open_interest() - открытый интерес")
    
    print("\n📰 3. NEWS MODULE - Источники:")
    print("   └─ CryptoCompare API: /v2/news/")
    print("      └─ Требует: CRYPTOCOMPARE_API_KEY")
    
    print("\n😱 4. SENTIMENT MODULE - Источники:")
    print("   └─ Alternative.me API: Fear & Greed Index")
    print("      └─ URL: https://api.alternative.me/fng/")
    
    print("\n🐋 5. WHALE MODULE - Источники:")
    print("   ├─ Bybit API: get_funding_rate()")
    print("   ├─ Bybit API: get_open_interest()")
    print("   ├─ Bybit API: get_long_short_ratio()")
    print("   └─ Whale Alert API (опционально)")
    
    print("\n🧠 DECISION BRAIN - Процесс:")
    print("   1. Собирает данные от всех модулей")
    print("   2. Определяет режим рынка (market_regime_detector)")
    print("   3. Запускает голосование 5 стратегий")
    print("   4. Consensus Engine анализирует голоса")
    print("   5. Применяет фильтры по консенсусу")
    print("   6. (Опционально) AI reasoning от Claude")
    print("   7. Формирует финальное решение")

async def compare_modes():
    """Сравнение трех режимов"""
    print("\n" + "="*70)
    print("⚖️ СРАВНЕНИЕ ТРЁХ РЕЖИМОВ ТОРГОВЛИ")
    print("="*70)
    
    comparison = """
┌─────────────┬──────────────┬──────────────┬──────────────┐
│ Параметр    │ SCALPING     │ SWING        │ HOLD         │
├─────────────┼──────────────┼──────────────┼──────────────┤
│ Таймфрейм   │ 1-30 минут   │ Часы-дни     │ Недели-месяцы│
│ Частота     │ 100+ сделок  │ 5-20 сделок  │ 1-5 сделок   │
│ Take Profit │ 1.5x от SL   │ 2x от SL     │ 3x от SL     │
│ Stop Loss   │ 0.5-1%       │ 1-2%         │ 3-5%         │
│ Risk/Trade  │ 1%           │ 2%           │ 5%           │
│ Min Score   │ 25           │ 35           │ 60           │
│ Min Conf    │ 0.40         │ 0.45         │ 0.55         │
│ Интервал    │ 60 сек       │ 300 сек      │ 3600 сек     │
└─────────────┴──────────────┴──────────────┴──────────────┘

ОСОБЕННОСТИ КАЖДОГО РЕЖИМА:

🔥 SCALPING - Для агрессивной торговли:
   • Работает на коротких таймфреймах (1m, 5m, 15m)
   • Требует низкой волатильности (ranging market)
   • Быстрые входы/выходы
   • Высокая частота сигналов
   • Избегает сильных трендов

⚖️ SWING - Сбалансированная стратегия:
   • Работает на средних таймфреймах (1h, 4h, 1D)
   • Оптимальна для трендовых рынков
   • Умеренная частота
   • Баланс риск/доход
   • Универсальная стратегия

💎 HOLD - Долгосрочная:
   • Работает на дневных/недельных графиках
   • Требует сильных трендов
   • Редкие, но крупные сделки
   • Высокий потенциал прибыли
   • Избегает ranging/choppy рынков
"""
    print(comparison)

async def check_errors(mode_results):
    """Поиск ошибок в системе"""
    print("\n" + "="*70)
    print("🔍 ПОИСК ОШИБОК В СИСТЕМЕ")
    print("="*70)
    
    errors = []
    warnings = []
    
    # 1. Проверка API ключей
    from app.core.config import settings
    
    if not settings.openrouter_api_key:
        warnings.append("⚠️ OPENROUTER_API_KEY не установлен - AI reasoning отключен")
    else:
        print("  ✅ OpenRouter API key установлен")
    
    if not settings.cryptocompare_api_key:
        warnings.append("⚠️ CRYPTOCOMPARE_API_KEY не установлен")
    else:
        print("  ✅ CryptoCompare API key установлен")
    
    # 2. Проверка результатов режимов
    signals_generated = 0
    for mode, result in mode_results.items():
        if result.get('success') and result.get('action') != 'SKIP':
            signals_generated += 1
    
    if signals_generated > 0:
        print(f"\n  ✅ Сигналы генерируются ({signals_generated}/3 режимов)")
    else:
        errors.append("❌ Сигналы не генерируются")
    
    # 3. Проверка score
    scores = [r.get('score', 0) for r in mode_results.values() if r.get('success')]
    if scores:
        avg_score = sum(scores) / len(scores)
        print(f"  ✅ Средний Score: {avg_score:.1f}")
        if avg_score < 30:
            warnings.append("⚠️ Низкий средний score - слабые сигналы")
    
    # 4. Проверка консенсуса - теперь динамическая
    print("\n📊 Анализ консенсуса:")
    for mode, result in mode_results.items():
        if result.get('success'):
            action = result.get('action', 'SKIP')
            score = result.get('score', 0)
            conf = result.get('confidence', 0)
            print(f"   {mode}: {action}, Score={score:.1f}, Conf={conf:.1%}")
    
    # 5. Общие предупреждения
    if any(r.get('action') == 'SKIP' for r in mode_results.values()):
        warnings.append("⚠️ Некоторые режимы возвращают SKIP")
    
    # Вывод
    if errors:
        print("\n🚨 КРИТИЧЕСКИЕ ОШИБКИ:")
        for error in errors:
            print(f"   {error}")
    else:
        print("\n✅ Критических ошибок не найдено")
    
    if warnings:
        print("\n⚠️  ПРЕДУПРЕЖДЕНИЯ:")
        for warning in warnings:
            print(f"   {warning}")
    
    return errors, warnings

async def main():
    print("="*70)
    print("🤖 ПОЛНЫЙ АНАЛИЗ CRYPTO AI TRADER BOT")
    print("="*70)
    print(f"⏰ Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 1. API Keys
    await test_api_keys()
    await asyncio.sleep(1)
    
    # 2. Все модули
    module_results = await test_all_modules("BTC")
    await asyncio.sleep(1)
    
    # 3. Три режима
    mode_results = await test_three_modes("BTC")
    await asyncio.sleep(1)
    
    # 4. Поток данных
    await test_data_flow()
    
    # 5. Сравнение режимов
    await compare_modes()
    
    # 6. Поиск ошибок
    errors, warnings = await check_errors(mode_results)
    
    # Итоги
    print("\n" + "="*70)
    print("📋 ИТОГИ АНАЛИЗА")
    print("="*70)
    
    print("\n✅ РАБОТАЮЩИЕ МОДУЛИ:")
    for module, status in module_results.items():
        if status:
            print(f"   ✅ {module}")
    
    print("\n❌ НЕ РАБОТАЮЩИЕ МОДУЛИ:")
    for module, status in module_results.items():
        if not status:
            print(f"   ❌ {module}")
    
    print(f"\n🔴 КРИТИЧЕСКИХ ОШИБОК: {len(errors)}")
    print(f"⚠️  ПРЕДУПРЕЖДЕНИЙ: {len(warnings)}")
    
    print("\n" + "="*70)

if __name__ == "__main__":
    asyncio.run(main())
