"""
Manipulation Detection API
API для анализа манипуляций
"""

from fastapi import APIRouter, Depends
from typing import Optional
import logging
from datetime import datetime

from app.api.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/manipulation", tags=["manipulation"])


@router.get("/analyze/{symbol}")
async def analyze_manipulation(
    symbol: str,
    user = Depends(get_current_user)
):
    """
    Анализ манипуляций для символа
    
    Returns:
        - overall_risk: critical/high/medium/low
        - manipulation_signals: список обнаруженных манипуляций
        - kill_zone: информация о текущей торговой сессии
        - liquidity_map: карта ликвидности (где стопы)
        - recommendation: рекомендация действий
    """
    try:
        from app.modules.manipulation_detector import manipulation_detector
        
        result = await manipulation_detector.analyze(symbol.upper())
        
        return {
            "success": True,
            "data": result.get("data", {})
        }
        
    except Exception as e:
        logger.error(f"Manipulation analysis error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/kill-zones")
async def get_kill_zones(user = Depends(get_current_user)):
    """
    Получить информацию о Kill Zones (временные зоны манипуляций)
    """
    current_hour = datetime.utcnow().hour
    
    zones = {
        "asian_session": {"start": 0, "end": 8, "risk": "low"},
        "london_open": {"start": 7, "end": 10, "risk": "high", "note": "⚠️ Высокий риск манипуляций"},
        "london_session": {"start": 7, "end": 16, "risk": "medium"},
        "ny_open": {"start": 13, "end": 16, "risk": "high", "note": "⚠️ Высокий риск манипуляций"},
        "london_close": {"start": 15, "end": 17, "risk": "high", "note": "⚠️ Overlap - максимальная волатильность"},
        "ny_session": {"start": 13, "end": 21, "risk": "medium"},
    }
    
    active_zones = []
    for name, zone in zones.items():
        if zone["start"] <= current_hour < zone["end"]:
            active_zones.append({
                "name": name,
                "risk": zone["risk"],
                "note": zone.get("note", "")
            })
    
    is_high_risk_time = any(z["risk"] == "high" for z in active_zones)
    
    return {
        "success": True,
        "data": {
            "current_hour_utc": current_hour,
            "active_zones": active_zones,
            "is_high_risk_time": is_high_risk_time,
            "all_zones": zones,
            "recommendation": "⚠️ Осторожно с пробоями!" if is_high_risk_time else "✅ Нормальное время для торговли"
        }
    }


@router.get("/liquidity/{symbol}")
async def get_liquidity_map(
    symbol: str,
    user = Depends(get_current_user)
):
    """
    Получить карту ликвидности (где стоп-лоссы)
    """
    try:
        from app.modules.manipulation_detector import manipulation_detector
        
        result = await manipulation_detector.analyze(symbol.upper())
        
        liquidity_data = result.get("data", {}).get("liquidity_map", {})
        equal_levels = result.get("data", {}).get("equal_levels", {})
        
        return {
            "success": True,
            "data": {
                "symbol": symbol.upper(),
                "current_price": result.get("data", {}).get("current_price", 0),
                "buy_stops_above": liquidity_data.get("buy_stops", []),
                "sell_stops_below": liquidity_data.get("sell_stops", []),
                "equal_highs": equal_levels.get("equal_highs", []),
                "equal_lows": equal_levels.get("equal_lows", []),
                "warning": "🎯 Эти уровни - потенциальные цели для охоты за стопами"
            }
        }
        
    except Exception as e:
        logger.error(f"Liquidity map error: {e}")
        return {
            "success": False,
            "error": str(e)
        }
