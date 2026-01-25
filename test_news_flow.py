"""
Тест получения и использования новостей в боте
"""

import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

from datetime import datetime

async def test_news_module():
    """Тест модуля новостей"""
    print("\n" + "="*70)
    print("📰 ТЕСТ МОДУЛЯ НОВОСТЕЙ")
    print("="*70)
    
    from app.modules.news import NewsModule
    from app.core.config import settings
    
    news_module = NewsModule(settings.cryptocompare_api_key)
    
    for symbol in ["BTC", "ETH", "SOL"]:
        print(f"\n🔍 Получаем новости для {symbol}...")
        
        result = await news_module.deep_analyze(symbol)
        
        data = result.get("data", {})
        signal_type = result.get("signal_type", "neutral")
        score = result.get("score", 0)
        confidence = result.get("confidence", 0)
        
        print(f"\n📊 Результат анализа {symbol}:")
        print(f"   Signal: {signal_type}")
        print(f"   Score: {score}")
        print(f"   Confidence: {confidence:.2%}")
        print(f"   Новостей найдено: {data.get('news_count', 0)}")
        print(f"   Overall sentiment: {data.get('overall_sentiment', 0):.3f}")
        print(f"   Positive: {data.get('positive_count', 0)}")
        print(f"   Negative: {data.get('negative_count', 0)}")
        print(f"   Neutral: {data.get('neutral_count', 0)}")
        
        # Показываем новости
        news_items = data.get("news_items", [])
        if news_items:
            print(f"\n   📰 Последние новости:")
            for i, news in enumerate(news_items[:5], 1):
                title = news.get("title", "")[:60]
                source = news.get("source", "unknown")
                sentiment = news.get("sentiment", 0)
                emoji = "🟢" if sentiment > 0.2 else ("🔴" if sentiment < -0.2 else "⚪")
                print(f"   {i}. {emoji} [{source}] {title}...")
        
        # Важные новости
        important = data.get("important_news", [])
        if important:
            print(f"\n   🔥 Важные новости ({len(important)}):")
            for news in important[:3]:
                print(f"      - {news.get('title', '')[:50]}...")
        
        await asyncio.sleep(1)
    
    return True

async def test_news_in_brain():
    """Тест как Brain использует новости"""
    print("\n" + "="*70)
    print("🧠 КАК DECISION BRAIN ИСПОЛЬЗУЕТ НОВОСТИ")
    print("="*70)
    
    from app.brain.decision_brain import decision_brain
    
    symbol = "BTC"
    print(f"\n🔍 Запускаем полный анализ {symbol} через Brain...")
    
    # Получаем решение
    decision = await decision_brain.decide(symbol)
    
    if decision:
        print(f"\n📊 Решение Brain:")
        print(f"   Action: {decision.action}")
        print(f"   Score: {decision.final_score:.1f}")
        print(f"   Confidence: {decision.final_confidence:.2%}")
        print(f"   Market Regime: {decision.market_regime}")
        
        if decision.risk_warnings:
            print(f"\n   ⚠️ Предупреждения:")
            for warning in decision.risk_warnings[:5]:
                print(f"      {warning}")
        
        if decision.ai_reasoning:
            print(f"\n   🤖 AI Reasoning:")
            print(f"      {decision.ai_reasoning[:200]}...")
    
    return True

async def test_news_aggregator():
    """Тест агрегатора новостей"""
    print("\n" + "="*70)
    print("📡 ТЕСТ АГРЕГАТОРА НОВОСТЕЙ")
    print("="*70)
    
    try:
        from app.services.news.aggregator import news_aggregator
        
        print("\n🚀 Запускаем агрегатор...")
        await news_aggregator.start()
        
        # Ждём сбора новостей
        print("⏳ Ждём 10 секунд для сбора новостей...")
        await asyncio.sleep(10)
        
        # Получаем новости
        recent = await news_aggregator.get_recent_news(limit=10, hours=24)
        
        print(f"\n📰 Собрано новостей: {len(recent)}")
        
        for i, news in enumerate(recent[:5], 1):
            print(f"\n   {i}. [{news.source_type}] {news.source}")
            print(f"      {news.text[:80]}...")
            if news.classification:
                print(f"      Impact: {news.classification.impact.value}")
                print(f"      Sentiment: {news.classification.sentiment.value}")
        
        # Получаем сводку
        summary = await news_aggregator.get_news_summary(coins=["BTC", "ETH"])
        print(f"\n📊 Сводка новостей:")
        print(f"   Всего: {summary.get('total_news', 0)}")
        print(f"   Critical: {summary.get('critical_count', 0)}")
        print(f"   High Impact: {summary.get('high_impact_count', 0)}")
        print(f"   Avg Sentiment: {summary.get('average_sentiment', 0):.3f}")
        print(f"   Label: {summary.get('sentiment_label', 'unknown')}")
        
        await news_aggregator.stop()
        
    except Exception as e:
        print(f"⚠️ Агрегатор не доступен: {e}")
        print("   (Telegram мониторинг не настроен)")
    
    return True

