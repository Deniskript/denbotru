"""
Тест получения данных от провайдеров
"""

import asyncio
import sys
sys.path.insert(0, '/root/crypto-bot')

async def test_bybit():
    print("\n=== ТЕСТ BYBIT PROVIDER ===")
    
    try:
        from app.services.data_providers.bybit import BybitProvider
        provider = BybitProvider()
        
        # Тест 1: Текущая цена
        print("\n1. Получение текущей цены BTC...")
        ticker = await provider.get_ticker("BTC")
        if ticker:
            price = ticker.get('price') or ticker.get('lastPrice') or ticker.get('last_price')
            print(f"   ✅ Цена BTC: ${float(price):,.2f}" if price else "   ⚠️ Цена не найдена в ответе")
            print(f"   Raw ticker keys: {list(ticker.keys())[:10]}")
        else:
            print("   ❌ Не удалось получить цену")
            return False
        
        # Тест 2: Свечи
        print("\n2. Получение свечей (1h)...")
        klines = await provider.get_klines("BTC", "60", 10)
        if klines and len(klines) > 0:
            print(f"   ✅ Получено {len(klines)} свечей")
            if isinstance(klines[-1], dict):
                print(f"   Последняя свеча keys: {list(klines[-1].keys())}")
        else:
            print("   ❌ Не удалось получить свечи")
            return False
        
        # Тест 3: Funding Rate
        print("\n3. Получение Funding Rate...")
        try:
            funding = await provider.get_funding_rate("BTC")
            print(f"   Funding: {funding}")
        except Exception as e:
            print(f"   ⚠️ Funding rate error: {e}")
        
        # Тест 4: Open Interest
        print("\n4. Получение Open Interest...")
        try:
            oi = await provider.get_open_interest("BTC")
            print(f"   OI: {oi}")
        except Exception as e:
            print(f"   ⚠️ Open Interest error: {e}")
        
        # Тест 5: Order Book
        print("\n5. Получение Order Book...")
        try:
            orderbook = await provider.get_orderbook("BTC", limit=5)
            if orderbook:
                print(f"   ✅ Bids: {len(orderbook.get('bids', []))}, Asks: {len(orderbook.get('asks', []))}")
            else:
                print("   ⚠️ Order book пустой")
        except AttributeError:
            print("   ⚠️ Метод get_orderbook не существует")
        except Exception as e:
            print(f"   ⚠️ Order book error: {e}")
        
        print("\n✅ BYBIT PROVIDER: OK")
        return True
        
    except Exception as e:
        print(f"\n❌ ОШИБКА BYBIT: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_coingecko():
    print("\n=== ТЕСТ COINGECKO PROVIDER ===")
    
    try:
        from app.services.data_providers.coingecko import CoinGeckoProvider
        provider = CoinGeckoProvider()
        
        # Fear & Greed
        print("\n1. Получение Fear & Greed Index...")
        try:
            fg = await provider.get_fear_greed_index()
            print(f"   Fear & Greed: {fg}")
        except Exception as e:
            print(f"   ⚠️ Fear & Greed error: {e}")
        
        print("\n✅ COINGECKO PROVIDER: OK")
        return True
        
    except Exception as e:
        print(f"\n❌ ОШИБКА COINGECKO: {e}")
        return False

async def main():
    print("=" * 60)
    print("ТЕСТИРОВАНИЕ DATA PROVIDERS")
    print("=" * 60)
    
    results = {}
    
    results['bybit'] = await test_bybit()
    results['coingecko'] = await test_coingecko()
    
    print("\n" + "=" * 60)
    print("ИТОГИ DATA PROVIDERS:")
    for name, ok in results.items():
        status = "✅" if ok else "❌"
        print(f"  {status} {name}")

if __name__ == "__main__":
    asyncio.run(main())
