"""
Macro Module
Модуль макро-анализа для интеграции в торговую систему
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict

logger = logging.getLogger(__name__)


class MacroModule:
    """
    Модуль макро-экономического анализа
    Интегрируется с общей системой анализа
    """
    
    name = "macro"
    weight = 0.10  # Вес в общем анализе
    
    def __init__(self):
        pass
    
    async def analyze(self, symbol: str = None) -> Dict:
        """
        Анализ макро-факторов
        
        Returns:
            {
                "signal_type": "bullish" | "bearish" | "neutral",
                "score": -100 to +100,
                "confidence": 0.0 to 1.0,
                "data": {...}
            }
        """
        
        logger.info("Starting macro module analysis...")
        
        try:
            from app.services.macro.macro_analyzer import macro_analyzer, MacroSentiment
            from app.services.macro.fred_client import fred_client
            
            # Параллельно получаем все данные
            tasks = [
                macro_analyzer.analyze(),
                fred_client.get_macro_summary_for_crypto()
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            macro_result = results[0] if not isinstance(results[0], Exception) else None
            fred_result = results[1] if not isinstance(results[1], Exception) else None
            
            if not macro_result:
                return self._empty_result()
            
            # Определяем сигнал
            sentiment_to_signal = {
                MacroSentiment.RISK_ON: "bullish",
                MacroSentiment.NEUTRAL: "neutral",
                MacroSentiment.RISK_OFF: "bearish",
                MacroSentiment.EXTREME_FEAR: "bearish"
            }
            
            signal_type = sentiment_to_signal.get(macro_result.sentiment, "neutral")
            
            # Score от модификатора
            score = macro_result.score_modifier * 2  # Масштабируем до -60..+60
            
            # Добавляем FRED bias
            if fred_result:
                fred_bias = fred_result.get("crypto_bias", 0)
                score += fred_bias * 3  # Добавляем -30..+30
            
            # Ограничиваем
            score = max(-100, min(100, score))
            
            return {
                "signal_type": signal_type,
                "score": score,
                "confidence": macro_result.confidence,
                "data": {
                    "sentiment": macro_result.sentiment.value,
                    "vix_level": macro_result.vix_level,
                    "dxy_trend": macro_result.dxy_trend,
                    "spx_trend": macro_result.spx_trend,
                    "fear_greed_traditional": macro_result.fear_greed_traditional,
                    
                    "should_reduce_risk": macro_result.should_reduce_risk,
                    "should_stop_trading": macro_result.should_stop_trading,
                    "avoid_new_positions": macro_result.avoid_new_positions,
                    
                    "critical_event_hours": macro_result.critical_event_hours,
                    "upcoming_events": [
                        {
                            "name": e.name,
                            "datetime": e.datetime.isoformat(),
                            "importance": e.importance.value if hasattr(e.importance, 'value') else str(e.importance),
                            "country": e.country
                        }
                        for e in macro_result.upcoming_events[:5]
                    ],
                    
                    "correlations": {
                        k: {
                            "price": v.price,
                            "change_24h": v.change_24h,
                            "trend": v.trend,
                            "signal": v.signal
                        }
                        for k, v in macro_result.correlations.items()
                    } if macro_result.correlations else {},
                    
                    "fred_summary": fred_result.get("summary", "") if fred_result else "",
                    "fred_interpretation": fred_result.get("interpretation", []) if fred_result else [],
                    
                    "reasoning": macro_result.reasoning
                }
            }
            
        except Exception as e:
            logger.error(f"Macro module error: {e}")
            return self._empty_result()
    
    def _empty_result(self) -> Dict:
        return {
            "signal_type": "neutral",
            "score": 0,
            "confidence": 0.3,
            "data": {
                "error": "Failed to fetch macro data",
                "sentiment": "unknown"
            }
        }


# Для совместимости с BaseModule interface
macro_module = MacroModule()
