"""
Trading Mode Handlers - ОБНОВЛЁННЫЙ
Обработчики для запуска режимов торговли
"""

import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from app.trading.notifier import get_notifier, NotifierConfig

logger = logging.getLogger(__name__)

router = Router()


async def get_user_settings_safe(user_id: int) -> dict:
    """Безопасное получение настроек пользователя"""
    try:
        from app.core.database import get_user_settings
        return await get_user_settings(user_id)
    except Exception as e:
        logger.warning(f"Could not get user settings: {e}")
        return {
            "notification_min_confidence": 0.6,
            "notification_min_score": 50,
            "symbols": ["BTC", "ETH", "SOL"],
            "short_messages": False,
            "ai_reasoning": True
        }


# ==================== КОМАНДЫ ====================

@router.message(Command("start_signals"))
async def cmd_start_signals(message: Message):
    """Запустить режим сигналов"""
    user_id = message.from_user.id
    
    notifier = get_notifier()
    if not notifier:
        await message.answer("❌ Сервис уведомлений не инициализирован. Попробуйте позже.")
        return
    
    # Получаем настройки пользователя
    settings = await get_user_settings_safe(user_id)
    
    config = NotifierConfig(
        signals_enabled=True,
        min_confidence=settings.get("notification_min_confidence", 0.6),
        min_score=settings.get("notification_min_score", 50),
        symbols=settings.get("symbols", ["BTC", "ETH", "SOL"]),
        short_messages=settings.get("short_messages", False),
        ai_reasoning=settings.get("ai_reasoning", True),
        show_intermediate_status=True  # Включаем промежуточные статусы
    )
    
    # Запускаем (это отправит стартовое сообщение через StatusTracker)
    await notifier.start_signals_mode(user_id, config)


@router.message(Command("stop_signals"))
async def cmd_stop_signals(message: Message):
    """Остановить режим сигналов"""
    user_id = message.from_user.id
    
    notifier = get_notifier()
    if notifier:
        await notifier.stop_all_modes(user_id)


@router.message(Command("start_auto"))
async def cmd_start_auto(message: Message):
    """Запустить авто-режим"""
    user_id = message.from_user.id
    
    notifier = get_notifier()
    if not notifier:
        await message.answer("❌ Сервис уведомлений не инициализирован. Попробуйте позже.")
        return
    
    settings = await get_user_settings_safe(user_id)
    
    config = NotifierConfig(
        auto_trading_enabled=True,
        min_confidence=settings.get("notification_min_confidence", 0.6),
        min_score=settings.get("notification_min_score", 50),
        symbols=settings.get("symbols", ["BTC", "ETH", "SOL"]),
        ai_reasoning=True,
        show_intermediate_status=True
    )
    
    await notifier.start_auto_mode(user_id, config)


@router.message(Command("stop_auto"))
async def cmd_stop_auto(message: Message):
    """Остановить авто-режим"""
    user_id = message.from_user.id
    
    notifier = get_notifier()
    if notifier:
        await notifier.stop_all_modes(user_id)


@router.message(Command("trading_status"))
async def cmd_trading_status(message: Message):
    """Статус торговых режимов"""
    user_id = message.from_user.id
    
    notifier = get_notifier()
    if not notifier:
        await message.answer("❌ Notifier не инициализирован")
        return
    
    config = notifier.get_user_config(user_id)
    
    signals_status = "✅ Активен" if config.signals_enabled else "❌ Выключен"
    auto_status = "✅ Активен" if config.auto_trading_enabled else "❌ Выключен"
    
    # Общая статистика
    active_counts = notifier.get_active_users_count()
    
    await message.answer(
        f"📊 <b>Статус торговых режимов</b>\n\n"
        f"🔔 <b>Сигналы:</b> {signals_status}\n"
        f"🤖 <b>Авто-торговля:</b> {auto_status}\n\n"
        f"<b>Ваши настройки:</b>\n"
        f"• Монеты: {', '.join(config.symbols)}\n"
        f"• Мин. уверенность: {config.min_confidence:.0%}\n"
        f"• AI reasoning: {'Да' if config.ai_reasoning else 'Нет'}\n\n"
        f"📈 <b>Всего пользователей:</b>\n"
        f"• Сигналы: {active_counts['signals']}\n"
        f"• Авто: {active_counts['auto']}",
        parse_mode="HTML"
    )


@router.message(Command("status"))
async def cmd_status(message: Message):
    """Получить текущий статус анализа"""
    user_id = message.from_user.id
    
    notifier = get_notifier()
    if not notifier:
        await message.answer("❌ Сервис не инициализирован")
        return
    
    from app.trading.status_tracker import get_status_tracker
    
    config = notifier.get_user_config(user_id)
    
    # Статус режимов
    if config.signals_enabled:
        mode = "🔔 Сигналы (активно)"
    elif config.auto_trading_enabled:
        mode = "🤖 Авто-торговля (активно)"
    else:
        mode = "⏹️ Остановлен"
    
    # Статус по символам
    symbols_status = []
    tracker = get_status_tracker()
    if tracker and tracker.is_tracking(user_id):
        for symbol in config.symbols:
            state = tracker.get_current_state(user_id, symbol)
            if state:
                active_votes = state.get_active_votes()
                if active_votes:
                    votes_str = ", ".join([
                        f"{v.strategy_name.replace('Strategy', '')}: {v.direction.value}"
                        for v in active_votes
                    ])
                    symbols_status.append(f"  • {symbol}: {votes_str}")
                else:
                    symbols_status.append(f"  • {symbol}: нет активных сигналов")
            else:
                symbols_status.append(f"  • {symbol}: ожидание")
    
    symbols_text = "\n".join(symbols_status) if symbols_status else "  Нет данных"
    
    await message.answer(
        f"📊 <b>Статус мониторинга</b>\n\n"
        f"<b>Режим:</b> {mode}\n"
        f"<b>Монеты:</b> {', '.join(config.symbols)}\n\n"
        f"<b>Текущие голоса:</b>\n{symbols_text}\n\n"
        f"<i>Используйте /stop_signals или /stop_auto для остановки</i>",
        parse_mode="HTML"
    )


@router.message(Command("daily_summary"))
async def cmd_daily_summary(message: Message):
    """Получить дневную сводку"""
    user_id = message.from_user.id
    
    notifier = get_notifier()
    if not notifier:
        await message.answer("❌ Notifier не инициализирован")
        return
    
    await notifier.send_daily_summary(user_id)


# ==================== CALLBACK HANDLERS ====================

@router.callback_query(F.data == "start_signals")
async def cb_start_signals(callback: CallbackQuery):
    """Callback для запуска сигналов"""
    await callback.answer("Запускаю режим сигналов...")
    callback.message.from_user = callback.from_user
    await cmd_start_signals(callback.message)


@router.callback_query(F.data == "stop_signals")
async def cb_stop_signals(callback: CallbackQuery):
    """Callback для остановки сигналов"""
    await callback.answer("Останавливаю...")
    callback.message.from_user = callback.from_user
    await cmd_stop_signals(callback.message)


@router.callback_query(F.data == "start_auto")
async def cb_start_auto(callback: CallbackQuery):
    """Callback для запуска авто"""
    await callback.answer("Запускаю авто-режим...")
    callback.message.from_user = callback.from_user
    await cmd_start_auto(callback.message)


@router.callback_query(F.data == "stop_auto")
async def cb_stop_auto(callback: CallbackQuery):
    """Callback для остановки авто"""
    await callback.answer("Останавливаю...")
    callback.message.from_user = callback.from_user
    await cmd_stop_auto(callback.message)
