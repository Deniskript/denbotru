"""
Trading Commands - Команды управления ботом
"""

import logging
from datetime import datetime
from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command

logger = logging.getLogger(__name__)

router = Router()


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    """Статистика торговли"""
    try:
        from app.brain.memory import trading_memory
        
        await trading_memory.load()
        
        # Получаем статистику
        stats_7d = trading_memory.get_overall_stats(days=7)
        stats_30d = trading_memory.get_overall_stats(days=30)
        
        # Форматируем
        text = f"""
📊 <b>СТАТИСТИКА ТОРГОВЛИ</b>

<b>За 7 дней:</b>
• Сделок: {stats_7d['total_trades']}
• Win Rate: {stats_7d['win_rate']:.1%}
• Общий PnL: {stats_7d['total_pnl']:+.2f}%
• Средний PnL: {stats_7d['avg_pnl']:+.2f}%

<b>За 30 дней:</b>
• Сделок: {stats_30d['total_trades']}
• Win Rate: {stats_30d['win_rate']:.1%}
• Общий PnL: {stats_30d['total_pnl']:+.2f}%
• Средний PnL: {stats_30d['avg_pnl']:+.2f}%
"""
        
        if stats_30d.get('best_trade'):
            text += f"""
🏆 <b>Лучшая:</b> {stats_30d['best_trade']['symbol']} {stats_30d['best_trade']['pnl']:+.2f}%
💔 <b>Худшая:</b> {stats_30d['worst_trade']['symbol']} {stats_30d['worst_trade']['pnl']:+.2f}%
"""
        
        await message.answer(text, parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"Stats error: {e}")
        await message.answer(f"❌ Ошибка: {e}")


@router.message(Command("filter_stats"))
async def cmd_filter_stats(message: Message):
    """Статистика фильтрации"""
    try:
        from app.trading.signal_generator import signal_generator
        
        stats = signal_generator.get_filter_stats()
        
        total = stats.get("total_analyzed", 0)
        passed = stats.get("passed", 0)
        pass_rate = (passed / total * 100) if total > 0 else 0
        
        text = f"""
🔍 <b>СТАТИСТИКА ФИЛЬТРАЦИИ</b>

📊 <b>Всего проанализировано:</b> {total}
✅ <b>Прошло фильтры:</b> {passed} ({pass_rate:.1f}%)

<b>Отфильтровано по причинам:</b>
• ⏳ Cooldown: {stats.get('filtered_cooldown', 0)}
• ⏭️ Brain SKIP: {stats.get('filtered_skip', 0)}
• 📉 Score низкий: {stats.get('filtered_score', 0)}
• 💪 Confidence низкий: {stats.get('filtered_confidence', 0)}
• ⚖️ R:R плохой: {stats.get('filtered_rr', 0)}
• 🚫 Лимит сигналов: {stats.get('filtered_max_signals', 0)}
"""
        
        await message.answer(text, parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"Filter stats error: {e}")
        await message.answer(f"❌ Ошибка: {e}")


@router.message(Command("cooldown"))
async def cmd_cooldown(message: Message):
    """Статус cooldown по символам"""
    try:
        from app.trading.signal_generator import signal_generator
        
        # Символы по умолчанию
        symbols = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "LINK", "ADA", "AVAX"]
        
        lines = ["⏳ <b>СТАТУС COOLDOWN</b>\n"]
        
        for symbol in symbols:
            status = signal_generator.get_cooldown_status(symbol)
            
            if status["can_generate"]:
                lines.append(f"✅ {symbol}: готов")
            else:
                remaining = status["remaining_seconds"]
                regime = status.get("regime", "unknown")
                lines.append(f"⏳ {symbol}: {remaining}s ({regime})")
        
        await message.answer("\n".join(lines), parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"Cooldown error: {e}")
        await message.answer(f"❌ Ошибка: {e}")


@router.message(Command("regime"))
async def cmd_regime(message: Message):
    """Текущий режим рынка"""
    try:
        from app.brain.market_regime import market_regime_detector
        from app.modules.technical import TechnicalModule
        
        tech_module = TechnicalModule()
        
        symbols = ["BTC", "ETH", "SOL"]
        lines = ["🌍 <b>РЕЖИМЫ РЫНКА</b>\n"]
        
        for symbol in symbols:
            try:
                tech_data = await tech_module.analyze(symbol)
                regime = await market_regime_detector.detect(symbol, tech_data)
                
                regime_emoji = {
                    "strong_uptrend": "🚀",
                    "uptrend": "📈",
                    "weak_uptrend": "↗️",
                    "strong_downtrend": "📉",
                    "downtrend": "↘️",
                    "weak_downtrend": "↘️",
                    "ranging": "↔️",
                    "choppy": "〰️",
                    "high_volatility": "🌪️",
                    "manipulation": "⚠️",
                    "uncertain": "❓"
                }.get(regime.primary_regime.value, "❓")
                
                lines.append(
                    f"{regime_emoji} <b>{symbol}:</b> {regime.primary_regime.value} "
                    f"({regime.confidence:.0%})"
                )
                
            except Exception as e:
                lines.append(f"❌ {symbol}: ошибка")
                logger.error(f"Regime error for {symbol}: {e}")
        
        await message.answer("\n".join(lines), parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"Regime error: {e}")
        await message.answer(f"❌ Ошибка: {e}")


