"""
Macro API Routes
API для макро-экономических данных
"""

from fastapi import APIRouter, Depends
from typing import Optional
import logging

from app.api.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/macro", tags=["macro"])


@router.get("/analysis")
async def get_macro_analysis(user = Depends(get_current_user)):
    """
    Полный макро-экономический анализ
    
    Returns:
        sentiment, score_modifier, correlations, events, recommendations
    """
    try:
        from app.services.macro.macro_analyzer import macro_analyzer
        
        result = await macro_analyzer.analyze()
        
        return {
            "success": True,
            "data": {
                "sentiment": result.sentiment.value,
                "score_modifier": result.score_modifier,
                "confidence": result.confidence,
                
                "markets": {
                    "vix_level": result.vix_level,
                    "vix_status": "high" if result.vix_level > 25 else ("low" if result.vix_level < 15 else "normal"),
                    "dxy_trend": result.dxy_trend,
                    "spx_trend": result.spx_trend,
                    "fear_greed_traditional": result.fear_greed_traditional
                },
                
                "recommendations": {
                    "should_reduce_risk": result.should_reduce_risk,
                    "should_stop_trading": result.should_stop_trading,
                    "avoid_new_positions": result.avoid_new_positions
                },
                
                "critical_event": {
                    "hours_until": result.critical_event_hours,
                    "warning": result.critical_event_hours is not None and result.critical_event_hours <= 12
                },
                
                "correlations": {
                    symbol: {
                        "name": corr.name,
                        "price": corr.price,
                        "change_24h": corr.change_24h,
                        "trend": corr.trend,
                        "signal_for_crypto": corr.signal,
                        "btc_correlation": corr.correlation_with_btc
                    }
                    for symbol, corr in result.correlations.items()
                } if result.correlations else {},
                
                "upcoming_events": [
                    {
                        "name": e.name,
                        "datetime": e.datetime.isoformat(),
                        "importance": e.importance.value if hasattr(e.importance, 'value') else str(e.importance),
                        "country": e.country
                    }
                    for e in result.upcoming_events[:10]
                ],
                
                "reasoning": result.reasoning
            }
        }
        
    except Exception as e:
        logger.error(f"Macro analysis error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/correlations")
async def get_market_correlations(user = Depends(get_current_user)):
    """
    Корреляции с традиционными рынками (DXY, SPX, VIX, Gold)
    """
    try:
        from app.services.macro.market_correlations import market_data
        
        summary = await market_data.get_macro_summary()
        
        return {
            "success": True,
            "data": summary
        }
        
    except Exception as e:
        logger.error(f"Correlations error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/calendar")
async def get_economic_calendar(
    days: int = 7,
    importance: Optional[str] = None,
    user = Depends(get_current_user)
):
    """
    Экономический календарь
    
    Args:
        days: Количество дней вперёд (default: 7)
        importance: Фильтр по важности (critical, high, medium, low)
    """
    try:
        from app.services.macro.calendar import economic_calendar
        
        events = await economic_calendar.get_upcoming_events(days=days)
        
        # Фильтруем по важности если указано
        if importance:
            events = [
                e for e in events 
                if (e.importance.value if hasattr(e.importance, 'value') else str(e.importance)) == importance
            ]
        
        return {
            "success": True,
            "data": {
                "total_events": len(events),
                "events": [
                    {
                        "name": e.name,
                        "datetime": e.datetime.isoformat(),
                        "importance": e.importance if isinstance(e.importance, str) else (e.importance.value if hasattr(e.importance, 'value') else str(e.importance)),
                        "country": e.country,
                        "forecast": e.forecast,
                        "previous": e.previous,
                        "actual": e.actual
                    }
                    for e in events
                ]
            }
        }
        
    except Exception as e:
        logger.error(f"Calendar error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/fred")
