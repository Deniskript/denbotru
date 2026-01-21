"""
API роуты для анализа
"""
import logging
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException

from app.core.config import settings
from app.services.data_providers.bybit import BybitProvider
from app.modules import Aggregator, TechnicalModule, MarketDataModule, NewsModule, SentimentModule, WhaleModule
from app.services.ai.openrouter import OpenRouterAnalyzer
from app.api.auth import get_current_user, TelegramUser
from app.api.schemas import AnalyzeRequest, AnalysisResponse, ModuleAnalysis

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.post("", response_model=AnalysisResponse)
async def analyze_symbol(
    request: AnalyzeRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Выполнить анализ монеты"""
    symbol = request.symbol.upper()
    
    # Проверяем поддерживаемые монеты
    supported = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "MATIC"]
    if symbol not in supported:
        raise HTTPException(
            status_code=400, 
            detail=f"Symbol {symbol} not supported. Supported: {', '.join(supported)}"
        )
    
    try:
        # Инициализируем провайдеры
        bybit = BybitProvider()
        
        # Создаём модули
        modules = {
            "technical": TechnicalModule(bybit),
            "market_data": MarketDataModule(bybit),
            "news": NewsModule(settings.cryptocompare_api_key or ""),
            "sentiment": SentimentModule(),
            "whale": WhaleModule("")
        }
        
        # Выполняем агрегированный анализ
        aggregator = Aggregator(modules)
        analysis = await aggregator.analyze(symbol)
        
        # AI summary (опционально)
        ai_summary = None
        try:
            ai_analyzer = OpenRouterAnalyzer()
            ai_summary = await ai_analyzer.analyze(
                symbol=symbol,
                market_data={
                    "score": analysis.score,
                    "recommendation": analysis.recommendation,
                    "breakdown": analysis.breakdown
                }
            )
        except Exception as e:
            logger.warning(f"AI analysis failed: {e}")
        
        # Закрываем соединения
        await bybit.close()
        
        # Закрываем сессии модулей
        for name, module in modules.items():
            if hasattr(module, 'close'):
                try:
                    await module.close()
                except Exception:
                    pass
        
        # Форматируем модули
        modules_response = {}
        for name, data in analysis.breakdown.items():
            modules_response[name] = ModuleAnalysis(
                signal_type=data.get("signal_type", "neutral"),
                confidence=data.get("confidence", 0),
                reason=data.get("reason", ""),
                data=data.get("data", {})
            )
        
        return AnalysisResponse(
            symbol=symbol,
            score=analysis.score,
            recommendation=analysis.recommendation,
            confidence=analysis.confidence,
            risk_level=getattr(analysis, 'risk_level', 'MEDIUM'),
            bullish_count=getattr(analysis, 'bullish_count', 0),
            bearish_count=getattr(analysis, 'bearish_count', 0),
            neutral_count=getattr(analysis, 'neutral_count', 0),
            modules=modules_response,
            ai_summary=ai_summary,
            timestamp=datetime.utcnow()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Analysis error for {symbol}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/quick/{symbol}")
async def quick_analysis(
    symbol: str,
    user: TelegramUser = Depends(get_current_user)
):
    """Быстрый анализ (без AI)"""
    symbol = symbol.upper()
    
    try:
        bybit = BybitProvider()
        
        # Только технический и рыночные данные
        modules = {
            "technical": TechnicalModule(bybit),
            "market_data": MarketDataModule(bybit),
        }
        
        aggregator = Aggregator(modules)
        analysis = await aggregator.analyze(symbol)
        
        await bybit.close()
        
        return {
            "symbol": symbol,
            "score": analysis.score,
            "recommendation": analysis.recommendation,
            "confidence": analysis.confidence,
            "quick": True
        }
        
    except Exception as e:
        logger.error(f"Quick analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/top")
async def get_top_analysis(
    limit: int = 5,
    user: TelegramUser = Depends(get_current_user)
):
    """Анализ топ монет"""
    symbols = ["BTC", "ETH", "SOL", "BNB", "XRP"][:limit]
    
    try:
        bybit = BybitProvider()
        
        modules = {
            "technical": TechnicalModule(bybit),
            "market_data": MarketDataModule(bybit),
        }
        
        aggregator = Aggregator(modules)
        
        results = []
        for symbol in symbols:
            try:
                analysis = await aggregator.analyze(symbol)
                results.append({
                    "symbol": symbol,
                    "score": analysis.score,
                    "recommendation": analysis.recommendation,
                    "confidence": analysis.confidence
                })
            except Exception as e:
                logger.error(f"Error analyzing {symbol}: {e}")
                results.append({
                    "symbol": symbol,
                    "score": 0,
                    "recommendation": "N/A",
                    "error": str(e)
                })
        
        await bybit.close()
        
        # Сортируем по score
        results.sort(key=lambda x: abs(x.get("score", 0)), reverse=True)
        
        return {"results": results}
        
    except Exception as e:
        logger.error(f"Top analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
