"""
Statistics Tracker - Подсчёт и отслеживание статистики торговли
"""
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, date, timedelta
from dataclasses import dataclass

from app.core.database import db
from .models import TradingStats, Trade, Direction, PositionStatus

logger = logging.getLogger(__name__)


class StatisticsTracker:
    """Трекер статистики торговли"""
    
    def __init__(self, user_id: int):
        self.user_id = user_id
    
    async def get_stats(self, period: str = "all") -> TradingStats:
        """
        Получить статистику за период
        
        Args:
            period: day / week / month / 3month / all
        """
        stats = TradingStats(user_id=self.user_id, period=period)
        
        # Определяем даты
        end_date = datetime.utcnow()
        start_date = self._get_start_date(period, end_date)
        
        try:
            # Получаем все сделки за период
            trades = await self._get_trades(start_date, end_date)
            
            if not trades:
                return stats
            
            # Основные метрики
            stats.total_trades = len(trades)
            stats.winning_trades = sum(1 for t in trades if t["is_winner"])
            stats.losing_trades = stats.total_trades - stats.winning_trades
            
            if stats.total_trades > 0:
                stats.win_rate = (stats.winning_trades / stats.total_trades) * 100
            
            # PnL
            stats.total_pnl = sum(t["pnl"] for t in trades)
            stats.total_pnl_percent = sum(t["pnl_percent"] for t in trades)
            
            # Средние значения
            winning_trades = [t for t in trades if t["is_winner"]]
            losing_trades = [t for t in trades if not t["is_winner"]]
            
            if winning_trades:
                stats.avg_win = sum(t["pnl"] for t in winning_trades) / len(winning_trades)
                stats.avg_win_percent = sum(t["pnl_percent"] for t in winning_trades) / len(winning_trades)
            
            if losing_trades:
                stats.avg_loss = sum(t["pnl"] for t in losing_trades) / len(losing_trades)
                stats.avg_loss_percent = sum(t["pnl_percent"] for t in losing_trades) / len(losing_trades)
            
            # Profit Factor
            gross_profit = sum(t["pnl"] for t in winning_trades) if winning_trades else 0
            gross_loss = abs(sum(t["pnl"] for t in losing_trades)) if losing_trades else 1
            stats.profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
            
            # Лучшая и худшая сделки
            if trades:
                best_trade = max(trades, key=lambda t: t["pnl"])
                worst_trade = min(trades, key=lambda t: t["pnl"])
                
                stats.best_trade_pnl = best_trade["pnl"]
                stats.best_trade_symbol = best_trade["symbol"]
                stats.worst_trade_pnl = worst_trade["pnl"]
                stats.worst_trade_symbol = worst_trade["symbol"]
            
            # Серии
            stats.current_streak, stats.max_win_streak, stats.max_loss_streak = self._calculate_streaks(trades)
            
            # Статистика по монетам
            stats.stats_by_symbol = self._calculate_symbol_stats(trades)
            
            # Статистика по модулям
            stats.module_accuracy = await self._calculate_module_accuracy(trades)
            
            # Среднее время сделки
            durations = [t["duration_minutes"] for t in trades if t.get("duration_minutes")]
            if durations:
                stats.avg_trade_duration_minutes = sum(durations) / len(durations)
            
            return stats
            
        except Exception as e:
            logger.error(f"Error calculating stats: {e}")
            return stats
    
    async def get_daily_summary(self, target_date: date = None) -> Dict[str, Any]:
        """Получить сводку за день"""
        if target_date is None:
            target_date = date.today()
        
        try:
            trades = await db.fetch("""
                SELECT * FROM trades
                WHERE user_id = $1 AND DATE(closed_at) = $2
                ORDER BY closed_at DESC
            """, self.user_id, target_date)
            
            if not trades:
                return {
                    "date": target_date.isoformat(),
                    "total_trades": 0,
                    "winning": 0,
                    "losing": 0,
                    "total_pnl": 0,
                    "win_rate": 0,
                    "trades": []
                }
            
            winning = sum(1 for t in trades if t["is_winner"])
            total_pnl = sum(t["pnl"] for t in trades)
            
            return {
                "date": target_date.isoformat(),
                "total_trades": len(trades),
                "winning": winning,
                "losing": len(trades) - winning,
                "total_pnl": round(total_pnl, 2),
                "win_rate": round((winning / len(trades)) * 100, 1) if trades else 0,
                "trades": [
                    {
                        "symbol": t["symbol"],
                        "direction": t["direction"],
                        "pnl": round(t["pnl"], 2),
                        "pnl_percent": round(t["pnl_percent"], 2),
                        "is_winner": t["is_winner"]
                    }
                    for t in trades[:10]
                ]
            }
            
        except Exception as e:
            logger.error(f"Error getting daily summary: {e}")
            return {"date": target_date.isoformat(), "error": str(e)}
    
    async def get_performance_chart_data(self, days: int = 30) -> List[Dict[str, Any]]:
        """Получить данные для графика производительности"""
        try:
            rows = await db.fetch("""
                SELECT 
                    DATE(closed_at) as trade_date,
                    COUNT(*) as trades_count,
                    SUM(CASE WHEN is_winner THEN 1 ELSE 0 END) as winning_count,
                    SUM(pnl) as daily_pnl,
                    AVG(pnl_percent) as avg_pnl_percent
                FROM trades
                WHERE user_id = $1 AND closed_at >= $2
                GROUP BY DATE(closed_at)
                ORDER BY trade_date ASC
            """, self.user_id, datetime.utcnow() - timedelta(days=days))
            
            # Собираем накопительный PnL
            cumulative_pnl = 0
            result = []
            
            for row in rows:
                cumulative_pnl += float(row["daily_pnl"])
                result.append({
                    "date": row["trade_date"].isoformat(),
                    "trades": row["trades_count"],
                    "wins": row["winning_count"],
                    "daily_pnl": round(float(row["daily_pnl"]), 2),
                    "cumulative_pnl": round(cumulative_pnl, 2),
                    "win_rate": round((row["winning_count"] / row["trades_count"]) * 100, 1)
                })
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting chart data: {e}")
            return []
    
    async def get_symbol_performance(self) -> Dict[str, Dict[str, Any]]:
        """Получить статистику по каждой монете"""
        try:
            rows = await db.fetch("""
                SELECT 
                    symbol,
                    COUNT(*) as total_trades,
                    SUM(CASE WHEN is_winner THEN 1 ELSE 0 END) as winning_trades,
                    SUM(pnl) as total_pnl,
                    AVG(pnl) as avg_pnl,
                    AVG(pnl_percent) as avg_pnl_percent,
                    MAX(pnl) as best_trade,
                    MIN(pnl) as worst_trade
                FROM trades
                WHERE user_id = $1
                GROUP BY symbol
                ORDER BY total_pnl DESC
            """, self.user_id)
            
            result = {}
            for row in rows:
                symbol = row["symbol"]
                total = row["total_trades"]
                wins = row["winning_trades"]
                
                result[symbol] = {
                    "total_trades": total,
                    "winning_trades": wins,
                    "losing_trades": total - wins,
                    "win_rate": round((wins / total) * 100, 1) if total > 0 else 0,
                    "total_pnl": round(float(row["total_pnl"]), 2),
                    "avg_pnl": round(float(row["avg_pnl"]), 2),
                    "avg_pnl_percent": round(float(row["avg_pnl_percent"]), 2),
                    "best_trade": round(float(row["best_trade"]), 2),
                    "worst_trade": round(float(row["worst_trade"]), 2)
                }
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting symbol performance: {e}")
            return {}
    
    async def _get_trades(self, start_date: datetime, end_date: datetime) -> List[Dict]:
        """Получить сделки за период"""
        rows = await db.fetch("""
            SELECT * FROM trades
            WHERE user_id = $1 AND closed_at BETWEEN $2 AND $3
            ORDER BY closed_at ASC
        """, self.user_id, start_date, end_date)
        
        return [dict(row) for row in rows]
    
    def _get_start_date(self, period: str, end_date: datetime) -> datetime:
        """Получить начальную дату для периода"""
        if period == "day":
            return end_date.replace(hour=0, minute=0, second=0, microsecond=0)
        elif period == "week":
            return end_date - timedelta(days=7)
        elif period == "month":
            return end_date - timedelta(days=30)
        elif period == "3month":
            return end_date - timedelta(days=90)
        else:  # all
            return datetime(2020, 1, 1)  # Начало времён
    
    def _calculate_streaks(self, trades: List[Dict]) -> tuple:
        """Рассчитать серии побед/поражений"""
        if not trades:
            return 0, 0, 0
        
        current_streak = 0
        max_win_streak = 0
        max_loss_streak = 0
        
        temp_win_streak = 0
        temp_loss_streak = 0
        
        for trade in trades:
            if trade["is_winner"]:
                temp_win_streak += 1
                temp_loss_streak = 0
                max_win_streak = max(max_win_streak, temp_win_streak)
            else:
                temp_loss_streak += 1
                temp_win_streak = 0
                max_loss_streak = max(max_loss_streak, temp_loss_streak)
        
        # Текущая серия
        if trades:
            last_trade = trades[-1]
            if last_trade["is_winner"]:
                current_streak = temp_win_streak
            else:
                current_streak = -temp_loss_streak
        
        return current_streak, max_win_streak, max_loss_streak
    
    def _calculate_symbol_stats(self, trades: List[Dict]) -> Dict[str, Dict]:
        """Рассчитать статистику по монетам"""
        symbol_stats = {}
        
        for trade in trades:
            symbol = trade["symbol"]
            
            if symbol not in symbol_stats:
                symbol_stats[symbol] = {
                    "total": 0,
                    "wins": 0,
                    "losses": 0,
                    "pnl": 0,
                    "win_rate": 0
                }
            
            symbol_stats[symbol]["total"] += 1
            symbol_stats[symbol]["pnl"] += trade["pnl"]
            
            if trade["is_winner"]:
                symbol_stats[symbol]["wins"] += 1
            else:
                symbol_stats[symbol]["losses"] += 1
        
        # Рассчитываем win rate
        for symbol in symbol_stats:
            total = symbol_stats[symbol]["total"]
            wins = symbol_stats[symbol]["wins"]
            symbol_stats[symbol]["win_rate"] = round((wins / total) * 100, 1) if total > 0 else 0
            symbol_stats[symbol]["pnl"] = round(symbol_stats[symbol]["pnl"], 2)
        
        return symbol_stats
    
    async def _calculate_module_accuracy(self, trades: List[Dict]) -> Dict[str, float]:
        """Рассчитать точность каждого модуля"""
        import json
        
        module_correct = {
            "technical": {"correct": 0, "total": 0},
            "market_data": {"correct": 0, "total": 0},
            "news": {"correct": 0, "total": 0},
            "sentiment": {"correct": 0, "total": 0},
            "whale": {"correct": 0, "total": 0}
        }
        
        for trade in trades:
            modules_snapshot = trade.get("modules_snapshot", {})
            if not modules_snapshot:
                continue
            
            # Если это строка JSON - парсим
            if isinstance(modules_snapshot, str):
                try:
                    modules_snapshot = json.loads(modules_snapshot)
                except (json.JSONDecodeError, TypeError):
                    continue
            
            if not isinstance(modules_snapshot, dict):
                continue
            
            is_winner = trade["is_winner"]
            direction = trade["direction"]
            
            for module_name, module_data in modules_snapshot.items():
                if module_name not in module_correct:
                    continue
                
                signal_type = module_data.get("signal_type", "neutral")
                
                # Определяем был ли модуль прав
                module_was_bullish = signal_type == "bullish"
                trade_was_long = direction == "LONG"
                
                # Модуль прав если:
                # - Bullish сигнал + LONG + победа
                # - Bearish сигнал + SHORT + победа
                module_agreed_with_trade = (module_was_bullish == trade_was_long)
                
                if signal_type != "neutral":
                    module_correct[module_name]["total"] += 1
                    
                    if module_agreed_with_trade and is_winner:
                        module_correct[module_name]["correct"] += 1
                    elif not module_agreed_with_trade and not is_winner:
                        module_correct[module_name]["correct"] += 1
        
        # Рассчитываем точность
        accuracy = {}
        for module_name, data in module_correct.items():
            if data["total"] > 0:
                accuracy[module_name] = round((data["correct"] / data["total"]) * 100, 1)
            else:
                accuracy[module_name] = 0
        
        return accuracy


