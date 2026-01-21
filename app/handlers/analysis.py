"""Analysis command handlers with modular architecture."""

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
import logging
from datetime import date

from app.core.database import db
from app.core.constants import SUPPORTED_COINS, get_all_symbols
from app.core.config import settings
from app.services.data_providers.bybit import bybit_provider
from app.services.ai.openrouter import openrouter_analyzer
from app.modules import (
    TechnicalModule,
    NewsModule,
    MarketDataModule,
    SentimentModule,
    WhaleModule,
    Aggregator
)
from app.utils.formatters import format_aggregated_analysis, format_top_coins_message
from app.utils.keyboards import coins_keyboard, back_to_menu_keyboard

logger = logging.getLogger(__name__)
router = Router()


def get_modules():
    """Получить все модули анализа"""
    return {
        "technical": TechnicalModule(bybit_provider),
        "market_data": MarketDataModule(bybit_provider),
        "news": NewsModule(settings.cryptocompare_api_key or ""),
        "sentiment": SentimentModule(),
        "whale": WhaleModule(getattr(settings, "whale_alert_api_key", "")),
    }


@router.message(Command("analyze"))
async def cmd_analyze(message: Message):
    """Handle /analyze command."""
    user_id = message.from_user.id
    
    # Extract symbol from command
    parts = message.text.split()
    if len(parts) < 2:
        await message.answer(
            "❌ Укажите символ криптовалюты.\n"
            f"Пример: /analyze BTC\n\n"
            f"Доступные: {', '.join(get_all_symbols()[:5])}...",
            reply_markup=coins_keyboard()
        )
        return
    
    symbol = parts[1].upper()
    
    if symbol not in get_all_symbols():
        await message.answer(
            f"❌ Неизвестная криптовалюта: {symbol}\n"
            f"Доступные: {', '.join(get_all_symbols())}"
        )
        return
    
    await perform_modular_analysis(message, symbol, user_id)


@router.callback_query(F.data.startswith("analyze:"))
async def callback_analyze_coin(callback: CallbackQuery):
    """Handle coin analysis callback."""
    symbol = callback.data.split(":")[1]
    user_id = callback.from_user.id
    
    await callback.answer()
    await perform_modular_analysis(callback.message, symbol, user_id, edit=True)


async def perform_modular_analysis(message: Message, symbol: str, user_id: int, edit: bool = False):
    """Perform modular analysis with aggregator"""
    
    # Check user's analysis limit
    user = await db.fetchrow(
        "SELECT * FROM users WHERE telegram_id = $1",
        user_id
    )
    
    if not user:
        await message.answer("❌ Ошибка: пользователь не найден. Используйте /start")
        return
    
    is_premium = user['is_premium'] and user.get('premium_until') and user['premium_until'] > date.today()
    
    # Check daily limit for free users
    if not is_premium:
        today = date.today()
        if user.get('last_analysis_date') == today and user.get('analyses_today', 0) >= 3:
            await message.answer(
                "❌ Вы исчерпали дневной лимит (3 анализа).\n\n"
                "💎 Оформите подписку для безлимитного доступа:\n"
                "/subscribe"
            )
            return
    
    # Send "processing" message
    status_text = f"🔄 Анализирую {symbol}...\n\n⏳ Собираю данные от 5 модулей..."
    
    if edit:
        processing_msg = await message.edit_text(status_text)
    else:
        processing_msg = await message.answer(status_text)
    
    try:
        # Initialize modules and aggregator
        modules = get_modules()
        aggregator = Aggregator(modules)
        
        # Perform aggregated analysis
        logger.info(f"Starting modular analysis for {symbol}")
        analysis = await aggregator.analyze(symbol)
        logger.info(f"Analysis complete: score={analysis.score:.1f}, recommendation={analysis.recommendation}")
        
        # Update status for AI analysis
        await processing_msg.edit_text(f"🔄 Анализирую {symbol}...\n\n🤖 Генерирую AI рекомендацию...")
        
        # Get AI interpretation (for premium users)
        ai_summary = ""
        if is_premium:
            try:
                # Prepare data for AI
                ai_data = {
                    "symbol": symbol,
                    "score": analysis.score,
                    "recommendation": analysis.recommendation,
                    "confidence": analysis.confidence,
                    "breakdown": analysis.breakdown,
                    "summary": analysis.summary
                }
                
                ai_summary = await openrouter_analyzer.analyze(symbol, ai_data, None)
                logger.info(f"AI analysis generated for {symbol}")
            except Exception as e:
                logger.error(f"AI analysis error: {e}")
                ai_summary = "AI анализ временно недоступен"
        else:
            ai_summary = "💎 AI анализ доступен только Premium подписчикам"
        
        # Format final message
        result_text = format_aggregated_analysis(analysis, ai_summary)
        
        # Update user's analysis count
        if user.get('last_analysis_date') != date.today():
            await db.execute(
                """
                UPDATE users 
                SET analyses_today = 1, last_analysis_date = CURRENT_DATE
                WHERE telegram_id = $1
                """,
                user_id
            )
        else:
            await db.execute(
                """
                UPDATE users 
                SET analyses_today = analyses_today + 1
                WHERE telegram_id = $1
                """,
                user_id
            )
        
        # Save analysis to history
        await db.execute(
            """
            INSERT INTO analyses (user_id, symbol, result)
            VALUES ($1, $2, $3)
            """,
            user_id, symbol, result_text[:5000]
        )
        
        await processing_msg.edit_text(result_text, reply_markup=back_to_menu_keyboard())
        
    except Exception as e:
        logger.error(f"Error in modular analysis for {symbol}: {e}", exc_info=True)
        await processing_msg.edit_text(
            f"❌ Произошла ошибка при анализе {symbol}.\n\n"
            "Попробуйте позже или выберите другую монету.",
            reply_markup=back_to_menu_keyboard()
        )


