"""Inline keyboard utilities."""

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from typing import List
from app.core.constants import SUPPORTED_COINS


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Create main menu keyboard.
    
    Returns:
        InlineKeyboardMarkup with main menu buttons
    """
    buttons = [
        [InlineKeyboardButton(text="📊 Анализ монеты", callback_data="menu:analyze")],
        [InlineKeyboardButton(text="🔝 ТОП-10", callback_data="menu:top")],
        [InlineKeyboardButton(text="💼 Портфель", callback_data="menu:portfolio")],
        [InlineKeyboardButton(text="⚡️ Алерты", callback_data="menu:alerts")],
        [InlineKeyboardButton(text="💎 Подписка", callback_data="menu:subscribe")],
        [InlineKeyboardButton(text="❓ Помощь", callback_data="menu:help")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def coins_keyboard(show_all: bool = False) -> InlineKeyboardMarkup:
    """Create keyboard with cryptocurrency buttons.
    
    Args:
        show_all: Show all coins or only free tier
        
    Returns:
        InlineKeyboardMarkup with coin buttons
    """
    buttons = []
    coins = SUPPORTED_COINS if show_all else SUPPORTED_COINS[:3]
    
    # Create rows of 3 buttons
    row = []
    for coin in coins:
        symbol = coin['symbol']
        row.append(InlineKeyboardButton(text=symbol, callback_data=f"analyze:{symbol}"))
        
        if len(row) == 3:
            buttons.append(row)
            row = []
    
    if row:
        buttons.append(row)
    
    # Add back button
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="menu:main")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def subscribe_keyboard() -> InlineKeyboardMarkup:
    """Create subscription keyboard.
    
    Returns:
        InlineKeyboardMarkup with subscription buttons
    """
    buttons = [
        [InlineKeyboardButton(text="💎 Оформить подписку ($9.99/мес)", callback_data="subscribe:monthly")],
        [InlineKeyboardButton(text="📊 Что входит в подписку?", callback_data="subscribe:features")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="menu:main")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    """Create simple back to menu keyboard.
    
    Returns:
        InlineKeyboardMarkup with back button
    """
    buttons = [
        [InlineKeyboardButton(text="◀️ В главное меню", callback_data="menu:main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_keyboard(action: str) -> InlineKeyboardMarkup:
    """Create confirmation keyboard.
    
    Args:
        action: Action to confirm
        
    Returns:
        InlineKeyboardMarkup with confirm/cancel buttons
    """
    buttons = [
        [
            InlineKeyboardButton(text="✅ Да", callback_data=f"confirm:{action}"),
            InlineKeyboardButton(text="❌ Нет", callback_data="cancel")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)
