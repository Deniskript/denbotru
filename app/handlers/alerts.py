"""Alert handlers."""

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import logging
from decimal import Decimal

from app.core.database import db
from app.core.constants import get_all_symbols
from app.utils.keyboards import alerts_keyboard, alert_type_keyboard, back_to_menu_keyboard, coins_keyboard
from app.services.data_providers.bybit import bybit_provider

logger = logging.getLogger(__name__)
router = Router()


class AlertStates(StatesGroup):
    """States for alert creation."""
    waiting_for_symbol = State()
    waiting_for_type = State()
    waiting_for_target = State()


@router.message(Command("alerts"))
async def cmd_alerts(message: Message):
    """Handle /alerts command."""
    user_id = message.from_user.id
    
    alerts = await db.fetch(
        "SELECT * FROM alerts WHERE user_id = $1 AND is_active = True ORDER BY created_at DESC",
        user_id
    )
    
    text = "🔔 ВАШИ АЛЕРТЫ\n\n"
    if not alerts:
        text += "У вас пока нет активных алертов."
    else:
        text += f"Всего активных алертов: {len(alerts)}\n"
    
    await message.answer(text, reply_markup=alerts_keyboard(alerts))


@router.callback_query(F.data == "menu:alerts")
async def callback_alerts_menu(callback: CallbackQuery):
    """Handle alerts menu callback."""
    user_id = callback.from_user.id
    
    alerts = await db.fetch(
        "SELECT * FROM alerts WHERE user_id = $1 AND is_active = True ORDER BY created_at DESC",
        user_id
    )
    
    text = "🔔 ВАШИ АЛЕРТЫ\n\n"
    if not alerts:
        text += "У вас пока нет активных алертов."
    else:
        text += f"Всего активных алертов: {len(alerts)}\n"
    
    await callback.message.edit_text(text, reply_markup=alerts_keyboard(alerts))
    await callback.answer()


@router.callback_query(F.data == "alerts:add")
async def callback_alerts_add(callback: CallbackQuery, state: FSMContext):
    """Start alert creation process."""
    await state.set_state(AlertStates.waiting_for_symbol)
    
    user_id = callback.from_user.id
    user = await db.fetchrow("SELECT is_premium, premium_until FROM users WHERE telegram_id = $1", user_id)
    is_premium = user and user['is_premium']
    
    await callback.message.edit_text(
        "Выберите или введите символ криптовалюты для алерта (например, BTC):",
        reply_markup=coins_keyboard(show_all=is_premium)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("analyze:"))
@router.message(AlertStates.waiting_for_symbol)
async def process_alert_symbol(event, state: FSMContext):
    """Process symbol for alert."""
    if isinstance(event, CallbackQuery):
        symbol = event.data.split(":")[1]
        message = event.message
        await event.answer()
    else:
        symbol = event.text.upper()
        message = event
    
    if symbol not in get_all_symbols():
        await message.answer(f"❌ Неизвестная монета {symbol}. Попробуйте еще раз.")
        return
    
    await state.update_data(symbol=symbol)
    await state.set_state(AlertStates.waiting_for_type)
    
    await message.answer(
        f"Вы выбрали {symbol}. Какой тип алерта установить?",
        reply_markup=alert_type_keyboard(symbol)
    )


@router.callback_query(F.data.startswith("alerts:type:"))
async def process_alert_type(callback: CallbackQuery, state: FSMContext):
    """Process alert type selection."""
    parts = callback.data.split(":")
    symbol = parts[2]
    alert_type = parts[3]
    
    await state.update_data(alert_type=alert_type)
    await state.set_state(AlertStates.waiting_for_target)
    
    # Try to get current price for reference
    price_data = await bybit_provider.get_price(symbol)
    price_info = ""
    if price_data:
        price_info = f"\nТекущая цена {symbol}: ${price_data['usd']:.2f}"
    
    type_str = "выше" if alert_type == "price_above" else "ниже"
    await callback.message.edit_text(
        f"Укажите целевую цену для {symbol}, {type_str} которой сработает алерт:{price_info}\n\n"
        "Просто отправьте число в чат."
    )
    await callback.answer()


@router.message(AlertStates.waiting_for_target)
async def process_alert_target(message: Message, state: FSMContext):
    """Process target price and create alert."""
    try:
        target_value = Decimal(message.text.replace(",", "."))
    except Exception:
        await message.answer("❌ Пожалуйста, введите корректное число (например, 50000.50).")
        return
    
    data = await state.get_data()
    symbol = data['symbol']
    alert_type = data['alert_type']
    user_id = message.from_user.id
    
    # Save alert to database
    await db.execute(
        """
        INSERT INTO alerts (user_id, symbol, alert_type, target_value, is_active)
        VALUES ($1, $2, $3, $4, True)
        """,
        user_id, symbol, alert_type, target_value
    )
    
    await state.clear()
    
    type_str = "выше" if alert_type == "price_above" else "ниже"
    await message.answer(
        f"✅ Алерт успешно создан!\n\n"
        f"Монета: {symbol}\n"
        f"Условие: Цена {type_str} ${float(target_value):.2f}\n"
        f"Я сообщу вам, как только цена достигнет этого уровня.",
        reply_markup=back_to_menu_keyboard()
    )


@router.callback_query(F.data.startswith("alerts:view:"))
async def callback_view_alert(callback: CallbackQuery):
    """View and manage specific alert."""
    alert_id = int(callback.data.split(":")[2])
    
    alert = await db.fetchrow("SELECT * FROM alerts WHERE id = $1", alert_id)
    if not alert:
        await callback.answer("❌ Алерт не найден.")
        return
    
    type_str = "Выше" if alert['alert_type'] == "price_above" else "Ниже"
    text = f"""
🔔 ИНФОРМАЦИЯ ОБ АЛЕРТЕ

📍 Монета: {alert['symbol']}
🎯 Условие: {type_str} ${float(alert['target_value']):.2f}
📅 Создан: {alert['created_at'].strftime('%d.%m.%Y %H:%M')}
✅ Статус: {'Активен' if alert['is_active'] else 'Неактивен'}
"""
    
    buttons = [
        [InlineKeyboardButton(text="🗑 Удалить", callback_data=f"alerts:delete:{alert_id}")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="menu:alerts")]
    ]
    
    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@router.callback_query(F.data.startswith("alerts:delete:"))
async def callback_delete_alert(callback: CallbackQuery):
    """Delete alert."""
    alert_id = int(callback.data.split(":")[2])
    
    await db.execute("UPDATE alerts SET is_active = False WHERE id = $1", alert_id)
    await callback.answer("✅ Алерт удален.")
    await callback_alerts_menu(callback)


from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