@router.message(Command("performance"))
async def cmd_performance(message: Message):
    """Performance по стратегиям и режимам"""
    try:
        from app.brain.memory import trading_memory
        
        await trading_memory.load()
        
        # Performance по стратегиям
        strategy_perf = trading_memory.get_strategy_performance(30)
        regime_perf = trading_memory.get_regime_performance(30)
        consensus_perf = trading_memory.get_consensus_performance(30)
        
        text = "📈 <b>PERFORMANCE (30 дней)</b>\n\n"
        
        # Стратегии
        if strategy_perf:
            text += "<b>По стратегиям:</b>\n"
            for strategy, win_rate in sorted(strategy_perf.items(), key=lambda x: -x[1]):
                name = strategy.replace("Strategy", "")
                emoji = "✅" if win_rate >= 0.5 else "❌"
                text += f"  {emoji} {name}: {win_rate:.0%}\n"
            text += "\n"
        
        # Режимы
        if regime_perf:
            text += "<b>По режимам:</b>\n"
            for regime, stats in sorted(regime_perf.items(), key=lambda x: -x[1].get("win_rate", 0)):
                emoji = "✅" if stats.get("win_rate", 0) >= 0.5 else "❌"
                text += f"  {emoji} {regime}: {stats.get('win_rate', 0):.0%} ({stats.get('total_trades', 0)} сделок)\n"
            text += "\n"
        
        # Консенсус
        if consensus_perf:
            text += "<b>По консенсусу:</b>\n"
            for consensus, win_rate in sorted(consensus_perf.items(), key=lambda x: -x[1]):
                emoji = "✅" if win_rate >= 0.5 else "❌"
                text += f"  {emoji} {consensus}: {win_rate:.0%}\n"
        
        if not strategy_perf and not regime_perf:
            text += "Нет данных о сделках"
        
        await message.answer(text, parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"Performance error: {e}")
        await message.answer(f"❌ Ошибка: {e}")


@router.message(Command("brain"))
async def cmd_brain(message: Message):
    """Текущее решение Brain по символу"""
    
    # Парсим аргумент
    args = message.text.split()
    symbol = args[1].upper() if len(args) > 1 else "BTC"
    
    try:
        from app.brain.decision_brain import decision_brain
        
        await message.answer(f"🧠 Анализирую {symbol}...")
        
        decision = await decision_brain.decide(symbol)
        
        if decision is None:
            await message.answer(f"❌ Не удалось получить решение для {symbol}")
            return
        
        # Форматируем голоса
        votes_text = "\n".join([
            f"  • {k.replace('Strategy', '')}: {v}"
            for k, v in decision.strategy_votes.items()
        ])
        
        # Get regime and consensus as strings
        regime_val = decision.market_regime.value if hasattr(decision.market_regime, 'value') else str(decision.market_regime)
        consensus_val = decision.consensus_type.value if hasattr(decision.consensus_type, 'value') else str(decision.consensus_type)
        
        # Форматируем решение
        if decision.action == "SKIP":
            text = f"""
🧠 <b>BRAIN: {symbol}</b>

⏭️ <b>Решение:</b> SKIP

📊 <b>Режим:</b> {regime_val}
🎯 <b>Консенсус:</b> {consensus_val}

<b>Голоса:</b>
{votes_text}

💡 <b>Причина:</b>
{decision.reasoning[:200]}
"""
        else:
            direction_emoji = "🟢" if decision.action == "LONG" else "🔴"
            text = f"""
🧠 <b>BRAIN: {symbol}</b>

{direction_emoji} <b>Решение:</b> {decision.action}
📊 <b>Score:</b> {decision.final_score:+.0f}
💪 <b>Confidence:</b> {decision.final_confidence:.0%}

📊 <b>Режим:</b> {regime_val}
🎯 <b>Консенсус:</b> {consensus_val}

<b>Уровни:</b>
  • Entry: ${decision.entry_price:,.2f}
  • SL: ${decision.stop_loss:,.2f}
  • TP: ${decision.take_profit:,.2f}

<b>Голоса:</b>
{votes_text}

💡 <b>Анализ:</b>
{decision.reasoning[:200]}
"""
        
        if decision.risk_warnings:
            text += "\n⚠️ <b>Предупреждения:</b>\n"
            for w in decision.risk_warnings[:3]:
                text += f"  • {w}\n"
        
        await message.answer(text, parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"Brain command error: {e}")
        import traceback
        traceback.print_exc()
        await message.answer(f"❌ Ошибка: {e}")


@router.message(Command("help_trading"))
async def cmd_help_trading(message: Message):
    """Справка по торговым командам"""
    
    text = """
📚 <b>ТОРГОВЫЕ КОМАНДЫ</b>

<b>Управление:</b>
/start_signals - Запустить режим сигналов
/stop_signals - Остановить сигналы
/start_auto - Запустить авто-торговлю
/stop_auto - Остановить авто-торговлю

<b>Статистика:</b>
/stats - Общая статистика торговли
/filter_stats - Статистика фильтрации
/performance - Performance по стратегиям

<b>Анализ:</b>
/brain BTC - Текущее решение Brain
/regime - Режимы рынка
/cooldown - Статус cooldown

<b>Информация:</b>
/status - Текущий статус бота
/help_trading - Эта справка
"""
    
    await message.answer(text, parse_mode="HTML")