async def get_fred_data(user = Depends(get_current_user)):
    """
    Данные FRED (Federal Reserve Economic Data)
    Ставка ФРС, инфляция, безработица и т.д.
    """
    try:
        from app.services.macro.fred_client import fred_client
        
        summary = await fred_client.get_macro_summary_for_crypto()
        
        return {
            "success": True,
            "data": summary
        }
        
    except Exception as e:
        logger.error(f"FRED error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/next-critical-event")
async def get_next_critical_event(user = Depends(get_current_user)):
    """
    Следующее критическое событие (FOMC, CPI, NFP)
    """
    try:
        from app.services.macro.calendar import economic_calendar
        from datetime import datetime
        
        event = await economic_calendar.get_next_critical_event()
        
        if event:
            hours_until = int((event.datetime - datetime.utcnow()).total_seconds() / 3600)
            
            return {
                "success": True,
                "data": {
                    "has_event": True,
                    "name": event.name,
                    "datetime": event.datetime.isoformat(),
                    "hours_until": hours_until,
                    "country": event.country,
                    "importance": event.importance if isinstance(event.importance, str) else (event.importance.value if hasattr(event.importance, 'value') else str(event.importance)),
                    "recommendation": "STOP_TRADING" if hours_until <= 4 else ("REDUCE_RISK" if hours_until <= 12 else "MONITOR")
                }
            }
        else:
            return {
                "success": True,
                "data": {
                    "has_event": False,
                    "message": "No critical events in the next 14 days"
                }
            }
        
    except Exception as e:
        logger.error(f"Critical event error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/summary")
async def get_macro_summary(user = Depends(get_current_user)):
    """
    Краткая сводка макро для отображения в UI
    """
    try:
        from app.services.macro.macro_analyzer import macro_analyzer
        
        # Получаем основные данные
        analysis = await macro_analyzer.analyze()
        
        # Формируем краткую сводку
        summary_items = []
        
        # VIX
        if analysis.vix_level > 25:
            summary_items.append({
                "icon": "⚠️",
                "text": f"VIX высокий ({analysis.vix_level:.1f})",
                "type": "warning"
            })
        elif analysis.vix_level < 15:
            summary_items.append({
                "icon": "✅",
                "text": f"VIX низкий ({analysis.vix_level:.1f})",
                "type": "positive"
            })
        
        # DXY
        if analysis.dxy_trend == "up":
            summary_items.append({
                "icon": "📈",
                "text": "Доллар укрепляется",
                "type": "warning"
            })
        elif analysis.dxy_trend == "down":
            summary_items.append({
                "icon": "📉",
                "text": "Доллар слабеет",
                "type": "positive"
            })
        
        # SPX
        if analysis.spx_trend == "down":
            summary_items.append({
                "icon": "📉",
                "text": "S&P 500 падает",
                "type": "warning"
            })
        elif analysis.spx_trend == "up":
            summary_items.append({
                "icon": "📈",
                "text": "S&P 500 растёт",
                "type": "positive"
            })
        
        # Critical event
        if analysis.critical_event_hours:
            if analysis.critical_event_hours <= 12:
                event_name = analysis.upcoming_events[0].name if analysis.upcoming_events else "Important event"
                summary_items.append({
                    "icon": "🚨",
                    "text": f"{event_name} через {analysis.critical_event_hours}ч",
                    "type": "critical"
                })
        
        return {
            "success": True,
            "data": {
                "overall_sentiment": analysis.sentiment.value,
                "sentiment_emoji": "🟢" if analysis.sentiment.value == "risk_on" else ("🔴" if analysis.sentiment.value in ["risk_off", "extreme_fear"] else "🟡"),
                "score_modifier": analysis.score_modifier,
                "items": summary_items,
                "should_trade": not analysis.should_stop_trading,
                "risk_level": "high" if analysis.should_reduce_risk else "normal"
            }
        }
        
    except Exception as e:
        logger.error(f"Macro summary error: {e}")
        return {
            "success": False,
            "error": str(e)
        }
