# test_technical_data.py
import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

async def test():
    from app.modules.technical import TechnicalModule
    
    tech = TechnicalModule()
    result = await tech.deep_analyze("BTC", "SWING")
    
    data = result.get("data", {})
    
    # Проверяем новые поля
    required_fields = [
        "price_trend_short",
        "rsi_14", "rsi_14_prev", "rsi_7",
        "macd_histogram", "macd_histogram_prev",
        "obv_trend",
        "vwap",
        "swing_high", "swing_low",
        "ema_9", "ema_21", "ema_50",
        "trend_1h", "trend_4h"
    ]
    
    print("Проверка новых полей:")
    missing = 0
    for field in required_fields:
        value = data.get(field, "MISSING")
        if value == "MISSING":
            status = "❌"
            missing += 1
        else:
            status = "✅"
        print(f"  {status} {field}: {value}")
    
    # Проверяем obv_trend - должен быть string
    obv = data.get("obv_trend")
    if isinstance(obv, str):
        print(f"\n✅ obv_trend is string: {obv}")
    else:
        print(f"\n❌ obv_trend is NOT string: {type(obv)}")
    
    print(f"\n{'='*50}")
    if missing == 0:
        print("✅ ВСЕ ПОЛЯ ПРИСУТСТВУЮТ!")
    else:
        print(f"❌ MISSING FIELDS: {missing}")

if __name__ == "__main__":
    asyncio.run(test())
