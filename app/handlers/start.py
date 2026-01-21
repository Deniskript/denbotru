"""
Start handler с WebApp кнопкой
"""
import logging
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start"""
    logger.info(f"Received /start from user {message.from_user.id}")
    
    user_name = message.from_user.first_name or "Пользователь"
    
    # Кнопка WebApp
    webapp_btn = InlineKeyboardButton(
        text="🚀 Открыть приложение",
        web_app=WebAppInfo(url="https://app.cryptoden.ru")
    )
    
    # Другие кнопки
    analyze_btn = InlineKeyboardButton(
        text="📊 Быстрый анализ",
        callback_data="quick_analyze"
    )
    
    help_btn = InlineKeyboardButton(
        text="❓ Помощь",
        callback_data="help"
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [webapp_btn],
        [analyze_btn, help_btn]
    ])
    
    welcome_text = f"""
👋 Привет, {user_name}!

🤖 Я **Crypto AI Trader** — твой умный помощник для торговли криптовалютой.

📊 Что я умею:
• AI-анализ рынка в реальном времени
• Точные торговые сигналы
• Отслеживание позиций
• Подробная статистика

🚀 Нажми кнопку ниже, чтобы открыть приложение:
"""
    
    try:
        await message.answer(
            welcome_text,
            reply_markup=keyboard,
            parse_mode="Markdown"
        )
        logger.info(f"Sent welcome message to user {message.from_user.id}")
    except Exception as e:
        logger.error(f"Error sending start message: {e}")


@router.message(Command("app"))
async def cmd_app(message: Message):
    """Быстрая команда для открытия WebApp"""
    
    webapp_btn = InlineKeyboardButton(
        text="🚀 Открыть приложение",
        web_app=WebAppInfo(url="https://app.cryptoden.ru")
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[webapp_btn]])
    
    await message.answer(
        "📱 Нажмите кнопку, чтобы открыть приложение:",
        reply_markup=keyboard
    )
