#!/usr/bin/env python3
"""Test script to check database and Redis connections."""

import asyncio
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from app.database import db
from app.redis_client import redis_client
from app.config import settings


async def test_postgresql():
    """Test PostgreSQL connection."""
    print("\n🔍 Проверка подключения к PostgreSQL...")
    print(f"   Host: {settings.db_host}:{settings.db_port}")
    print(f"   Database: {settings.db_name}")
    print(f"   User: {settings.db_user}")
    
    try:
        await db.connect()
        version = await db.fetchval("SELECT version()")
        print(f"   ✅ Успешно подключено!")
        print(f"   Версия: {version.split(',')[0]}")
        
        # Test table creation
        await db.init_tables()
        print(f"   ✅ Таблицы инициализированы")
        
        await db.disconnect()
        return True
    except Exception as e:
        print(f"   ❌ Ошибка: {e}")
        return False


async def test_redis():
    """Test Redis connection."""
    print("\n🔍 Проверка подключения к Redis...")
    print(f"   Host: {settings.redis_host}:{settings.redis_port}")
    
    try:
        await redis_client.connect()
        
        # Test write
        test_key = "test:connection"
        test_value = "Hello from crypto bot!"
        await redis_client.set(test_key, test_value, expire=60)
        
        # Test read
        result = await redis_client.get(test_key)
        
        if result == test_value:
            print(f"   ✅ Успешно подключено!")
            print(f"   ✅ Запись/чтение работает")
        else:
            print(f"   ⚠️  Подключено, но есть проблемы с записью/чтением")
            return False
        
        # Cleanup
        await redis_client.delete(test_key)
        await redis_client.disconnect()
        return True
    except Exception as e:
        print(f"   ❌ Ошибка: {e}")
        return False


async def test_config():
    """Test configuration loading."""
    print("\n🔍 Проверка конфигурации...")
    
    errors = []
    
    if not settings.bot_token or settings.bot_token == "your_telegram_bot_token":
        errors.append("BOT_TOKEN не настроен")
    
    if not settings.db_password or settings.db_password == "your_password":
        errors.append("DB_PASSWORD не настроен")
    
    if not settings.anthropic_api_key or settings.anthropic_api_key == "your_anthropic_key":
        errors.append("ANTHROPIC_API_KEY не настроен")
    
    if errors:
        print("   ⚠️  Найдены проблемы с конфигурацией:")
        for error in errors:
            print(f"      - {error}")
        return False
    else:
        print("   ✅ Конфигурация загружена корректно")
        return True


async def main():
    """Run all tests."""
    print("=" * 60)
    print("🤖 ТЕСТ ПОДКЛЮЧЕНИЙ К БАЗАМ ДАННЫХ")
    print("=" * 60)
    
    results = {
        "config": False,
        "postgresql": False,
        "redis": False
    }
    
    # Test configuration
    results["config"] = await test_config()
    
    # Test PostgreSQL
    results["postgresql"] = await test_postgresql()
    
    # Test Redis
    results["redis"] = await test_redis()
    
    # Print summary
    print("\n" + "=" * 60)
    print("📊 РЕЗУЛЬТАТЫ:")
    print("=" * 60)
    print(f"Конфигурация: {'✅ OK' if results['config'] else '⚠️  ПРОБЛЕМЫ'}")
    print(f"PostgreSQL:   {'✅ OK' if results['postgresql'] else '❌ ОШИБКА'}")
    print(f"Redis:        {'✅ OK' if results['redis'] else '❌ ОШИБКА'}")
    print("=" * 60)
    
    # Check if all tests passed
    all_passed = all(results.values())
    
    if all_passed:
        print("\n✅ Все проверки пройдены успешно!")
        print("🚀 Бот готов к запуску!")
        return 0
    else:
        print("\n❌ Некоторые проверки не пройдены.")
        print("📝 Проверьте настройки в файле .env")
        return 1


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n⚠️  Тест прерван пользователем")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        sys.exit(1)
