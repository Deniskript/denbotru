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


def alerts_keyboard(alerts: List = None) -> InlineKeyboardMarkup:
    """Create alerts management keyboard.
    
    Args:
        alerts: List of user alerts
        
    Returns:
        InlineKeyboardMarkup with alert buttons
    """
    buttons = [
        [InlineKeyboardButton(text="➕ Добавить алерт", callback_data="alerts:add")],
    ]
    
    if alerts:
        for alert in alerts:
            # alert can be a dict or an object depending on how it's fetched
            symbol = alert['symbol'] if isinstance(alert, dict) else alert.symbol
            a_type = alert['alert_type'] if isinstance(alert, dict) else alert.alert_type
            target = alert['target_value'] if isinstance(alert, dict) else alert.target_value
            id = alert['id'] if isinstance(alert, dict) else alert.id
            
            type_str = "↑" if a_type == "price_above" else "↓"
            btn_text = f"🔔 {symbol} {type_str} {float(target):.2f}"
            buttons.append([InlineKeyboardButton(text=btn_text, callback_data=f"alerts:view:{id}")])
    
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def alert_type_keyboard(symbol: str) -> InlineKeyboardMarkup:
    """Create keyboard to select alert type.
    
    Args:
        symbol: Symbol for the alert
        
    Returns:
        InlineKeyboardMarkup with alert type buttons
    """
    buttons = [
        [
            InlineKeyboardButton(text="📈 Цена выше", callback_data=f"alerts:type:{symbol}:price_above"),
            InlineKeyboardButton(text="📉 Цена ниже", callback_data=f"alerts:type:{symbol}:price_below")
        ],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="menu:alerts")]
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