@router.message(Command("top"))
async def cmd_top(message: Message):
    """Handle /top command - show top 10 coins."""
    processing_msg = await message.answer("⏳ Загружаю данные...")
    
    try:
        coins_data = []
        
        for coin in SUPPORTED_COINS[:10]:
            symbol = coin['symbol']
            price_data = await bybit_provider.get_price(symbol)
            
            if price_data:
                coins_data.append({
                    'symbol': symbol,
                    'price': price_data.get('usd', 0),
                    'change_24h': price_data.get('usd_24h_change', 0)
                })
        
        if coins_data:
            message_text = format_top_coins_message(coins_data)
            await processing_msg.edit_text(message_text, reply_markup=back_to_menu_keyboard())
        else:
            await processing_msg.edit_text("❌ Не удалось загрузить данные.")
            
    except Exception as e:
        logger.error(f"Error in top command: {e}")
        await processing_msg.edit_text("❌ Произошла ошибка.")


@router.callback_query(F.data == "menu:analyze")
async def callback_analyze_menu(callback: CallbackQuery):
    """Handle analyze menu callback."""
    user_id = callback.from_user.id
    
    # Check if user is premium
    user = await db.fetchrow(
        "SELECT is_premium, premium_until FROM users WHERE telegram_id = $1",
        user_id
    )
    
    is_premium = user and user['is_premium'] and user.get('premium_until') and user['premium_until'] > date.today()
    
    await callback.message.edit_text(
        "📊 Выберите криптовалюту для анализа:",
        reply_markup=coins_keyboard(show_all=is_premium)
    )
    await callback.answer()


@router.callback_query(F.data == "menu:top")
async def callback_top(callback: CallbackQuery):
    """Handle top coins callback."""
    await callback.answer()
    
    processing_msg = await callback.message.answer("⏳ Загружаю данные...")
    
    try:
        coins_data = []
        
        for coin in SUPPORTED_COINS[:10]:
            symbol = coin['symbol']
            price_data = await bybit_provider.get_price(symbol)
            
            if price_data:
                coins_data.append({
                    'symbol': symbol,
                    'price': price_data.get('usd', 0),
                    'change_24h': price_data.get('usd_24h_change', 0)
                })
        
        if coins_data:
            message_text = format_top_coins_message(coins_data)
            await processing_msg.edit_text(message_text, reply_markup=back_to_menu_keyboard())
        else:
            await processing_msg.edit_text("❌ Не удалось загрузить данные.")
        
    except Exception as e:
        logger.error(f"Error in top callback: {e}")
        await processing_msg.edit_text("❌ Произошла ошибка.")
