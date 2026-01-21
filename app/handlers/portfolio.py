"""Portfolio command handler."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
import logging

from app.database import db

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("portfolio"))
async def cmd_portfolio(message: Message):
    """Handle /portfolio command."""
    user_id = message.from_user.id
    
    # Get user's portfolio from database
    try:
        portfolio = await db.fetch(
            """
            SELECT symbol, amount, purchase_price, purchase_date
            FROM portfolio
            WHERE user_id = $1
            ORDER BY symbol
            """,
            user_id
        )
        
        if not portfolio:
            await message.answer(
                "📊 Ваш портфель пуст.\n\n"
                "Добавьте криптовалюту командой:\n"
                "/add BTC 0.5 50000"
            )
            return
        
        # Format portfolio
        text = "💼 Ваш портфель:\n\n"
        for item in portfolio:
            symbol = item['symbol']
            amount = float(item['amount'])
            price = float(item['purchase_price']) if item['purchase_price'] else 0
            
            text += f"• {symbol}: {amount:.8f}\n"
            if price > 0:
                text += f"  Цена покупки: ${price:.2f}\n"
            text += "\n"
        
        await message.answer(text)
        
    except Exception as e:
        logger.error(f"Error fetching portfolio: {e}")
        await message.answer("❌ Ошибка при получении портфеля")


@router.message(Command("add"))
async def cmd_add_to_portfolio(message: Message):
    """Handle /add command to add crypto to portfolio."""
    user_id = message.from_user.id
    
    parts = message.text.split()
    if len(parts) < 3:
        await message.answer(
            "❌ Неверный формат.\n"
            "Пример: /add BTC 0.5 50000"
        )
        return
    
    symbol = parts[1].upper()
    
    try:
        amount = float(parts[2])
        price = float(parts[3]) if len(parts) > 3 else None
        
        await db.execute(
            """
            INSERT INTO portfolio (user_id, symbol, amount, purchase_price)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (user_id, symbol) DO UPDATE
            SET amount = portfolio.amount + $3
            """,
            user_id, symbol, amount, price
        )
        
        await message.answer(f"✅ Добавлено: {amount} {symbol}")
        
    except ValueError:
        await message.answer("❌ Неверный формат чисел")
    except Exception as e:
        logger.error(f"Error adding to portfolio: {e}")
        await message.answer("❌ Ошибка при добавлении в портфель")