def format_stats_message(stats: TradingStats) -> str:
    """Форматирование статистики для Telegram"""
    
    # Эмодзи для win rate
    if stats.win_rate >= 60:
        wr_emoji = "🟢"
    elif stats.win_rate >= 50:
        wr_emoji = "🟡"
    else:
        wr_emoji = "🔴"
    
    # Эмодзи для PnL
    pnl_emoji = "📈" if stats.total_pnl >= 0 else "📉"
    
    text = f"""
📊 **СТАТИСТИКА ТОРГОВЛИ**
{'═' * 30}
📅 Период: {stats.period}

{pnl_emoji} **Общий результат:**
💰 PnL: ${stats.total_pnl:+.2f} ({stats.total_pnl_percent:+.1f}%)

📈 **Сделки:**
├ Всего: {stats.total_trades}
├ Прибыльных: {stats.winning_trades} 🟢
├ Убыточных: {stats.losing_trades} 🔴
└ Win Rate: {wr_emoji} {stats.win_rate:.1f}%

💵 **Средние значения:**
├ Средняя прибыль: +${stats.avg_win:.2f} (+{stats.avg_win_percent:.1f}%)
├ Средний убыток: ${stats.avg_loss:.2f} ({stats.avg_loss_percent:.1f}%)
└ Profit Factor: {stats.profit_factor:.2f}

🏆 **Лучшая сделка:** +${stats.best_trade_pnl:.2f} ({stats.best_trade_symbol})
💔 **Худшая сделка:** ${stats.worst_trade_pnl:.2f} ({stats.worst_trade_symbol})

🔥 **Серии:**
├ Текущая: {'+' if stats.current_streak > 0 else ''}{stats.current_streak}
├ Макс. побед: {stats.max_win_streak}
└ Макс. убытков: {stats.max_loss_streak}
"""
    
    # Добавляем статистику по монетам
    if stats.stats_by_symbol:
        text += "\n📊 **По монетам:**\n"
        for symbol, data in sorted(stats.stats_by_symbol.items(), key=lambda x: x[1]["pnl"], reverse=True)[:5]:
            emoji = "🟢" if data["pnl"] >= 0 else "🔴"
            text += f"{emoji} {symbol}: ${data['pnl']:+.2f} | WR: {data['win_rate']:.0f}%\n"
    
    # Добавляем точность модулей
    if stats.module_accuracy:
        text += "\n🎯 **Точность модулей:**\n"
        for module, acc in sorted(stats.module_accuracy.items(), key=lambda x: x[1], reverse=True):
            bar = "▓" * int(acc / 10) + "░" * (10 - int(acc / 10))
            text += f"├ {module}: [{bar}] {acc:.0f}%\n"
    
    return text
