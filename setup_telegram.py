#!/usr/bin/env python3
"""
Скрипт авторизации Telegram для мониторинга новостей
Запустите: python setup_telegram.py
"""

import asyncio
import os
import sys

# Создаём директорию для сессий
sessions_dir = os.path.join(os.path.dirname(__file__), 'sessions')
os.makedirs(sessions_dir, exist_ok=True)

# API credentials (уже настроены в проекте)
API_ID = 38720193
API_HASH = "7188ac99e92f4b6e190cd9a3c3bfd603"
SESSION_NAME = os.path.join(sessions_dir, "crypto_news_bot")

print("=" * 60)
print("🔐 НАСТРОЙКА TELEGRAM МОНИТОРИНГА")
print("=" * 60)
print()
print("Этот скрипт авторизует бота для чтения крипто-каналов.")
print("Вам понадобится:")
print("  1. Номер телефона (привязанный к Telegram)")
print("  2. Код подтверждения (придёт в Telegram)")
print()
print("Каналы для мониторинга:")
print("  🔥 @tier10k, @WuBlockchain - срочные новости")
print("  🐋 @whale_alert_io - алерты китов")
print("  📊 @CoinGlass_org, @cryptoquant_official - аналитика")
print("  📰 @coinaborat, @bits_media - русские новости")
print("  🏛️ @WatcherGuru - макро")
print()

async def main():
    try:
        from telethon import TelegramClient
        from telethon.errors import SessionPasswordNeededError
    except ImportError:
        print("❌ Telethon не установлен!")
        print("Установите: pip install telethon")
        sys.exit(1)
    
    print("Создание клиента Telegram...")
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    
    await client.start()
    
    # Проверяем авторизацию
    if await client.is_user_authorized():
        me = await client.get_me()
        print()
        print("=" * 60)
        print(f"✅ УСПЕШНО АВТОРИЗОВАНО!")
        print(f"   Пользователь: {me.first_name} {me.last_name or ''}")
        print(f"   Username: @{me.username}")
        print(f"   ID: {me.id}")
        print("=" * 60)
        print()
        print(f"📁 Сессия сохранена в: {SESSION_NAME}.session")
        print()
        
        # Проверяем доступ к каналам
        print("🔍 Проверяем доступ к каналам...")
        print()
        
        channels_to_check = [
            "tier10k",
            "WuBlockchain", 
            "CryptoNewsAlerts",
            "whale_alert_io",
            "CoinGlass_org",
            "cryptoquant_official",
            "coinaborat",
            "bits_media",
            "WatcherGuru"
        ]
        
        accessible = 0
        for username in channels_to_check:
            try:
                entity = await client.get_entity(username)
                print(f"  ✅ @{username} - {entity.title}")
                accessible += 1
            except Exception as e:
                print(f"  ❌ @{username} - недоступен ({str(e)[:30]})")
            await asyncio.sleep(1)  # Rate limiting
        
        print()
        print(f"📊 Доступно каналов: {accessible}/{len(channels_to_check)}")
        print()
        print("🚀 Telegram мониторинг готов к работе!")
        print("   Перезапустите бота для активации.")
        
    else:
        print("❌ Авторизация не удалась")
    
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
