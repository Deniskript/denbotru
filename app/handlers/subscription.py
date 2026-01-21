"""Subscription handlers."""

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
import logging
from datetime import datetime, timedelta

from app.core.database import db
from app.core.constants import SUBSCRIPTION_PRICE_USD, SUBSCRIPTION_DURATION_DAYS
from app.utils.keyboards import subscribe_keyboard, back_to_menu_keyboard

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("subscribe"))
async def cmd_subscribe(message: Message):
    """Handle /subscribe command."""
    text = """
💎 PREMIUM ПОДПИСКА

🎯 Что входит:
├ ✅ Безлимитные анализы
├ ✅ Все 10 монет
├ ✅ Продвинутые метрики
├ ✅ AI прогнозы от Claude
├ ✅ Алерты на важные события
├ ✅ Данные в реальном времени
└ ✅ Приоритетная поддержка

💰 Цена: $9.99/месяц

🔒 Безопасная оплата через:
• Криптовалюта
• Банковская карта
• ЮKassa
"""
    await message.answer(text, reply_markup=subscribe_keyboard())


@router.message(Command("status"))
async def cmd_status(message: Message):
    """Handle /status command."""
    user_id = message.from_user.id
    
    user = await db.fetchrow(
        "SELECT * FROM users WHERE telegram_id = $1",
        user_id
    )
    
    if not user:
        await message.answer("❌ Пользователь не найден. Используйте /start")
        return
    
    is_premium = user['is_premium'] and user['premium_until'] and user['premium_until'] > datetime.now()
    
    if is_premium:
        days_left = (user['premium_until'] - datetime.now()).days
        text = f"""
💎 СТАТУС ПОДПИСКИ

✅ Premium активна
📅 Осталось дней: {days_left}
📆 Действует до: {user['premium_until'].strftime('%d.%m.%Y')}

Спасибо за поддержку! 🙏
"""
    else:
        analyses_left = max(0, 3 - user['analyses_today'])
        text = f"""
📊 СТАТУС ПОДПИСКИ

🆓 Бесплатный доступ
📊 Анализов сегодня: {analyses_left}/3

💎 Хотите больше?
Оформите Premium подписку: /subscribe
"""
    
    await message.answer(text, reply_markup=back_to_menu_keyboard())


@router.callback_query(F.data == "menu:subscribe")
async def callback_subscribe_menu(callback: CallbackQuery):
    """Handle subscribe menu callback."""
    message = callback.message
    message.from_user = callback.from_user
    await cmd_subscribe(message)
    await callback.answer()


@router.callback_query(F.data == "subscribe:features")
async def callback_subscribe_features(callback: CallbackQuery):
    """Show subscription features."""
    text = """
💎 PREMIUM ВОЗМОЖНОСТИ

🆓 БЕСПЛАТНО vs 💎 PREMIUM

Анализы в день:
🆓 3 анализа → 💎 Безлимит

Доступные монеты:
🆓 BTC, ETH, BNB → 💎 Все 10 монет

Метрики:
🆓 Базовые → 💎 Продвинутые
(Funding Rate, Open Interest, Long/Short Ratio)

AI Прогнозы:
🆓 Нет → 💎 Да (Claude 3.5 Sonnet)

Задержка данных:
🆓 15 минут → 💎 Реальное время

Алерты:
🆓 Нет → 💎 Да

Поддержка:
🆓 Стандартная → 💎 Приоритетная

💰 Всего $9.99/месяц
"""
    await callback.message.edit_text(text, reply_markup=subscribe_keyboard())
    await callback.answer()


@router.callback_query(F.data == "subscribe:monthly")
async def callback_subscribe_monthly(callback: CallbackQuery):
    """Handle monthly subscription purchase."""
    # TODO: Implement payment integration
    text = """
💳 ОПЛАТА ПОДПИСКИ

⚠️ Функция оплаты в разработке.

Скоро будут доступны:
• Криптовалюта (BTC, ETH, USDT)
• Банковские карты
• ЮKassa

📧 Для ранней активации напишите: @support
"""
    await callback.message.edit_text(text, reply_markup=back_to_menu_keyboard())
    await callback.answer("Функция в разработке", show_alert=True)