async def show_news_flow():
    """Показать поток данных новостей"""
    print("\n" + "="*70)
    print("🔄 ПОТОК ДАННЫХ НОВОСТЕЙ В СИСТЕМЕ")
    print("="*70)
    
    flow = """
┌─────────────────────────────────────────────────────────────────────┐
│                    ИСТОЧНИКИ НОВОСТЕЙ                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │
│  │ CryptoCompare│  │   Telegram   │  │  RSS Feeds   │               │
│  │     API      │  │   Каналы     │  │              │               │
│  │   ✅ Active  │  │  ⏸️ Pending  │  │  ⏸️ Pending  │               │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘               │
│         │                 │                 │                        │
│         └────────────┬────┴─────────────────┘                        │
│                      ▼                                               │
│         ┌────────────────────────┐                                   │
│         │    News Aggregator     │                                   │
│         │  - Дедупликация        │                                   │
│         │  - Классификация       │                                   │
│         │  - Sentiment анализ    │                                   │
│         └───────────┬────────────┘                                   │
│                     ▼                                                │
│         ┌────────────────────────┐                                   │
│         │     News Module        │                                   │
│         │  - Фильтрация по coin  │                                   │
│         │  - Расчёт score        │                                   │
│         │  - Определение сигнала │                                   │
│         └───────────┬────────────┘                                   │
│                     ▼                                                │
│         ┌────────────────────────┐                                   │
│         │    Decision Brain      │                                   │
│         │                        │                                   │
│         │  News влияет на:       │                                   │
│         │  • Sentiment score     │                                   │
│         │  • Risk warnings       │                                   │
│         │  • Final confidence    │                                   │
│         └───────────┬────────────┘                                   │
│                     ▼                                                │
│         ┌────────────────────────┐                                   │
│         │   Trading Signal       │                                   │
│         │  LONG / SHORT / SKIP   │                                   │
│         └────────────────────────┘                                   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘

КАК НОВОСТИ ВЛИЯЮТ НА РЕШЕНИЯ:

1️⃣ BULLISH новости (ETF approved, adoption, partnership):
   → Увеличивает score для LONG
   → Повышает confidence
   → Может добавить предупреждение "Strong bullish news"

2️⃣ BEARISH новости (hack, ban, crash, SEC):
   → Увеличивает score для SHORT
   → Может заблокировать LONG сигнал
   → Добавляет risk warning

3️⃣ CRITICAL новости:
   → Немедленный alert в Telegram
   → Может отменить текущий сигнал
   → Добавляет urgent warning

4️⃣ ВЕС НОВОСТЕЙ в общем анализе:
   → Technical: 30%
   → Market Data: 25%
   → Whale: 20%
   → NEWS: 15%  ← 
   → Sentiment: 10%
"""
    print(flow)
    return True

async def main():
    print("="*70)
    print("🧪 ТЕСТИРОВАНИЕ СИСТЕМЫ НОВОСТЕЙ")
    print("="*70)
    print(f"⏰ Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 1. Показываем поток данных
    await show_news_flow()
    
    # 2. Тестируем модуль новостей
    await test_news_module()
    
    # 3. Тестируем Brain
    await test_news_in_brain()
    
    # 4. Тестируем агрегатор (если доступен)
    await test_news_aggregator()
    
    print("\n" + "="*70)
    print("✅ ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
    print("="*70)

if __name__ == "__main__":
    asyncio.run(main())
